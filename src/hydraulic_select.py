#!/usr/bin/env python3
"""유압 제품 결정적 선정/비교 — spec_hydraulic.db 직접 쿼리 (LLM·환각 없음).

사용:
  hydraulic_select.py size 450 120 180        # 토크Nm 회전수rpm 압력bar → 사이징+모델 매칭
  hydraulic_select.py filter "disp>=100 disp<=250 press_cont>=180"
  hydraulic_select.py compare "MS 200" "MT 250"
  hydraulic_select.py spec "MS 200"
  hydraulic_select.py list [motor|pump]
"""
import math
import re
import os
import sqlite3
import sys
from pathlib import Path

DB = Path(os.environ.get("HYDSPEC_DB", "spec_hydraulic.db"))

NUM_COLS = {"disp": "displacement_cc", "press_cont": "pressure_cont_bar",
            "press_peak": "pressure_peak_bar", "speed_max": "speed_max_cont_rpm",
            "torque": "torque_cont_nm", "flow": "flow_cont_lpm", "weight": "weight_kg"}

FIELDS = [("벤더", "vendor"), ("시리즈", "series"), ("분류", "category"), ("배기량cc", "displacement_cc"),
          ("연속압bar", "pressure_cont_bar"), ("간헐압", "pressure_interm_bar"),
          ("피크압", "pressure_peak_bar"), ("연속토크Nm", "torque_cont_nm"),
          ("간헐토크", "torque_interm_nm"), ("최대rpm", "speed_max_cont_rpm"),
          ("연속유량L/min", "flow_cont_lpm"), ("무게kg", "weight_kg"),
          ("kW/°C", "heat_kw_per_c"), ("최대유량L/min", "flow_max_lpm"),
          ("최대압bar", "pressure_max_bar"), ("최대연수", "sections_max")]


def con():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def fmt(v):
    if v is None:
        return "-"
    return f"{v:g}" if isinstance(v, float) else str(v)


def find(c, term):
    t = term.lower().replace(" ", "%")
    t = re.sub(r"(?<=[a-z])(?=\d)", "%", t)  # MS200 → MS%200
    t = f"%{t}%"
    return c.execute("SELECT * FROM hydraulic_product WHERE lower(model) LIKE ? OR lower(slug) LIKE ? ORDER BY displacement_cc", (t, t)).fetchall()


def cmd_spec(args):
    c = con()
    rows = find(c, " ".join(args))
    if not rows:
        print("모델 없음"); return
    for r in rows[:3]:
        print(f"\n■ {r['vendor']} {r['model']} ({r['category']})" + (" ⚠추출확인필요" if r["uncertain"] else ""))
        for lbl, col in FIELDS:
            print(f"  {lbl}: {fmt(r[col])}")


def cmd_compare(args):
    c = con()
    picked = []
    for term in args:
        rows = find(c, term)
        if rows:
            picked.append(rows[0])
    if len(picked) < 2:
        print("비교할 모델 2개 이상 필요"); return
    names = [f"{r['model']}" for r in picked]
    print("항목 | " + " | ".join(names))
    for lbl, col in FIELDS:
        print(f"{lbl} | " + " | ".join(fmt(r[col]) for r in picked))


def cmd_filter(expr):
    c = con()
    conds, params = [], []
    for tok in expr.split():
        m = re.match(r"(\w+)(>=|<=|=|>|<)([\d.]+)", tok)
        if m and m.group(1) in NUM_COLS:
            conds.append(f"{NUM_COLS[m.group(1)]} {m.group(2)} ?")
            params.append(float(m.group(3)))
        elif tok.startswith("cat="):
            conds.append("category = ?"); params.append(tok[4:])
        elif tok.startswith("vendor="):
            conds.append("lower(vendor) LIKE ?"); params.append(f"%{tok[7:].lower()}%")
    q = "SELECT * FROM hydraulic_product" + (" WHERE " + " AND ".join(conds) if conds else "") + " ORDER BY displacement_cc"
    rows = c.execute(q, params).fetchall()
    print(f"{len(rows)}개 매칭:")
    for r in rows[:25]:
        print(f"  {r['vendor']} {r['model']}: {fmt(r['displacement_cc'])}cc · 연속 {fmt(r['pressure_cont_bar'])}bar · {fmt(r['torque_cont_nm'])}Nm · max {fmt(r['speed_max_cont_rpm'])}rpm")


