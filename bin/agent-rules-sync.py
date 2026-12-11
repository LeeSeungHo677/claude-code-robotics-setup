#!/usr/bin/env python3
"""다른 에이전트 CLI(Codex·Gemini)에 CLAUDE.md 의 안전 규칙만 옮긴다.

  python3 ~/.claude/bin/agent-rules-sync.py           # ~/.codex/AGENTS.md, ~/.gemini/GEMINI.md 갱신
  python3 ~/.claude/bin/agent-rules-sync.py --check   # 어긋났으면 exit 1 (audit-checks 가 쓴다)

왜: 같은 기계에서 codex·gemini 도 쓰는데(예: Mundo 의 복원 에이전트 기본값이 Codex) 그쪽엔
"하드웨어 명령을 직접 실행하지 않는다" 같은 규칙이 없었다 (2026-12-11 검수).
손으로 복사하면 CLAUDE.md 가 바뀔 때 어긋나므로 생성한다. 대상 파일을 직접 고치지 않는다.
옮기는 것: 「로봇 작업 기본 규칙」 과 「안전」 절 전체. 응답 형식·컨텍스트 효율 같은 Claude 전용 내용은 옮기지 않는다.
"""
import os
import re
import sys

HOME = os.path.expanduser("~")
SECTIONS = ("로봇 작업 기본 규칙", "안전")
MARK = "<!-- 생성 파일: ~/.claude/bin/agent-rules-sync.py 가 ~/.claude/CLAUDE.md 에서 만든다. 여기를 고치지 말 것. -->"


def targets(home=HOME):
    return [os.path.join(home, ".codex", "AGENTS.md"), os.path.join(home, ".gemini", "GEMINI.md")]


def extract(claude_md):
    """## 제목 단위로 나눠 SECTIONS 만 순서대로 돌려준다. 없는 절이 있으면 ValueError."""
    parts = re.split(r"(?m)^## ", claude_md)
    found = {}
    for p in parts[1:]:
        title, _, body = p.partition("\n")
        key = title.strip()
        for s in SECTIONS:
            if key.startswith(s):
                found[s] = "## " + key + "\n" + body.rstrip() + "\n"
    missing = [s for s in SECTIONS if s not in found]
    if missing:
        raise ValueError(f"CLAUDE.md 에 절이 없음: {missing}")
    return [found[s] for s in SECTIONS]


def render(claude_md):
    body = "\n".join(extract(claude_md))
    # Claude 전용 지시(스킬·에이전트 이름)는 다른 CLI 에서 의미가 없다 — 줄째 빼지 않고 한 줄로 알린다
    head = ("# 공통 안전 규칙 (Claude Code 세팅에서 옮김)\n\n" + MARK + "\n\n"
            "아래에 나오는 스킬·에이전트 이름(`ros2-engineering`, `setup-maintenance` 등)은 Claude Code 전용이다. "
            "이 CLI 에서는 무시하되 **규칙 자체는 그대로 따른다.**\n\n")
    return head + body


def main(argv, home=HOME):
    src = os.path.join(home, ".claude", "CLAUDE.md")
    want = render(open(src, encoding="utf-8").read())
    check = "--check" in argv
    bad = []
    for t in targets(home):
        if not os.path.isdir(os.path.dirname(t)):
            continue                      # 그 CLI 가 없는 기계
        cur = open(t, encoding="utf-8").read() if os.path.exists(t) else None
        if cur == want:
            continue
        if check:
            bad.append(t)
            continue
        if cur is not None and MARK not in cur:
            print(f"건너뜀 — 손으로 쓴 파일로 보인다(생성 표식 없음): {t}")
            bad.append(t)
            continue
        with open(t, "w", encoding="utf-8") as f:
            f.write(want)
        print(f"갱신: {t}")
    if check:
        print("일치" if not bad else "어긋남: " + ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
