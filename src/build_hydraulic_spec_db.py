#!/usr/bin/env python3
"""유압 제품 모델급 spec DB 빌더 — 카탈로그 추출 JSON → spec_hydraulic.db (멱등)

입력: ~/.nemoclaw/hydspec/*.json (카탈로그 추출본, 스키마는 README 참조)
출력: /opt/nemoclaw/knowledge/spec_hydraulic.db  (table: hydraulic_product)
근거: AI 기업 전환 구상 3층 A안 2단계 (lead 승인 2026-07-02) — 컨트롤러 spec.db 패턴 재적용
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

SRC_DIR = Path.home() / ".nemoclaw/hydspec"
DB = Path("/opt/nemoclaw/knowledge/spec_hydraulic.db")

SCHEMA = """
DROP TABLE IF EXISTS hydraulic_product;
CREATE TABLE hydraulic_product (
  slug TEXT PRIMARY KEY,
  category TEXT,            -- motor | pump | cooler | valve
  vendor TEXT, series TEXT, model TEXT,
  displacement_cc REAL,
  pressure_cont_bar REAL, pressure_interm_bar REAL, pressure_peak_bar REAL,
  speed_min_rpm REAL, speed_max_cont_rpm REAL, speed_max_interm_rpm REAL,
  torque_cont_nm REAL, torque_interm_nm REAL, torque_peak_nm REAL,
  flow_cont_lpm REAL, flow_interm_lpm REAL,
  power_max_kw REAL, weight_kg REAL,
  heat_kw_per_c REAL, flow_max_lpm REAL, pressure_max_bar REAL, sections_max INTEGER,
  uncertain INTEGER DEFAULT 0,
  source_pdf TEXT, source_pages TEXT, raw_json TEXT
);
"""

CATEGORY_BY_VENDOR_SERIES = {
    # 시리즈 프리픽스 → 카테고리 (기본 motor)
    "PLP": "pump", "PLM": "motor", "KP": "pump",
}


def slugify(vendor, model):
    s = f"{vendor}-{model}".lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def category_of(series, vendor, explicit=None):
    if explicit:
        return explicit
    if "emmegi" in (vendor or "").lower():
        return "cooler"
    if "walvoil" in (vendor or "").lower():
        return "valve"
    for pfx, cat in CATEGORY_BY_VENDOR_SERIES.items():
        if (series or "").upper().startswith(pfx):
            return cat
    return "motor"  # M+S 기본


def main():
    files = sorted(SRC_DIR.glob("*.json"))
    if not files:
        print(f"{SRC_DIR} 에 JSON 없음"); return 1
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    total = 0
    for f in files:
        d = json.loads(f.read_text())
        vendor = d["vendor"]
        for m in d["models"]:
            series = m.get("series") or ""
            slug = slugify(vendor, m["model"])
            row = dict(
                slug=slug, category=category_of(series, vendor, m.get("category")), vendor=vendor,
                series=series, model=m["model"],
                displacement_cc=m.get("displacement_cc"),
                pressure_cont_bar=m.get("pressure_cont_bar"),
                pressure_interm_bar=m.get("pressure_interm_bar"),
                pressure_peak_bar=m.get("pressure_peak_bar"),
                speed_min_rpm=m.get("speed_min_rpm"),
                speed_max_cont_rpm=m.get("speed_max_cont_rpm") or m.get("speed_max_rpm"),
                speed_max_interm_rpm=m.get("speed_max_interm_rpm"),
                torque_cont_nm=m.get("torque_cont_nm"),
                torque_interm_nm=m.get("torque_interm_nm"),
                torque_peak_nm=m.get("torque_peak_nm"),
                flow_cont_lpm=m.get("flow_cont_lpm"),
                flow_interm_lpm=m.get("flow_interm_lpm"),
                power_max_kw=m.get("power_max_kw"),
                weight_kg=m.get("weight_kg"),
                heat_kw_per_c=m.get("heat_kw_per_c"),
                flow_max_lpm=m.get("flow_max_lpm"),
                pressure_max_bar=m.get("pressure_max_bar"),
                sections_max=m.get("sections_max"),
                uncertain=1 if m.get("uncertain") else 0,
                source_pdf=(lambda sp: "; ".join(sp) if isinstance(sp, list) else sp)(
                    m.get("source_pdf") or d.get("source_pdf")),
                source_pages=json.dumps(m.get("source_pages") or []),
                raw_json=json.dumps(m, ensure_ascii=False),
            )
            cols = ",".join(row)
            con.execute(
                f"INSERT INTO hydraulic_product ({cols}) VALUES ({','.join(':'+k for k in row)}) "
                f"ON CONFLICT(slug) DO UPDATE SET " +
                ",".join(f"{k}=excluded.{k}" for k in row if k != "slug"), row)
            total += 1
        print(f"{f.name}: {len(d['models'])} models ({vendor})")
    con.commit()
    n = con.execute("SELECT category, COUNT(*) FROM hydraulic_product GROUP BY category").fetchall()
    print(f"총 {total} upsert →", DB, "| by category:", n)
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
