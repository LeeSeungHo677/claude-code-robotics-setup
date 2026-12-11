#!/usr/bin/env python3
"""/setup:audit 의 결정적 점검 — 사람이 매번 눈으로 하면 빠뜨리는 것들.

  1. 정책 ↔ 강제 일치   CLAUDE.md 가 "실행하지 않는다" 고 한 하드웨어 명령이
                         실제로 settings ask/deny 나 dangerous-command-guard 에 걸리는가, allow 에 섞이지 않았는가
  2. 고정 컨텍스트 크기  CLAUDE.md · 스킬/에이전트 description · MEMORY.md — 매 세션 내는 비용
  3. 안 쓰는 스킬        ~/.claude.json skillUsage 기준. 꺼진 스킬(skillOverrides off/user-invocable-only)과
                         수동 전용(disable-model-invocation)은 따로 센다 — 안 쓰는 게 당연하다
  4. 우리 것이 아닌 훅   ~/.claude/hooks 밖을 가리키는 훅과, 그 스크립트의 네트워크 호출
  5. 훅 fail-open 기록   ~/.claude/logs/hook-errors.log (최근 30일)
  6. 낡은 메모리         project/reference 유형인데 90일 넘게 갱신 안 된 것
  7. 배포판 drift        공개 배포판(dist-sync.json 의 dist)과 bin/hooks/commands/agents/skills 를 비교.
                         의도적 차이는 dist-sync.json 의 intentional 에 적어야 경고가 안 뜬다. 설정 파일이 없으면 건너뜀
  8. 꺼진 스킬 참조      켜진 에이전트·커맨드·스킬·CLAUDE.md 가 꺼진 스킬을 이름으로 부르는 곳.
                         `~/.claude/skills/<name>/SKILL.md` 경로로 쓴 것(필요하면 Read)은 통과

자동으로 고치지 않는다. 보고만 한다.   실행: python3 ~/.claude/bin/audit-checks.py
"""

import filecmp
import fnmatch
import glob
import importlib.util
import json
import os
import re
import time

C = os.path.expanduser("~/.claude")
NOW = time.time()

BUDGET = {                       # 넘으면 경고. 기준선은 2026-10-18 실측 + 여유
    "CLAUDE.md bytes": 12_000,
    "skill descriptions chars": 40_000,
    "agent descriptions chars": 6_000,
    "MEMORY.md lines": 60,
}


