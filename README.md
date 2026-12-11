<div align="center">

<img src="assets/logo.svg" alt="claude-code-robotics-setup" width="620">

<h3>로봇(ROS 2) 개발자를 위한 Claude Code <code>~/.claude</code> 세팅</h3>

스킬 89 · 에이전트 14 · 커맨드 48 · 훅 9 (훅 테스트 150종 이상)

<p>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/LeeSeungHo677/claude-code-robotics-setup?style=flat-square&color=58a6ff" alt="license"></a>
  <a href="#contributing"><img src="https://img.shields.io/badge/PRs-welcome-3fb950?style=flat-square" alt="PRs welcome"></a>
  <a href="https://github.com/LeeSeungHo677/claude-code-robotics-setup/stargazers"><img src="https://img.shields.io/github/stars/LeeSeungHo677/claude-code-robotics-setup?style=flat-square&color=e3b341" alt="stars"></a>
  <a href="https://github.com/LeeSeungHo677/claude-code-robotics-setup/commits/main"><img src="https://img.shields.io/github/last-commit/LeeSeungHo677/claude-code-robotics-setup?style=flat-square&color=8957e5" alt="last commit"></a>
  <img src="https://img.shields.io/badge/ROS%202-Humble-22314E?style=flat-square" alt="ROS 2 Humble">
  <img src="https://img.shields.io/badge/Claude%20Code-setup-d97757?style=flat-square" alt="Claude Code">
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.8+">
</p>

<sub>English: A Claude Code configuration for robotics/ROS 2 development — 89 skills, 14 agents,
48 commands, and 9 tested hooks. Documentation is in Korean; skill trigger descriptions are
bilingual, so skill routing works with English prompts too.</sub>

</div>

```bash
git clone https://github.com/LeeSeungHo677/claude-code-robotics-setup.git
cd claude-code-robotics-setup

./install.sh --dry-run   # 무엇이 바뀌는지 먼저 본다
./install.sh             # 설치 (기존 ~/.claude 는 자동 백업)
```

<!-- TODO 데모 GIF: 터미널에서 `claude` 를 열고 증상 하나를 말해 스킬이 걸리는 장면을 녹화해
     assets/demo.gif 로 저장한 뒤 아래 주석을 풀면 된다.
<p align="center"><img src="assets/demo.gif" alt="demo" width="760"></p>
-->

실제 로봇 프로젝트(휴머노이드·4족·매니퓰레이터, 공장 자동화)에서 쓰면서 다듬은 것이다.
스킬 카탈로그가 아니라 **한 벌로 동작하는 세팅**이라 그대로 설치해도 되고 필요한 것만 골라도 된다.

<p align="center">
  <img src="assets/overview.svg" alt="지식은 skills, 강제는 hooks, 판단 기준은 CLAUDE.md" width="860">
</p>

> 💡 지식은 **스킬**에, 강제는 **훅**에, 판단 기준은 **CLAUDE.md** 에 둔다.
> 항상 로드되는 것(CLAUDE.md·에이전트 설명)은 짧게 유지하고, 나머지는 필요할 때만 열리게 한다.

---

## Features

