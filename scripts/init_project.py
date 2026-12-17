#!/usr/bin/env python3
"""
Connect a project to Sentinel Skills in one command.

  1. Builds the Project Knowledge Graph (.agent/KNOWLEDGE_GRAPH.md + knowledge-graph.json)
  2. Creates .agent/lessons.md (project lessons; global ones live in ~/.sentinel/lessons.md)
  3. Writes or refreshes a Sentinel section in AGENTS.md (read by Codex, OpenCode,
     Cursor, Antigravity and others) and, if missing, a CLAUDE.md that imports it
  4. Optionally installs a git pre-commit hook that runs the security scan on staged files
  5. Runs a baseline security scan (report only)

Usage: init_project.py [project] [--hook] [--skills-dir DIR] [--no-claude-md] [--no-scan]
"""
from __future__ import annotations

import argparse
import functools
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

print = functools.partial(print, flush=True)  # keep our lines in order with the subprocesses' output

REPO_DIR = Path(__file__).resolve().parent.parent
BEGIN = "<!-- sentinel-skills:begin -->"
END = "<!-- sentinel-skills:end -->"
HOOK_MARK = "# sentinel-skills pre-commit hook"

CANDIDATE_DIRS = [
    "~/.claude/skills",
    "~/.gemini/config/skills",
    "~/.agents/skills",
    "~/.codex/skills",
    "~/.config/opencode/skills",
]

SECTION = """{begin}
## Sentinel Skills workflow

Works with Antigravity, Claude Code, Codex, OpenCode, Cursor and any agent that reads this file.
Scripts live in `{skills}` (the folder where sentinel-skills is installed).

1. **Start with the map.** Read `.agent/KNOWLEDGE_GRAPH.md` and jump straight to the file and line you need.
   Check `imported_by` in `.agent/knowledge-graph.json` before changing a shared file's API.
2. **Read past lessons first.** `python3 {skills}/self-improve/scripts/log_lesson.py --list --top 20 --project .`
   (global `~/.sentinel/lessons.md` + project `.agent/lessons.md`). Don't repeat a known mistake.
3. **Security gate before editing sensitive code and before every commit:**
   `python3 {skills}/security-guard/scripts/security_scan.py --path . --changed`
   Fix every CRITICAL/HIGH finding before committing.
4. **Run the tests the cheap way:** `python3 {skills}/test-runner/scripts/run_tests.py .`
   (full log in `.agent/last-test-run.log`; grep it instead of rereading output).
5. **Learn.** After fixing a bug, build error or a user correction, log it:
   `python3 {skills}/self-improve/scripts/log_lesson.py --scope both --project . --category <Cat> --title "<Title>" --rule "<Root cause and fix>"`
6. **Refresh the map** after adding, moving or renaming files:
   `python3 {skills}/knowledge-graph/scripts/build_kg.py .`
{end}
"""

HOOK = """#!/bin/sh
{mark}
# Blocks commits with CRITICAL/HIGH security findings in staged files.
# Bypass once (after review) with: git commit --no-verify
python3 "{scan}" --path "$(git rev-parse --show-toplevel)" --staged --fail-on high
"""


def tilde(p: Path) -> str:
    home = str(Path.home())
    s = str(p)
    return "~" + s[len(home):] if s == home or s.startswith(home + os.sep) else s


def scanner_version(skills: Path) -> str | None:
    """VERSION of the security scanner in a skills folder (None for 1.x copies, which had none)."""
    scan = skills / "security-guard/scripts/security_scan.py"
    try:
        m = re.search(r'^VERSION = "([^"]+)"', scan.read_text(encoding="utf-8"), re.M)
    except OSError:
        return None
    return m.group(1) if m else None


