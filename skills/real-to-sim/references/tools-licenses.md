# 도구·레포 라이선스와 용도 (상업 프로젝트 기준)

확인 수준: **원문** = LICENSE 파일 본문을 읽음 · **API** = GitHub/HF 메타데이터만 · **README** = README 서술만.
날짜가 지나면 다시 확인한다 — 라이선스는 바뀐다. 가중치는 코드와 따로 본다.

## 쓸 수 있음

| 도구 | 용도 | 라이선스 | 확인 | 메모 |
|---|---|---|---|---|
| COLMAP | 사진측량 (SfM·MVS) | new BSD | 원문 2026-12-11 | 의존성은 별도 라이선스라고 본문에 명시. dense 는 CUDA [원문 미확인] |
| Meshroom · AliceVision | 사진측량 GUI·CLI | MPL-2.0 | 원문 2026-12-11 | 수정한 파일만 공개 의무 — 그대로 쓰면 문제 없음 |
| CoACD | 근사 볼록 분해 | MIT | 원문 2026-12-11 | `real_metric=True` 로 m 단위 허용오차 [README] |
| V-HACD | 근사 볼록 분해 | BSD-3 | API | CoACD 실패 시 |
| MuJoCo | 시뮬 | Apache-2.0 | API | |
| MuGS | MuJoCo + 3DGS 하이브리드 렌더 | Apache-2.0 | 원문 2026-12-11 | API 는 NOASSERTION 으로 표시. 렌더러 gsplat. 마지막 push 2026-05 — 유지 위험 |
| DISCOVERSE | MuJoCo + GS 렌더 | MIT | API 2026-12-11 | 부속 DISCOVERSE-Real2Sim 레포는 LICENSE 없음 → 상업 사용 전 문의 |
| Scene2Sim | RGB-D·실측 JSON → MJCF | MIT | 원문 2026-12-11 | 신생(★ 수십) — 메시·충돌 분해 부분만 참고 |
| Mundo (코드·LoRA) | 장면 프로그램 + 비디오 렌더 | Apache-2.0 | API | 의존 가중치(MiniMax-H3·SAM 3 "other", Boxer 표기 없음)는 별도 — 상업 미확인. 복원 에이전트가 외부 CLI(Codex 기본)로 사진을 보낸다 |
| SAM 3D Objects | 단일 이미지 → 3D (시각 초안) | SAM License (상업 허용, 군사·ITAR 제한) | README | 32 GB+ VRAM [README] |
| TRELLIS (코드·가중치) | 이미지 → 3D (시각 초안) | MIT | 코드 원문 | 선택 의존 nvdiffrast 는 NVIDIA 1-Way Commercial — 확인 필요 |

## 쓰지 않음

| 도구 | 이유 | 확인 |
|---|---|---|
| Hunyuan3D-2 / 2.1 | 라이선스가 EU·UK·**한국** 영토를 제외 — 국내 사용 불가 | 원문 |
| Inria 3DGS 계열 메시화 (gaussian-splatting, 2DGS, SuGaR, GOF) | 연구용 비상업 | README·원문 |
| BundleSDF | NVIDIA 비상업 | API |
| Re3Sim | CC BY-NC 4.0 | API |
| OpenMVS | AGPL — 배포하면 전염 | API |
| GSWorld · SplatSim · RoboSimGS | LICENSE 없음 = 권리 불명 | API |
| obj2mjcf | 2024-10 archived — MJCF 를 직접 생성 (`extrude_profile.py` 참고) | API |
| Stable Fast 3D / SPAR3D | 매출 임계 조건 — 회사 규모 확인 전 보류 | README |
