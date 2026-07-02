# woori-hydraulic-tools

모바일 유압 시스템 사이징·제품 선정 도구 모음 / Hydraulic sizing & selection tools for mobile machinery.

by [WOORI Enterprise](https://woorienterprise.com) — 부산의 모바일 유압·제어 부품 공급사.
AI 코딩 시대에 코드는 공유할수록 가치가 커진다고 믿습니다. 이 레포는 우리가 실무(견적·기술영업)에서 실제로 쓰는 도구입니다.

## 포함된 것
- `src/hydraulic_select.py` — 결정적(무 LLM) 유압 제품 선정 CLI: `size <토크Nm> <rpm> <bar>` 로 모터→펌프→밸브→쿨러 사이징 체인 + 모델 후보. `spec` / `compare` / `filter` 지원
- `src/build_hydraulic_spec_db.py` — 카탈로그 추출 JSON → SQLite spec DB 빌더 (스키마 포함)
- `examples/` — 사이징 공식 레퍼런스 (T=V·ΔP/20π 등 8종)

## 사양 데이터
DB 스키마와 빌더는 포함되지만 v1에는 제조사 카탈로그 추출 데이터가 포함되지 않습니다 (재배포 허락 확인 중).
자신의 카탈로그에서 JSON을 만들어 빌드하거나, 웹 도구를 사용하세요: https://woorienterprise.com/tools/hydraulic-selector

## License
Apache-2.0. 상업 지원·재고·견적 문의: woori@woorienterprise.com (영업일 24시간 내 회신)