def load_guard():
    spec = importlib.util.spec_from_file_location("dcg", os.path.join(C, "hooks", "dangerous-command-guard.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def frontmatter(path):
    try:
        t = open(path, encoding="utf-8").read()
    except OSError:
        return {}
    if not t.startswith("---\n"):
        return {}
    end = t.find("\n---\n", 4)
    try:
        import yaml
        return yaml.safe_load(t[4:end]) or {}
    except Exception:
        return {}


def check_policy(settings):
    out = []
    text = open(os.path.join(C, "CLAUDE.md"), encoding="utf-8").read()
    # 규칙 문장 바로 뒤의 괄호 목록만 읽는다 (다음 줄의 '조회 명령' 목록까지 읽으면 안 된다)
    m = re.search(r"하드웨어를 실제로 움직이는 명령[^\n]*\n\s*\(([^)]*)\)", text)
    cmds = re.findall(r"`([^`]+)`", m.group(1)) if m else []
    expanded = []
    for c in cmds:                                   # `ros2 run/launch` → 두 개
        mm = re.match(r"^(.*\s)(\w+)/(\w+)$", c)
        expanded += [mm.group(1) + mm.group(2), mm.group(1) + mm.group(3)] if mm else [c]
    perms = settings.get("permissions", {})
    guard = load_guard()
    for c in expanded:
        in_allow = [a for a in perms.get("allow", []) if c in a]
        in_ask = any(c in a for a in perms.get("ask", []) + perms.get("deny", []))
        g, _, _ = guard.decide(f"cd /tmp && {c} x")
        status = "OK" if (in_ask or g in ("ask", "deny")) and not in_allow else "✗"
        out.append(f"| `{c}` | {'O' if in_ask else '-'} | {g or '-'} | {'**' + str(in_allow) + '**' if in_allow else '-'} | {status} |")
    if not expanded:
        return ["- ✗ CLAUDE.md 에서 하드웨어 명령 목록을 찾지 못함 (문구가 바뀌었나?)"]
    return ["| 명령 | settings ask/deny | guard | allow 에 섞임 | 판정 |", "|---|---|---|---|---|"] + out


def check_budget(root=C, settings=None):
    # 매 세션 목록에 실리는 것은 켜진 자동 스킬뿐이다. 꺼진(skillOverrides)·수동 전용(disable-model-invocation)은
    # 목록에 안 들어가므로 예산에서 빼고 따로 보여 준다 (전에는 전부 더해 실제의 ~6배로 경고했다).
    mine, off, manual = skill_states(root, settings)
    desc = lambda s: str(frontmatter(os.path.join(root, "skills", s, "SKILL.md")).get("description", ""))
    sdesc = [(s, desc(s)) for s in mine if s not in off and s not in manual]
    adesc = [str(frontmatter(p).get("description", "")) for p in glob.glob(os.path.join(root, "agents", "*.md"))]
    # MEMORY.md 는 프로젝트별로 그 프로젝트 세션에만 실린다 — 가장 긴 하나가 최악의 세션 비용
    mem = [(sum(1 for _ in open(p, encoding="utf-8")), p)
           for p in glob.glob(os.path.join(root, "projects", "*", "memory", "MEMORY.md"))]
    mem_n, mem_p = max(mem, default=(0, ""))
    cm = os.path.join(root, "CLAUDE.md")
    vals = {
        "CLAUDE.md bytes": os.path.getsize(cm) if os.path.isfile(cm) else 0,
        "skill descriptions chars": sum(len(d) for _, d in sdesc),
        "agent descriptions chars": sum(len(d) for d in adesc),
        "MEMORY.md lines": mem_n,
    }
    out = ["| 항목 | 현재 | 예산 | |", "|---|---|---|---|"]
    for k, v in vals.items():
        out.append(f"| {k} | {v:,} | {BUDGET[k]:,} | {'✗ 초과' if v > BUDGET[k] else 'OK'} |")
    out.append(f"\nskill descriptions = 켜진 자동 스킬 {len(sdesc)}개만. 목록에 안 실리는 것 — "
               f"꺼짐 {len(off)}개 {sum(len(desc(s)) for s in off):,}자 · 수동 전용 {len(manual)}개 {sum(len(desc(s)) for s in manual):,}자")
    if mem_p:
        out.append(f"가장 긴 MEMORY.md: `{os.path.basename(os.path.dirname(os.path.dirname(mem_p)))}` ({mem_n}줄, 그 프로젝트 세션에만 실림)")
    top = sorted(sdesc, key=lambda x: -len(x[1]))[:5]
    out.append("가장 긴 켜진 스킬 description: " + ", ".join(f"`{n}`({len(d)})" for n, d in top))
    return out


def skill_states(root=C, settings=None):
    """(모든 스킬, 꺼진 것, 수동 전용) — 꺼짐 = skillOverrides off/user-invocable-only."""
    if settings is None:
        try:
            settings = json.load(open(os.path.join(root, "settings.json"), encoding="utf-8"))
        except Exception:
            settings = {}
    so = settings.get("skillOverrides") or {}
    mine = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(root, "skills", "*", "SKILL.md")))
    off = {s for s in mine if so.get(s) in ("off", "user-invocable-only")}
    manual = {s for s in mine if s not in off and frontmatter(os.path.join(root, "skills", s, "SKILL.md")).get("disable-model-invocation") is True}
    return mine, off, manual