def cmd_size(t_nm, n_rpm, p_bar):
    v_th = t_nm * 20 * math.pi / p_bar
    v_rec = v_th * 1.15
    q = v_th * n_rpm / 1000
    kw = q * p_bar / (600 * 0.8)
    print(f"사이징: 이론 배기량 {v_th:.0f}cc → 권장(여유15%) {v_rec:.0f}cc · 유량 {q:.1f}L/min · 동력 ~{kw:.1f}kW")
    c = con()
    # 권장 배기량 이상 + 압력·회전수 조건을 만족하는 모터, 배기량 오름차순 상위 5
    rows = c.execute(
        """SELECT * FROM hydraulic_product WHERE category='motor'
           AND displacement_cc >= ? AND (pressure_cont_bar IS NULL OR pressure_cont_bar >= ?)
           AND (speed_max_cont_rpm IS NULL OR speed_max_cont_rpm >= ?)
           ORDER BY displacement_cc LIMIT 5""", (v_rec, p_bar, n_rpm)).fetchall()
    if not rows:
        print("조건 만족 모델 없음 — 압력/회전수를 낮추거나 문의")
        return
    print("모터 후보 (배기량 오름차순):")
    for r in rows:
        margin = (r["torque_cont_nm"] / t_nm - 1) * 100 if r["torque_cont_nm"] else None
        print(f"  {r['vendor']} {r['model']}: {fmt(r['displacement_cc'])}cc · 연속 {fmt(r['pressure_cont_bar'])}bar/{fmt(r['torque_cont_nm'])}Nm"
              + (f" (토크여유 {margin:+.0f}%)" if margin is not None else "")
              + (" ⚠확인필요" if r["uncertain"] else ""))
    # 펌프 후보 (1800rpm 기준)
    vp = q * 1000 / 1800 / 0.95
    prows = c.execute(
        """SELECT * FROM hydraulic_product WHERE category='pump' AND displacement_cc >= ?
           AND (pressure_cont_bar IS NULL OR pressure_cont_bar >= ?)
           ORDER BY displacement_cc LIMIT 3""", (vp, p_bar)).fetchall()
    print(f"펌프(@1800rpm 기준 {vp:.1f}cc 이상):")
    for r in prows:
        print(f"  {r['vendor']} {r['model']}: {fmt(r['displacement_cc'])}cc · 연속 {fmt(r['pressure_cont_bar'])}bar")
    # 밸브 후보 (정격 유량 ≥ Q)
    vrows = c.execute(
        """SELECT * FROM hydraulic_product WHERE category='valve'
           AND (flow_cont_lpm >= ? OR flow_max_lpm >= ?)
           AND (pressure_cont_bar IS NULL OR pressure_cont_bar >= ?)
           ORDER BY COALESCE(flow_cont_lpm, flow_max_lpm) LIMIT 2""", (q, q, p_bar)).fetchall()
    if vrows:
        print(f"밸브(유량 {q:.0f}L/min 이상):")
        for r in vrows:
            print(f"  {r['vendor']} {r['model']}: 정격 {fmt(r['flow_cont_lpm'])}L/min · {fmt(r['pressure_cont_bar'])}bar · 최대 {fmt(r['sections_max'])}연")
    # 쿨러 후보 (방열 kW → ΔT40℃ 기준 kW/°C)
    heat = kw * 0.2
    need = heat / 40
    crows = c.execute(
        """SELECT * FROM hydraulic_product WHERE category='cooler'
           AND (heat_kw_per_c >= ? OR (heat_kw_per_c IS NULL AND flow_max_lpm >= ?))
           ORDER BY COALESCE(heat_kw_per_c, 999), flow_max_lpm LIMIT 2""", (need, q)).fetchall()
    if crows:
        print(f"쿨러(방열 ~{heat:.1f}kW, ΔT40℃ 기준 {need:.2f}kW/°C 이상):")
        for r in crows:
            print(f"  {r['vendor']} {r['model']}: {fmt(r['heat_kw_per_c'])}kW/°C · 최대유량 {fmt(r['flow_max_lpm'])}L/min")


def main():
    argv = sys.argv[1:]
    # 단일 문자열 인자도 지원 (봇/래퍼 연동용) — shlex 분해
    if len(argv) == 1 and " " in argv[0]:
        import shlex
        argv = shlex.split(argv[0])
    if not argv:
        print(__doc__); return 1
    sys.argv = [sys.argv[0]] + argv
    cmd = sys.argv[1]
    if cmd == "size" and len(sys.argv) >= 5:
        cmd_size(float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]))
    elif cmd == "filter" and len(sys.argv) >= 3:
        cmd_filter(" ".join(sys.argv[2:]))
    elif cmd == "compare":
        cmd_compare(sys.argv[2:])
    elif cmd == "spec":
        cmd_spec(sys.argv[2:])
    elif cmd == "list":
        cat = sys.argv[2] if len(sys.argv) > 2 else None
        cmd_filter(f"cat={cat}" if cat else "")
    else:
        print(__doc__); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
