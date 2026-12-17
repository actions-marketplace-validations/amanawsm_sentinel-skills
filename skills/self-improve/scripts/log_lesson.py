#!/usr/bin/env python3
"""
Self-improve lesson store: add, dedupe, reinforce, search and prune lessons.

Global lessons (shared by every agent and project):
    $SENTINEL_HOME/lessons.md   (default ~/.sentinel/lessons.md)
Project lessons:
    <project>/.agent/lessons.md

Each lesson is one Markdown line:
    - **[Category] Title** (added 2026-12-08 · seen 3× · last 2026-12-17): Root cause and fix.
Older lines without the "seen/last" part are read fine and upgraded on write.

Examples:
    log_lesson.py --scope both --project . --category Build --title "..." --rule "..."
    log_lesson.py --list --top 15              # most-reinforced lessons first
    log_lesson.py --search gradle
    log_lesson.py --touch "R8 missing JP2"     # a lesson helped again: bump seen
    log_lesson.py --prune --max-age-days 180   # archive stale, rarely-used lessons
    log_lesson.py --import old-lessons.md      # merge another lessons file
"""
from __future__ import annotations

import argparse
import difflib
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
LESSON_RE = re.compile(r"^- \*\*\[(?P<cat>[^\]]+)\] (?P<title>.+?)\*\* \((?P<meta>[^)]*)\): (?P<rule>.*)$")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
SIMILAR_TITLE = 0.86
SIMILAR_RULE = 0.92


def sentinel_home() -> Path:
    return Path(os.environ.get("SENTINEL_HOME") or Path.home() / ".sentinel").expanduser()


def global_lessons_path() -> Path:
    return sentinel_home() / "lessons.md"


def legacy_global_files() -> list[Path]:
    """Lesson files written by sentinel-skills 1.x (inside each installed skill folder)."""
    home = Path.home()
    dirs = [home / ".gemini/config/skills", home / ".claude/skills", home / ".codex/skills",
            home / ".agents/skills", home / ".config/opencode/skills"]
    return [d / "self-improve/references/lessons.md" for d in dirs if (d / "self-improve/references/lessons.md").is_file()]


class Lesson:
    __slots__ = ("category", "title", "rule", "added", "seen", "last")

    def __init__(self, category, title, rule, added=None, seen=1, last=None):
        self.category = category.strip()
        self.title = title.strip()
        self.rule = rule.strip()
        self.added = added or date.today().isoformat()
        self.seen = max(1, int(seen))
        self.last = last or self.added

    @classmethod
    def parse(cls, line: str) -> "Lesson | None":
        m = LESSON_RE.match(line.strip())
        if not m:
            return None
        meta = m.group("meta")
        dates = DATE_RE.findall(meta)
        seen = re.search(r"seen\s+(\d+)", meta)
        last = re.search(r"last\s+(\d{4}-\d{2}-\d{2})", meta)
        added = dates[0] if dates else None
        return cls(m.group("cat"), m.group("title"), m.group("rule"), added,
                   int(seen.group(1)) if seen else 1, last.group(1) if last else added)

    def render(self) -> str:
        meta = f"added {self.added}"
        if self.seen > 1 or self.last != self.added:
            meta += f" · seen {self.seen}× · last {self.last}"
        return f"- **[{self.category}] {self.title}** ({meta}): {self.rule}"

    def key(self) -> str:
        return norm(self.title)


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


class LessonFile:
    """Keeps non-lesson lines (headings, notes) in place and rewrites lesson lines."""

    def __init__(self, path: Path, header: str):
        self.path = path
        self.header = header
        self.lines: list = []  # str or Lesson
        if path.exists():
            for raw in path.read_text(encoding="utf-8").splitlines():
                self.lines.append(Lesson.parse(raw) or raw)
        else:
            self.lines = [header, ""]

    @property
    def lessons(self) -> list[Lesson]:
        return [l for l in self.lines if isinstance(l, Lesson)]

    def find_similar(self, title: str, rule: str) -> Lesson | None:
        nt, nr = norm(title), norm(rule)
        best, best_score = None, 0.0
        for les in self.lessons:
            if les.key() == nt:
                return les
            t = difflib.SequenceMatcher(None, les.key(), nt).ratio()
            r = difflib.SequenceMatcher(None, norm(les.rule), nr).ratio() if nr else 0
            # same title, or the same fix under a related title
            score = max(t if t >= SIMILAR_TITLE else 0, r if (r >= SIMILAR_RULE and t >= 0.5) else 0)
            if score > best_score:
                best, best_score = les, score
        return best

    def find_query(self, query: str) -> Lesson | None:
        """Exact/similar title first, then a lesson containing every word of the query."""
        hit = self.find_similar(query, "")
        if hit:
            return hit
        words = norm(query).split()
        for les in self.lessons:
            hay = norm(f"{les.category} {les.title} {les.rule}")
            if words and all(w in hay for w in words):
                return les
        return None

    def add(self, lesson: Lesson, replace: bool = False, merge: bool = False) -> str:
        """Add a lesson, or reinforce a similar one. merge=True (imports) keeps the higher count instead of summing."""
        dup = self.find_similar(lesson.title, lesson.rule)
        if dup:
            dup.seen = max(dup.seen, lesson.seen) if merge else dup.seen + lesson.seen
            dup.last = max(dup.last, lesson.last)
            dup.added = min(dup.added, lesson.added)
            if replace:
                dup.rule, dup.category = lesson.rule, lesson.category
                return f"updated: {dup.title} (seen {dup.seen}×)"
            return f"already known, reinforced: {dup.title} (seen {dup.seen}×)"
        while self.lines and self.lines[-1] == "":
            self.lines.pop()
        if not self.lines:
            self.lines = [self.header, ""]
        elif not isinstance(self.lines[-1], Lesson):
            self.lines.append("")
        self.lines.append(lesson)
        return f"logged: {lesson.title}"

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        out = [l.render() if isinstance(l, Lesson) else l for l in self.lines]
        self.path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")