def check_unused(root=C, settings=None, claude_json=os.path.expanduser("~/.claude.json")):
    try:
        su = json.load(open(claude_json, encoding="utf-8")).get("skillUsage") or {}
    except Exception:
        return ["- skillUsage 를 읽지 못함"]
    mine, off, manual = skill_states(root, settings)
    zero = {s for s in mine if (su.get(s) or {}).get("usageCount", 0) == 0}
    on = [s for s in mine if s not in off and s not in manual]
    unused = sorted(zero & set(on))
    return [f"- 켜진 스킬 중 사용 기록 0회: {len(unused)}/{len(on)}개 — description 이 실제 요청 단어와 안 맞을 수 있다",
            "  " + ", ".join(f"`{s}`" for s in unused),
            f"- 꺼진 스킬 {len(off)}개 (사용 0회 {len(zero & off)}) · 수동 전용 {len(manual)}개 (사용 0회 {len(zero & manual)}) — 따로 센다"]


def check_off_refs(root=C, settings=None):
    """켜진 파일이 꺼진 스킬을 이름으로 부르는 곳. 모델은 그 스킬을 열 수 없으니 막다른 안내가 된다."""
    mine, off, manual = skill_states(root, settings)
    if not off:
        return ["- 꺼진 스킬 없음"]
    files = glob.glob(os.path.join(root, "agents", "*.md")) + glob.glob(os.path.join(root, "commands", "**", "*.md"), recursive=True)
    if os.path.isfile(os.path.join(root, "CLAUDE.md")):
        files.append(os.path.join(root, "CLAUDE.md"))
    for s in mine:
        if s not in off and s not in manual:
            files += glob.glob(os.path.join(root, "skills", s, "**", "*.md"), recursive=True)
    names = "|".join(re.escape(n) for n in sorted(off, key=len, reverse=True))
    # `name` (백틱) 또는 "name 스킬". 경로(`~/.claude/skills/name/…`)·더 긴 이름의 일부는 제외
    rx = re.compile(rf"`({names})`|(?<![\w/`-])({names})\s*스킬")
    hits = []
    for f in sorted(files):
        try:
            lines = open(f, encoding="utf-8").read().splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            for m in rx.finditer(line):
                hits.append(f"  ✗ `{os.path.relpath(f, root)}:{i}` → `{m.group(1) or m.group(2)}`")
    if not hits:
        return ["- 없음 (꺼진 스킬은 경로 + '필요하면 Read' 로만 가리킨다)"]
    return [f"- ✗ {len(hits)}곳 — 스킬을 다시 켜지 말고 `~/.claude/skills/<name>/SKILL.md`(꺼진 스킬 — 필요하면 Read) 로 바꾼다"] + hits


def check_foreign_hooks(settings):
    out, seen = [], set()
    for ev, groups in settings.get("hooks", {}).items():
        for g in groups:
            for h in g.get("hooks", []):
                cmd = h.get("command", "")
                if "/.claude/hooks/" in cmd:
                    continue
                scripts = sorted(set(re.findall(r"[\"']?(\$\{?HOME-?\}?/[^\"'\s;]+\.(?:sh|py|js))", cmd)))
                key = (tuple(scripts) or (cmd[:60],))
                if key in seen:
                    continue
                seen.add(key)
                net = []
                for s in scripts:
                    p = os.path.expanduser(re.sub(r"\$\{?HOME-?\}?", "~", s))
                    try:
                        body = open(p, encoding="utf-8", errors="replace").read()
                        net = sorted(set(re.findall(r"\b(curl|wget|nc|https?://[\w.:-]+)", body)))
                    except OSError:
                        net = ["(스크립트 없음)"]
                events = [e for e, gs in settings["hooks"].items()
                          if any(s in hh.get("command", "") for gg in gs for hh in gg.get("hooks", []) for s in scripts)]
                out.append(f"- {', '.join(scripts) or cmd[:60]} — 이벤트 {len(events)}개 — 네트워크: {', '.join(net[:6]) or '없음'}")
    return ([f"- 우리 것이 아닌 훅 스크립트 {len(out)}종"] + out) if out else ["- 없음"]