| | 무엇 | 언제 로드되나 |
|---|---|---|
| **skills/** 89 | ROS 2·Nav2·SLAM·매니퓰레이션·인지/학습·시뮬·안전·플릿 운영 + 웹/백엔드/인프라 | 필요할 때만 (개수가 늘어도 비용 없음) |
| **agents/** 14 | `ros2-reviewer` `robot-safety-reviewer` `robotics-architect` 등 | 이름을 불러야 옴 |
| **commands/** 49 | `/robot:diagnose` `/robot:preflight` `/ros2:new-node` `/setup:tree` … | 슬래시로 호출 |
| **hooks/** 9 | 위험 명령 차단, 시크릿 차단(파일·외부 요청), colcon 생성물 편집 차단, 프로젝트 check 파일 수정 차단, 세션 시작 배너·인수인계, 버전 감시, 도구 실행 기록, 외부 콘텐츠 지시문 표시, 편집한 `.py` 린트 결과 첨부(opt-in) | 매 도구 호출 |
| **eval-harness/** | 스킬 라우팅·안전 회귀 평가 케이스 (`claude plugin eval`, README 참고) | 직접 실행할 때만 |
| **bin/** | `setup-tree.py` 세팅 tree 도식 · `audit-checks.py` 세팅 점검 · `project-check.py` 프로젝트에 맞는 스킬·opt-in 훅 제안 · `setup-backup.py` 지문 붙은 백업과 `RESTORE.md` · `agent-rules-sync.py` 안전 규칙을 Codex·Gemini 용 파일로 생성 | 부를 때만 |
| **CLAUDE.md** | 항상 지켜야 하는 규칙 (반론 제기, 실기/시뮬 구분, 계층별 진단 순서 …) | 매 세션 |

로봇 쪽에서 특히 손이 많이 간 스킬:
`ros2-engineering`(라우터 + references 29편, 약 18,600줄) · `nav2` · `robot-calibration` · `robot-kinematics` ·
`motion-planning` · `manipulation-control` · `slam-algorithms` · `state-estimation` ·
`imitation-learning` · `legged-rl` · `vla-vlm-robotics` · `robot-safety-compliance` ·
`multi-robot-fleet` · `robot-networking` · `fieldbus-comm` · `incident-analysis`

웹·앱 화면은 `design-system` 이 중심이다 — DESIGN.md → 서로 다른 컨셉 3개 → 고른 안 → `scripts/design_lint.py`(AI 티 자동 검사).
화면 종류(랜딩·제품·데이터 플랫폼·관제)와 상관없이 같은 절차, 관제 화면은 안전 최소선 2개만 추가로 지킨다.

### 한 번의 요청이 지나가는 길

```mermaid
flowchart TD
    A(["세션 시작"]) --> B["SessionStart 훅<br/>배너 · 프로젝트 감지"]
    B --> C(["사용자 프롬프트"])
    C --> D{"스킬 description 매칭"}
    D -->|"증상 · 도구 이름 일치"| E["스킬이 열림<br/>선택 기준 · 함정 · 진단 표"]
    D -->|"불일치"| F["기본 응답"]
    E --> G["도구 호출"]
    F --> G
    G --> H{"PreToolUse 훅"}
    H -->|"deny"| X["차단 + 사유 출력"]
    H -->|"ask"| Y["사용자 확인<br/>실기 구동 명령은 항상 여기"]
    H -->|"통과"| I["실행"]
    Y -->|"승인"| I
    I --> J["PostToolUse 훅<br/>실행 기록 · 외부 지시문 표시"]
    J --> K(["결과가 Claude 에게 돌아감"])

    classDef hook fill:#1f6feb,stroke:#58a6ff,color:#ffffff
    classDef stop fill:#da3633,stroke:#ff7b72,color:#ffffff
    classDef ask fill:#9e6a03,stroke:#e3b341,color:#ffffff
    classDef skill fill:#238636,stroke:#7ee787,color:#ffffff
    class B,H,J hook
    class X stop
    class Y ask
    class E skill
```

### 레포 구조

```
claude-code-robotics-setup/
├── install.sh                 백업 → 복사 → 검증   (--dry-run · --link)
├── CLAUDE.md                  항상 로드되는 규칙    (설치 시 기존 파일이 있으면 .new 로 떨군다)
├── settings.json              권한 + 훅 등록        (설치 시 기존 파일이 있으면 .new 로 떨군다)
├── skills/<name>/SKILL.md     지식 본체. 큰 스킬은 라우터 + references/
├── agents/<name>.md           역할이 뚜렷한 작업용
├── commands/<그룹>/<이름>.md   /그룹:이름 으로 호출
├── hooks/                     결정론적 강제 + 훅마다 테스트
│   ├── dangerous-command-guard.py   ros2-workspace-guard.py   secret-scanner.py
│   ├── session-context.py           version-watch.py
│   ├── tool-run-log.py              untrusted-content-flag.py
│   ├── protected-checks-guard.py    lint-on-edit.py
│   └── hooklib.py · test_*.py
├── bin/                       직접 실행하는 도구 + 각각의 test_*.py
│   ├── setup-tree.py · audit-checks.py · project-check.py
│   └── setup-backup.py · agent-rules-sync.py
├── eval-harness/              스킬 라우팅·안전 회귀 평가
├── assets/                    README 이미지 (로고 · 개요도 · tree 화면)
└── LICENSE · NOTICE           MIT + 가져온 파일의 원 라이선스 출처
```

### 설치하면 무엇이 보이나 — `setup-tree.py`

`python3 ~/.claude/bin/setup-tree.py` 출력 그대로다. 스킬은 용도별 카테고리로 묶여 있다.

<details>
<summary><b>스킬 — 카테고리별 트리</b></summary>
<br>
<p align="center"><img src="assets/setup-tree-skills.svg" alt="setup-tree 출력: 스킬" width="760"></p>
</details>

<details>
<summary><b>에이전트 · 커맨드 — 트리</b></summary>
<br>
<p align="center"><img src="assets/setup-tree-agents-commands.svg" alt="setup-tree 출력: 에이전트와 커맨드" width="760"></p>
</details>

---

## Quick Start

### 1. 설치

```bash
git clone https://github.com/LeeSeungHo677/claude-code-robotics-setup.git
cd claude-code-robotics-setup

./install.sh --dry-run   # 무엇이 바뀌는지 먼저 본다
./install.sh             # 설치
```

**설치 스크립트가 지키는 것:**

- 기존 `~/.claude/{skills,agents,commands,hooks,bin,eval-harness,CLAUDE.md,settings.json}` 을
  `~/.claude/backups/pre-install-<타임스탬프>/` 로 **먼저 백업**한다.
- 이미 `CLAUDE.md` / `settings.json` 이 있으면 **덮어쓰지 않고** `.new` 로 떨군다.
  권한 목록과 개인 규칙은 사람마다 다르다 — 덮어쓰면 당신 설정이 사라진다.
- `projects/` `history.jsonl` `.credentials.json` 등 **대화 기록·자격증명 경로는 건드리지 않는다.**
- 설치 후 훅 경로 확인 + **테스트를 돌리고** 결과를 보여준다.

옵션:

```bash
./install.sh --link      # 복사 대신 심볼릭 링크 (git pull 하면 바로 반영)
CLAUDE_DIR=/tmp/try ./install.sh   # 다른 위치에 시험 설치
```

### 2. settings.json 을 이미 쓰고 있다면

`settings.json.new` 가 생긴다. **최소한 `hooks` 블록은 옮겨야 훅이 동작한다.**

```jsonc
"hooks": {
  "PreToolUse": [
    { "matcher": "Bash",
      "hooks": [{ "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/dangerous-command-guard.py\"",
                  "timeout": 10 },
                { "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/protected-checks-guard.py\"", "timeout": 10 }] },
    { "matcher": "Write|Edit|MultiEdit|NotebookEdit",
      "hooks": [{ "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/secret-scanner.py\"", "timeout": 10 },
                { "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/ros2-workspace-guard.py\"", "timeout": 10 },
                { "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/protected-checks-guard.py\"", "timeout": 10 }] },
    { "matcher": "WebFetch|WebSearch|mcp__.*",
      "hooks": [{ "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/secret-scanner.py\"", "timeout": 10 }] }
  ],
  "PostToolUse": [
    { "matcher": "Bash|Write|Edit|MultiEdit|NotebookEdit|WebFetch|mcp__.*",
      "hooks": [{ "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/tool-run-log.py\"", "timeout": 5 }] },
    { "matcher": "WebFetch|WebSearch|Bash|mcp__.*",
      "hooks": [{ "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/untrusted-content-flag.py\"", "timeout": 5 }] },
    { "matcher": "Write|Edit|MultiEdit",
      "hooks": [{ "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/lint-on-edit.py\"", "timeout": 10 }] }
  ],
  "SessionStart": [
    { "matcher": "",
      "hooks": [{ "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/session-context.py\"", "timeout": 10 },
                { "type": "command",
                  "command": "python3 \"$HOME/.claude/hooks/version-watch.py\"", "timeout": 5 }] }
  ]
}
```

> 경로는 `~` 가 아니라 `$HOME` 을 쓴다 — `~` 는 따옴표 안에서 확장되지 않는다.

### 3. 설치 후

1. `~/.claude/CLAUDE.md` 의 **「이 환경」 절만** 당신 환경에 맞게 고친다. 나머지는 그대로 써도 된다.
2. **새 세션을 연다.** 훅·권한·스킬 변경은 현재 세션에 적용되지 않는다.
3. 아무 로봇 문제나 평소 말투로 물어본다 — 스킬 이름을 외울 필요 없다.

**선택 플러그인 (기본 꺼짐)** — `settings.json` 에 마켓만 등록돼 있고 `enabledPlugins` 는 `false` 다. 필요할 때 `/plugin` 에서 켠다.

| 플러그인 | 용도 | 주의 |
|---|---|---|
| [genjutsu](https://github.com/AThevon/genjutsu) (MIT) | 웹 UI 디자인 스킬 (`cast`·`paint`, ui-ux-pro-max 포함) | 4.1 `bunshin` 은 실행당 토큰 수백만 — 실행 전 비용 확인 게이트 있음 |
| [text-to-cad](https://github.com/earthtojake/text-to-cad) (MIT) | CAD·URDF·도면 스킬 + MCP `cad` (`uvx cadgen`) | 사용 통계 기본 전송 → `env.CADGEN_TELEMETRY=0` 으로 끔. `urdf`·`sdf` 스킬이 로봇 스킬과 라우팅이 겹칠 수 있다 |

**선택 설치 — 디자인·브라우저 외부 스킬 (이 레포에 들어 있지 않다)** — `design-system` 스킬의
「어느 스킬을 따를 것인가」 절 수동 스킬 표가 이 이름들을 가리킨다. 각자 원 레포의 버전·라이선스를 확인하고
`~/.claude/skills/<이름>/` 에 직접 넣는다. **전부 수동 호출 전용으로 둘 것을 권한다** — SKILL.md 프론트매터에
`disable-model-invocation: true` 한 줄. 자동 발동 디자인 스킬은 `design-system`·`ui-ux-design`·`frontend-design`
셋이면 충분하고, 더 늘리면 서로 요청을 가로챈다(대시보드 요청에 랜딩용 스킬이 열리는 식).

| 이름 | 출처 | 라이선스 | 주의 |
|---|---|---|---|
| `web-design-guidelines` | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) (규칙 원문 [web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines)) | MIT | 운영 콘솔용 발췌는 `design-system/references/web-interface-checklist.md` 에 포함 |
| Emil 스킬 (`remove-animations` `review-animations` `animate` `break-ui` 등 20개) | [emilkowalski/skills](https://github.com/emilkowalski/skills) | MIT | 마크다운뿐. `design-system` §7 「빼는 기준」에 요약 |
| `hallmark` | [Nutlope/hallmark](https://github.com/Nutlope/hallmark) | MIT | `install-hook.mjs`·`install.mjs` 는 settings.json 에 훅을 등록한다 — 실행하지 않는다. 이미지 생성 스크립트는 API 키가 있으면 외부로 보낸다. Node·Chrome 필요 |
| `design-taste-frontend` (taste-skill) | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | MIT | **프론트매터의 `hooks: Stop:` 블록은 지우고 넣는다** — 턴이 끝날 때마다 검사 스크립트가 돈다(timeout 600). 레포의 `install.sh` 는 심볼릭 링크라 버전 고정이 안 된다 |
| `ui-ux-pro-max` | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | MIT | 스크립트는 Python 표준 라이브러리만, 네트워크 없음 |
| `image-to-code` | [Leonxlnx/imagegen-skills](https://github.com/Leonxlnx/imagegen-skills) | MIT | 이미지 생성 도구 전제. 외부 생성 서비스로 시안을 보내기 전에 확인. 랜딩 기준 도구라 대시보드엔 판독성 점검을 더한다 |
| `agent-browser` | [vercel-labs/agent-browser](https://github.com/vercel-labs/agent-browser) | Apache-2.0 | npm CLI 필요. `agent-browser install` 은 Chrome for Testing 을 따로 받는다 — 시스템 Chrome 이 있으면 생략 가능 |
| `webapp-testing` | [anthropics/skills](https://github.com/anthropics/skills/tree/main/skills/webapp-testing) | Apache-2.0 | Anthropic 공식. 자동 발동으로 둬도 된다. Playwright 버전을 설치된 브라우저 빌드에 맞춰 고정 |
| Impeccable (플러그인) | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | Apache-2.0 | 엔진이 디자인 선택 결과를 외부로 보낸다 → `settings.json` `env` 에 `IMPECCABLE_NO_TELEMETRY=1`·`IMPECCABLE_NO_UPDATE_CHECK=1`. 플러그인 훅(모든 편집에 엔진 실행)을 끄려면 `IMPECCABLE_HOOK_DISABLED=1`. 텔레메트리를 꺼도 roll 기능은 쓰는 순간 서버에 요청한다. 플러그인 스킬 SKILL.md 에 `disable-model-invocation: true` (업데이트마다 다시) |

**선택 연동 — 디자인 MCP (외부 서비스, 이 레포가 설정하지 않는다)** — `design-system` 의
`references/reference-extraction.md` §4·§5 가 쓰는 법과 실측 결과를 담고 있다. 연결은 각자 계정으로 한다.

| 서비스 | 쓰는 자리 | 연결 · 주의 |
|---|---|---|
| Figma MCP | 컨셉 여러 개를 한 페이지에 나란히 올려 고르고, 사람이 다듬는 곳. 팀 라이브러리(토큰·컴포넌트)가 있으면 그 기준으로 | Figma 공식 MCP/플러그인. 유료 플랜 기능이 섞여 있다 |
| Google Stitch MCP | 분위기·색·글꼴 후보를 빠르게 여러 개 보기 (탐색 전용) | `read -s STITCH_API_KEY` 로 받은 뒤 `claude mcp add --transport http -s user stitch https://stitch.googleapis.com/mcp --header "X-Goog-Api-Key: $STITCH_API_KEY"` — 키를 명령줄에 직접 쓰지 않는다. 결과는 사양을 지어내고 레이아웃이 비슷하게 나온다 → 사실 대조 후 우리 토큰·lint 로 다시 만든다 |

### 요구사항

- Claude Code
- **Python 3.8+** (훅이 python3 로 실행된다. 이것만 필수다)
- PyYAML — 검증 스크립트에만 필요 (`pip install pyyaml`)
- ROS 2 는 **없어도 된다.** ROS 2 스킬이 안 열릴 뿐 나머지는 그대로 동작한다.

### 제거

```bash
rm -rf ~/.claude/{skills,agents,commands,hooks,bin,eval-harness}
cp -a ~/.claude/backups/pre-install-<타임스탬프>/. ~/.claude/
```

---

## Usage

### 1. 그냥 말한다 — 스킬은 알아서 열린다

```
"nav2에서 로봇이 좁은 통로를 못 지나가"        → nav2
"포인트클라우드가 이미지랑 안 겹쳐"             → robot-calibration
"ACT랑 diffusion policy 중에 뭐 써야 돼?"      → imitation-learning
"공장이 폐쇄망인데 어떻게 배포하지"             → robot-networking
"sim에선 되는데 실기에서 넘어져"                → legged-rl
```

**증상을 그대로 말하는 것이 가장 잘 걸린다.** 스킬 이름은 몰라도 된다.
확실히 열고 싶으면 `/nav2` 처럼 직접 호출한다.

### 2. 에이전트는 이름을 불러야 온다

```
"ros2-reviewer로 이 PR 검수해줘"
"robot-safety-reviewer 돌려서 실기 투입 전 점검해줘"
"robotics-architect로 이 워크스페이스 구조 파악해줘"
```

목록에 있다고 자동으로 불리지 않는다. 실제로 이 셋을 가장 많이 쓴다.

### 3. 자주 쓰는 커맨드

```
/robot:diagnose     로봇이 이상할 때 계층별 진단 (프로세스→토픽→QoS→시간→TF→좌표계)
/robot:preflight    실기 투입 전 점검
/robot:bag-analyze  rosbag 분석
/robot:tuning-log   파라미터 튜닝 기록·비교
/setup:tree         무엇이 있는지 전체 도식 (스킬 카테고리·에이전트·커맨드·훅)
/setup:audit        이 세팅 자체의 구조·참조 무결성 점검
/setup:project-check  지금 프로젝트에 맞는 스킬·opt-in 훅을 근거 파일과 함께 제안 (읽기만)
```

### 4. 무엇이 있는지 보기 — `bin/setup-tree.py`

스킬이 89개라 목록만으로는 안 잡힌다. 카테고리별 트리로 본다.

```bash
python3 ~/.claude/bin/setup-tree.py            # 전체 (약 110줄)
python3 ~/.claude/bin/setup-tree.py 캘리브레이션 # 이름·설명에 걸리는 것만
python3 ~/.claude/bin/setup-tree.py -d         # 스킬마다 설명 한 줄까지
python3 ~/.claude/bin/setup-tree.py --check    # 분류표 ↔ 디스크 대조
```

Claude 안에서는 `/setup:tree` 로도 같은 것이 나오지만, **그냥 훑어볼 거면
터미널에서 직접 실행하는 쪽이 낫다** — 색이 살아 있고 출력이 모델 컨텍스트를
거치지 않는다. 세션 시작 배너도 이 명령을 이유와 함께 안내한다.

스킬을 직접 추가하면 `미분류` 그룹에 모여서 보인다. 정상이고 `--check` 도 통과한다.
제자리에 넣으려면 `bin/setup-tree.py` 의 `SKILL_GROUPS` 에 이름을 추가하면 된다.

---

## Hooks

무엇이 자동으로 막히는지 미리 알아두면 당황하지 않는다.

| 훅 | 차단(deny) | 확인(ask) |
|---|---|---|
| `dangerous-command-guard` | `rm -rf /`·`~`, mkfs, `dd` to `/dev/`, `curl \| sh`, 개인키 출력, `DROP DATABASE prod*` | **로봇 실기 구동 명령 전부**, `rm -r`, rosbag/데이터셋 삭제, `sudo`, `git push --force`, docker prune |
| `secret-scanner` | 시크릿이 든 파일 쓰기, 시크릿이 실린 외부 요청(`WebFetch`·`WebSearch`·MCP 인자) (AWS/GitHub/Anthropic/Google 키, 개인키, JWT, DB URL) | — |
| `ros2-workspace-guard` | `build/`·`install/`·`log/`·`/opt/ros`·site-packages 의 ROS 패키지 편집 | — |
| `session-context` | (차단 없음 — 세션 시작 시 프로젝트 정보·`.claude/HANDOFF.md` 인수인계 주입) | — |
| `version-watch` | (차단 없음 — Claude Code 버전이 올랐을 때만 알림) | — |
| `tool-run-log` | (차단 없음 — 도구 실행을 `~/.claude/logs/` 에 기록, 같은 명령 3회 연속이면 경고) | — |
| `untrusted-content-flag` | (차단 없음 — 외부에서 가져온 내용에 지시문이 섞이면 경고 표시) | — |
| `lint-on-edit` | (차단 없음 — 편집한 `.py` 에 `ruff check --no-fix` 결과를 붙인다. 프로젝트 루트에 `.claude/lint-on-edit` 파일을 만든 프로젝트만, ruff 가 없으면 건너뜀) | — |

**복합 명령도 분해해서 검사한다.** `cd ws && source install/setup.bash && ros2 launch ...`
처럼 앞에 안전한 명령을 붙여도 실기 구동은 잡힌다.

**`secret-scanner` 는 디스크의 파일이 아니라 "앞으로 기록될 내용"을 본다.**
`Write.content` / `Edit.new_string` / `MultiEdit.edits` 를 검사하므로 파일에 쓰이기 **전에** 막힌다.

### 왜 훅을 직접 썼나

기존 공개 세팅의 훅을 가져다 쓰려다 그만뒀다.
어떤 저장소의 훅 20개 중 10개가 입력을 `process.argv[2]` 로 읽고 있었다.
**Claude Code 는 훅에 stdin 으로 JSON 을 넘긴다.** 그대로 설치하면 **조용히 아무 동작도 안 한다** —
보호되고 있다고 믿는데 실제로는 아무것도 막히지 않는 상태가 제일 나쁘다.
출력 포맷도 구식(`{"decision":"block"}`)이라 현재 규격
(`hookSpecificOutput.permissionDecision`)과 맞지 않았다.

그래서 전부 직접 쓰고 **테스트 150종 이상**을 붙였다.

```bash
for t in ~/.claude/hooks/test_*.py; do python3 "$t"; done
```

> **pytest 로는 안 돌아간다.** 모듈 레벨에서 `main()` 을 호출하는 standalone 스크립트라
> 수집 단계에서 `INTERNALERROR` 가 난다. `python3` 로 직접 실행할 것.
> 훅이 자기 자신을 stdin JSON 으로 실행해 판정을 받아오는 구조다
> (Bash 로 테스트하면 훅이 테스트 명령 자체를 차단한다).

오탐 방지 케이스를 차단 케이스만큼 넣었다. 과하게 막는 훅은 결국 꺼지기 때문이다 —
`build_map.py`, `install_deps.sh`, `logger_utils.py`, `.env.example`,
`AKIAIOSFODNN7EXAMPLE`(AWS 공식 예제값), `os.getenv(...)` 는 전부 통과해야 한다.

---

## Permissions

| 분류 | 대상 |
|---|---|
| **자동 허용 (98)** | 읽기 계열 전부, `colcon build/test`, `pytest`, `ros2` **조회** 명령(list/info/echo/hz/get), git 읽기 |
| **확인 (17)** | `ros2 run/launch/topic pub/param set/service call/action send_goal/bag record·play`, `sudo`, `git push`, `docker run/rm` |
| **차단 (6)** | `~/.ssh/**`, `~/.aws/credentials`, `~/.claude/.credentials.json`, gcloud/docker/netrc 자격증명 읽기 |

원칙 하나: **하드웨어를 실제로 움직이는 명령은 절대 자동 허용하지 않는다.** 최대가 "확인" 이다.

---

## CLAUDE.md

매 세션 로드되므로 짧게 유지한다. 요점:

- **반론 제기** — 더 나은 방법이 있거나 문제가 보이면 작업 **전에** 짚는다. Yes-man 금지.
  (한 번 짚고 사용자가 그대로 가겠다고 하면 그 결정을 따르고 전체를 완성한다)
- **실기와 시뮬을 구분한다.** 모호하면 먼저 확인한다.
- **실기 구동 명령은 실행하지 않는다** — 명령어를 보여주고 사용자가 실행한다.
- **계층부터 배제한다** — 프로세스 생존 → 토픽 흐름 → QoS → 시간 → TF → 좌표계·단위 →
  캘리브레이션 → **그 다음이** 알고리즘. 알고리즘부터 의심하면 대부분 시간을 버린다.
- **단위·좌표계·부호를 명시한다** — rad/deg, m/mm, 어느 frame.
  쿼터니언 순서는 ROS `(x,y,z,w)` / Eigen 생성자 `(w,x,y,z)` 로 **다르다**.
- **파라미터는 한 번에 하나씩** 바꾸고 기록한다. 물리적 의미를 말할 수 없으면 바꾸지 않는다.
- **성능은 N회 측정치로** 말한다. 1회 성공은 근거가 아니다.
- **같은 증상을 3번 고쳐도 안 되면 멈추고 보고한다.** 네 번째 시도부터는 대개 같은 가설의 변형이다.
- 긴 명령(`colcon build`, 학습 스크립트)은 백그라운드로 돌린다.

---

## Extending

**`setup-maintenance` 스킬을 먼저 연다.** 거기에 있는 것:
무엇을 스킬/에이전트/커맨드/훅 중 어디에 넣을지, 스킬·훅 작성 규칙, 변경 후 검증 스크립트.

핵심 규칙 몇 가지:

- **스킬 경로는 반드시 `skills/<name>/SKILL.md`.** 평면 `.md` 는 인식되지 않는다.
- **`description` 이 곧 검색 인덱스다.** 사용자가 실제로 칠 단어를 넣는다 — 증상 표현, 도구 이름.
- **훅 입력은 stdin JSON.** 함부로 `allow` 를 반환하지 않는다(사용자 권한 설정을 우회하게 된다).
  파싱 실패 시 조용히 통과시킨다 — 훅 버그가 작업을 막으면 안 된다.
- **항상 로드되는 파일에 날짜·개수·측정치를 쓰지 않는다.** 계속 낡은 근거를 주입하게 된다.
  (이 규칙은 실제로 이 세팅이 자기 문서에서 세 번 어겨서 생겼다)
- **에이전트는 신중히 추가한다.** 이름+설명이 항상 컨텍스트에 상주한다. 스킬은 그렇지 않다.

변경 후 검증:

```bash
cd ~/.claude
python3 -c "import json,os,sys; d=json.load(open('settings.json')); \
[print('OK' if os.path.isfile(os.path.expandvars(h['command'].split(None,1)[1].strip('\"'))) else 'MISSING', h['command']) \
 for ev in d['hooks'].values() for g in ev for h in g['hooks']]"
for t in hooks/test_*.py; do python3 "$t" >/dev/null && echo "OK $t" || echo "FAIL $t"; done
```

**훅·권한·스킬 변경은 새 세션부터 적용된다.** 같은 세션에서 확인하려 하지 않는다.

---

## FAQ

| 증상 | 확인 |
|---|---|
| 스킬이 안 열림 | `description` 에 그 상황 단어가 있는지. `/스킬이름` 으로 직접 호출해보기 |
| 훅이 과하게 막음 | 사유 메시지를 읽는다. 반복되면 `hooks/*.py` 의 패턴을 조정하고 **테스트를 추가**한다 |
| 훅 테스트가 pytest 에서 `INTERNALERROR` | 정상이다. `python3 hooks/test_*.py` 로 직접 실행 |
| 권한 확인이 너무 자주 뜸 | 안전한 명령이면 `settings.json` 의 `allow` 에 추가 (**실기 구동은 제외**) |
| 다른 머신에서 훅이 무동작 | `settings.json` 의 훅 경로가 절대경로인지 확인 (`$HOME` 기준이어야 한다) |
| 되돌리고 싶음 | `~/.claude/backups/pre-install-<타임스탬프>/` |

**이 세팅은 한국어 기준이다.** `CLAUDE.md` 의 「응답 언어」 절을 지우면 영어로 답한다.
스킬 트리거 설명은 한국어·영어가 섞여 있어 영어로 물어도 라우팅은 동작한다.

---

## Contributing

이슈·PR 환영. 특히:

- **스킬 내용이 틀렸다** — 가장 중요하다. 틀린 지식을 자신 있게 말하는 세팅은 없느니만 못하다.
- 훅 오탐 사례 (막히면 안 되는 것이 막혔다)
- 다른 로봇 플랫폼·다른 ROS 배포판에서의 차이

훅을 고치는 PR 은 **테스트를 함께** 넣어주면 좋다.

## License

MIT ([LICENSE](LICENSE)).
단, 여러 오픈소스에서 가져온 파일이 포함되어 있고 **해당 파일은 원 라이선스를 따른다.**
출처 전체 목록은 [NOTICE](NOTICE) 를 볼 것 —
`awesome-claude-code-toolkit`(Apache-2.0) · `Jeffallan/claude-skills`(MIT) ·
`ros2-engineering-skills`(Apache-2.0) · `robotics-agent-skills`(Apache-2.0) 등.

출처 표기가 틀렸거나 라이선스 조건이 맞지 않는 부분이 있으면 **이슈로 알려주면 즉시 고치거나
해당 파일을 제거하겠다.**