def open_global() -> LessonFile:
    path = global_lessons_path()
    lf = LessonFile(path, "# Global Learned Engineering Lessons")
    if not path.exists():
        migrated = 0
        for legacy in legacy_global_files():
            for les in LessonFile(legacy, "").lessons:
                lf.add(les, merge=True)
                migrated += 1
        if migrated:
            lf.save()
            print(f"Migrated {migrated} lessons from sentinel-skills 1.x into {path}", file=sys.stderr)
    return lf


def open_project(project: str) -> LessonFile:
    root = Path(project).expanduser().resolve()
    return LessonFile(root / ".agent" / "lessons.md", f"# {root.name} Learned Lessons")


def targets(args) -> list[LessonFile]:
    out = []
    if args.scope in ("global", "both"):
        out.append(open_global())
    if args.scope in ("project", "both"):
        out.append(open_project(args.project))
    return out


def age_days(d: str) -> int:
    try:
        return (date.today() - datetime.strptime(d, "%Y-%m-%d").date()).days
    except ValueError:
        return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Add, dedupe, search and prune engineering lessons.")
    ap.add_argument("--scope", choices=["global", "project", "both"], default=None,
                    help="Which store (default: project when adding, both when reading)")
    ap.add_argument("--project", default=".", help="Project root for project lessons (default: .)")
    ap.add_argument("--category", help="e.g. Build, React, DB, Android/Gradle")
    ap.add_argument("--title", help="Short unique title")
    ap.add_argument("--rule", help="Root cause and verified fix, 1-2 sentences")
    ap.add_argument("--replace", action="store_true", help="With --title: overwrite the rule of a matching lesson")
    ap.add_argument("--list", action="store_true", help="Print lessons (most reinforced first)")
    ap.add_argument("--top", type=int, default=0, help="With --list: only the N most useful")
    ap.add_argument("--search", metavar="TEXT", help="Print lessons matching TEXT")
    ap.add_argument("--filter-category", metavar="CAT", help="With --list/--search: only this category prefix")
    ap.add_argument("--touch", metavar="TITLE", help="Mark a lesson as useful again (bumps seen/last)")
    ap.add_argument("--prune", action="store_true", help="Archive lessons not seen for --max-age-days and seen fewer than --min-seen times")
    ap.add_argument("--max-age-days", type=int, default=180)
    ap.add_argument("--min-seen", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--import", dest="import_file", metavar="FILE", help="Merge lessons from another lessons.md")
    ap.add_argument("--where", action="store_true", help="Print the lesson file paths and exit")
    args = ap.parse_args(argv)

    adding = bool(args.title or args.rule or args.category)
    if args.scope is None:
        args.scope = "global" if args.import_file else ("project" if adding else "both")

    if args.where:
        print(f"global:  {global_lessons_path()}")
        print(f"project: {Path(args.project).resolve() / '.agent' / 'lessons.md'}")
        return 0

    if adding:
        if not (args.title and args.rule and args.category):
            ap.error("adding a lesson needs --category, --title and --rule")
        for lf in targets(args):
            msg = lf.add(Lesson(args.category, args.title, args.rule), replace=args.replace)
            lf.save()
            print(f"{lf.path}: {msg}")
        return 0

    if args.import_file:
        src = LessonFile(Path(args.import_file).expanduser(), "")
        for lf in targets(args):
            results = [lf.add(les, merge=True) for les in src.lessons]
            lf.save()
            new = sum(r.startswith("logged") for r in results)
            print(f"{lf.path}: imported {new} new, reinforced {len(results) - new}")
        return 0

    if args.touch:
        hit = False
        for lf in targets(args):
            les = lf.find_query(args.touch)
            if les:
                les.seen += 1
                les.last = date.today().isoformat()
                lf.save()
                hit = True
                print(f"{lf.path}: reinforced {les.title} (seen {les.seen}×)")
        if not hit:
            print(f"No lesson matching '{args.touch}'", file=sys.stderr)
            return 1
        return 0

    if args.prune:
        for lf in targets(args):
            stale = [l for l in lf.lessons if age_days(l.last) > args.max_age_days and l.seen < args.min_seen]
            if not stale:
                print(f"{lf.path}: nothing to prune")
                continue
            for l in stale:
                print(f"{'would archive' if args.dry_run else 'archived'}: {l.title} (last {l.last}, seen {l.seen}×)")
            if args.dry_run:
                continue
            archive = LessonFile(lf.path.with_name("lessons-archive.md"), "# Archived Lessons")
            for l in stale:
                archive.add(l, merge=True)
            archive.save()
            lf.lines = [l for l in lf.lines if l not in stale]
            lf.save()
        return 0

    # --list / --search (default: list)
    rows = []
    for lf in targets(args):
        scope = "global" if lf.path == global_lessons_path() else "project"
        for les in lf.lessons:
            rows.append((scope, les))
    if args.filter_category:
        rows = [r for r in rows if r[1].category.lower().startswith(args.filter_category.lower())]
    if args.search:
        q = args.search.lower()
        rows = [r for r in rows if q in f"{r[1].category} {r[1].title} {r[1].rule}".lower()]
    rows.sort(key=lambda r: (r[1].seen, r[1].last), reverse=True)
    if args.top:
        rows = rows[: args.top]
    if not rows:
        print("No lessons found." + ("" if args.search else " Log one with --category --title --rule."))
        return 0
    for scope, les in rows:
        print(f"[{scope}] {les.render()[2:]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