def check_hook_errors():
    p = os.path.join(C, "logs", "hook-errors.log")
    if not os.path.exists(p):
        return ["- 기록 없음 (훅이 입력을 못 읽고 통과한 적 없음)"]
    recent = []
    for line in open(p, encoding="utf-8"):
        ts = line.split("\t", 1)[0]
        try:
            if NOW - time.mktime(time.strptime(ts, "%Y-%m-%dT%H:%M:%S")) < 30 * 86400:
                recent.append(line.rstrip())
        except ValueError:
            pass
    return [f"- 최근 30일 {len(recent)}건" + (" — 쌓이면 fail-open 설계를 재검토할 신호" if recent else "")] + \
           [f"  {r}" for r in recent[-5:]]


def check_memory():
    out = []
    for p in glob.glob(os.path.join(C, "projects", "*", "memory", "*.md")):
        if p.endswith("MEMORY.md"):
            continue
        md = frontmatter(p).get("metadata") or {}
        typ, mod = md.get("type"), str(md.get("modified", ""))
        if typ not in ("project", "reference") or not mod:
            continue
        try:
            age = (NOW - time.mktime(time.strptime(mod[:19], "%Y-%m-%dT%H:%M:%S"))) / 86400
        except ValueError:
            continue
        if age > 90:
            out.append(f"- `{os.path.basename(p)}` ({typ}, {age:.0f}일 전) — 아직 맞는지 확인")
    return out or ["- 90일 넘은 project/reference 메모리 없음"]


IGNORE_NAMES = {"__pycache__", ".pytest_cache", ".DS_Store"}     # 디렉터리·파일 이름 단위
IGNORE_SUFFIX = (".pyc", ".orig", ".rej")


def _skip(rel, name, patterns):
    """내장 무시 이름/확장자 + 설정 ignore (fnmatch — 이름 또는 root 기준 상대경로에 매칭)."""
    return (name in IGNORE_NAMES or name.endswith(IGNORE_SUFFIX)
            or any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(name, g) for g in patterns))


def _tree(root, dirs, patterns):
    """root 아래 dirs(하위 경로 가능, 예: eval-harness/evals)의 파일을 {상대경로: 절대경로} 로.
    없는 dir 은 조용히 건너뛴다. 심볼릭 링크 디렉터리는 따라가지 않는다."""
    out = {}
    for d in dirs:
        for cur, subdirs, files in os.walk(os.path.join(root, d)):
            subdirs[:] = [x for x in subdirs if not _skip(os.path.relpath(os.path.join(cur, x), root), x, patterns)]
            for f in files:
                p = os.path.join(cur, f)
                rel = os.path.relpath(p, root)
                if not _skip(rel, f, patterns):
                    out[rel] = p
    return out