def find_skills_dir(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    current = scanner_version(REPO_DIR / "skills")
    for c in CANDIDATE_DIRS:
        d = Path(c).expanduser()
        if not (d / "security-guard/scripts/security_scan.py").exists():
            continue
        found = scanner_version(d)
        if current is None or found == current:
            return d
        print(f"warning: outdated sentinel-skills in {d} ({found or '1.x'}, current {current}); "
              f"run ./install.sh update. Using {REPO_DIR / 'skills'} for now.", file=sys.stderr)
    return REPO_DIR / "skills"


def upsert_section(path: Path, section: str, title: str) -> str:
    if not path.exists():
        path.write_text(f"# {title}: Agent Instructions\n\n{section}", encoding="utf-8")
        return "created"
    text = path.read_text(encoding="utf-8")
    if BEGIN in text and END in text:
        start, stop = text.index(BEGIN), text.index(END) + len(END)
        new = text[:start] + section.rstrip("\n") + text[stop:]
        if new == text:
            return "unchanged"
        path.write_text(new, encoding="utf-8")
        return "refreshed"
    path.write_text(text.rstrip("\n") + "\n\n" + section, encoding="utf-8")
    return "appended"


def install_hook(project: Path, scan: Path) -> str:
    res = subprocess.run(["git", "rev-parse", "--git-path", "hooks"], cwd=project, capture_output=True, text=True)
    if res.returncode != 0:
        return "skipped (not a git repository)"
    hooks = (project / res.stdout.strip()).resolve()
    hooks.mkdir(parents=True, exist_ok=True)
    hook = hooks / "pre-commit"
    if hook.exists() and HOOK_MARK not in hook.read_text(encoding="utf-8", errors="ignore"):
        return f"skipped ({hook} already exists; add the scan line to it yourself)"
    hook.write_text(HOOK.format(mark=HOOK_MARK, scan=scan), encoding="utf-8")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return f"installed {hook}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Connect a project to Sentinel Skills.")
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--skills-dir", help="Where the skills are installed (default: auto-detect)")
    ap.add_argument("--hook", action="store_true", help="Install a git pre-commit security hook")
    ap.add_argument("--no-agents-md", action="store_true", help="Don't touch AGENTS.md")
    ap.add_argument("--no-claude-md", action="store_true", help="Don't create CLAUDE.md")
    ap.add_argument("--no-scan", action="store_true", help="Skip the baseline security scan")
    args = ap.parse_args(argv)

    project = Path(args.project).expanduser().resolve()
    if not project.is_dir():
        ap.error(f"{project} is not a directory")
    skills = find_skills_dir(args.skills_dir)
    build_kg = skills / "knowledge-graph/scripts/build_kg.py"
    scan = skills / "security-guard/scripts/security_scan.py"
    if not build_kg.exists() or not scan.exists():
        ap.error(f"sentinel scripts not found under {skills}; run ./install.sh first or pass --skills-dir")
    print(f"Using skills from {tilde(skills)}")

    agent_dir = project / ".agent"
    agent_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(build_kg), str(project)], check=True)  # prints its own summary

    lessons = agent_dir / "lessons.md"
    if not lessons.exists():
        lessons.write_text(f"# {project.name} Learned Lessons\n", encoding="utf-8")
        print(f"Created {lessons.relative_to(project)}")

    if not args.no_agents_md:
        section = SECTION.format(begin=BEGIN, end=END, skills=tilde(skills))
        state = upsert_section(project / "AGENTS.md", section, project.name)
        print(f"AGENTS.md: {state}")
        claude = project / "CLAUDE.md"
        if not args.no_claude_md:
            if not claude.exists():
                claude.write_text("@AGENTS.md\n", encoding="utf-8")
                print("CLAUDE.md: created (imports AGENTS.md for Claude Code)")
            elif "@AGENTS.md" not in claude.read_text(encoding="utf-8", errors="ignore"):
                print("CLAUDE.md exists: add a line `@AGENTS.md` so Claude Code reads the Sentinel workflow")

    if args.hook:
        print(f"pre-commit hook: {install_hook(project, scan)}")

    if not args.no_scan:
        print()
        res = subprocess.run([sys.executable, str(scan), "--path", str(project), "--fail-on", "none", "--max-print", "15"])
        if res.returncode not in (0, 1):
            print(f"(security scan exited {res.returncode})")
    print(f"\nDone: {project.name} is connected to Sentinel Skills.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
