---
description: 이 프로젝트에 맞는 스킬·opt-in 훅을 근거 파일과 함께 점검한다 (읽기만, 켜는 건 승인 후)
---

현재 프로젝트(인자로 경로를 주면 그곳)를 점검한다. 아무것도 바꾸지 않는다.

```bash
python3 ~/.claude/bin/project-check.py "$ARGUMENTS"
```

출력을 그대로 보여 주되, 아래를 덧붙인다.

1. **꺼진 스킬을 켤지 묻는다.** 근거 파일이 실제로 그 용도인지 한 번 열어 확인한 뒤 권한다
   (예: `docker-compose.yml` 에 postgres 가 있어도 테스트용이면 postgres 전문 스킬은 불필요).
   승인받으면 `bin/setup-backup.py` 로 대상 파일을 먼저 백업하고 `.claude/settings.local.json` 의
   `skillOverrides` 에 `"on"` 으로 **병합**한다 (덮어쓰지 않는다). 이 파일은 전역 gitignore 대상이다.
2. **켠 뒤 확인한다** — 새 세션 목록에 실제로 뜨는지:
   `cd <프로젝트> && claude -p '... 목록에 X 가 있나 ...' --model haiku < /dev/null`
3. opt-in 훅(`lint-on-edit`, `protected-checks`)은 마커 파일을 만들기 전에 무엇이 바뀌는지 한 줄씩 설명한다.
4. 탐지 규칙에 없는 성격(예: 학습 레포인데 의존성 파일이 없음)은 README 를 읽고 판단해 따로 적는다.

전역 `settings.json` 의 off 는 건드리지 않는다 — 전역은 매 세션 비용, 프로젝트 켜기는 그 프로젝트에서만 든다.