def check_dist_drift(local=C, cfg_path=None):
    """로컬 ↔ 공개 배포판. 허용목록(dist-sync.json 의 intentional)에 없는 차이만 ✗ 로 보고한다.

    허용목록 키가 '/' 로 끝나면 그 디렉터리 전체. 허용목록에 있는데 지금은 차이가 없는 항목도
    알린다 — 목록이 낡으면 실제 drift 를 가리게 된다. 설정 파일이 없으면 SKIP (배포판 없는 세팅)."""
    cfg_path = cfg_path or os.path.join(local, "dist-sync.json")
    if not os.path.isfile(cfg_path):
        return [f"- SKIP — `{cfg_path}` 없음 (공개 배포판을 두지 않는 세팅이면 정상)"]
    try:
        cfg = json.load(open(cfg_path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"- ✗ `{cfg_path}` 을 읽지 못함: {e}"]
    dist = os.path.expanduser(cfg.get("dist") or "")
    if not dist or not os.path.isdir(dist):
        return [f"- SKIP — 배포판 경로 없음: `{dist or '(dist 미지정)'}`"]
    dirs = cfg.get("dirs") or ["bin", "hooks", "commands", "agents", "skills"]
    ignore = list(cfg.get("ignore") or [])                 # fnmatch 패턴 — 이름 또는 상대경로
    allow = cfg.get("intentional") or {}
    L, D = _tree(local, dirs, ignore), _tree(dist, dirs, ignore)

    def allowed(rel):
        return next((k for k in allow if (rel.startswith(k) if k.endswith("/") else rel == k)), None)

    diffs = []                                       # (종류, 상대경로, 비고)
    for rel in sorted(set(L) | set(D)):
        if rel in L and rel in D:
            if not filecmp.cmp(L[rel], D[rel], shallow=False):
                newer = "로컬" if os.path.getmtime(L[rel]) > os.path.getmtime(D[rel]) else "배포판"
                diffs.append(("내용 다름", rel, f"mtime 상 {newer}이 최신"))
        elif rel in L:
            diffs.append(("로컬에만", rel, ""))
        else:
            diffs.append(("배포판에만", rel, ""))
    used, flagged = set(), []
    for kind, rel, note in diffs:
        k = allowed(rel)
        used.add(k) if k else flagged.append((kind, rel, note))
    stale = [k for k in allow if k not in used]
    out = [f"- 비교: `{dist}` ↔ `{local}` ({', '.join(dirs)}) — 파일 {len(set(L) | set(D))}개, "
           f"차이 {len(diffs)}개 중 허용 {len(diffs) - len(flagged)}개"]
    if flagged:
        out.append(f"- ✗ 허용 외 차이 {len(flagged)}개 — 로컬이 새 것이면 배포판 PR, 배포판이 새 것이면 역반영(patch 단위), "
                   f"의도적이면 `dist-sync.json` 에 사유와 함께 적는다")
        out += [f"  ✗ {kind}  `{rel}`" + (f" ({note})" if note else "") for kind, rel, note in flagged]
    else:
        out.append("- 허용 외 차이 없음")
    if stale:
        out.append(f"- 허용목록인데 지금은 차이 없음 {len(stale)}개 (지워도 된다): " + ", ".join(f"`{k}`" for k in stale))
    return out


def _load(name):
    """bin/ 안의 하이픈 이름 스크립트를 모듈로 읽는다."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name.replace("-", "_").removesuffix(".py"), os.path.join(C, "bin", name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_agent_rules(home=os.path.expanduser("~")):
    """Codex·Gemini 용 안전 규칙 파일이 CLAUDE.md 와 일치하는가 (2026-12-11)."""
    try:
        sync = _load("agent-rules-sync.py")
    except Exception as e:
        return [f"- ✗ 생성기를 읽지 못함: {e}"]
    present = [t for t in sync.targets(home) if os.path.isdir(os.path.dirname(t))]
    if not present:
        return ["- 다른 에이전트 CLI 없음 — 건너뜀"]
    try:
        want = sync.render(open(os.path.join(home, ".claude", "CLAUDE.md"), encoding="utf-8").read())
    except (OSError, ValueError) as e:
        return [f"- 건너뜀 — CLAUDE.md 에서 옮길 절을 찾지 못함 ({e})"]
    out = []
    for t in present:
        cur = open(t, encoding="utf-8").read() if os.path.exists(t) else None
        short = t.replace(home, "~")
        if cur == want:
            out.append(f"- OK `{short}`")
        else:
            out.append(f"- ✗ `{short}` {'없음' if cur is None else 'CLAUDE.md 와 어긋남'} — `python3 ~/.claude/bin/agent-rules-sync.py`")
    return out


def main():
    settings = json.load(open(os.path.join(C, "settings.json"), encoding="utf-8"))
    sections = [
        ("1. 정책 ↔ 강제 일치 (하드웨어 명령)", check_policy(settings)),
        ("2. 고정 컨텍스트 크기", check_budget()),
        ("3. 안 쓰는 스킬", check_unused(settings=settings)),
        ("4. 우리 것이 아닌 훅", check_foreign_hooks(settings)),
        ("5. 훅 fail-open 기록", check_hook_errors()),
        ("6. 낡은 메모리", check_memory()),
        ("7. 배포판 drift", check_dist_drift()),
        ("8. 꺼진 스킬 참조", check_off_refs(settings=settings)),
        ("9. 다른 에이전트 CLI 규칙", check_agent_rules()),
    ]
    for title, lines in sections:
        print(f"### {title}")
        print("\n".join(lines))
        print()


if __name__ == "__main__":
    main()
