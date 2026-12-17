from __future__ import annotations

import io
import os
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

from helpers import TempProject, load

ll = load("skills/self-improve/scripts/log_lesson.py", "log_lesson")


class LessonTests(TempProject):
    def run_main(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(io.StringIO()):
            code = ll.main(["--project", str(self.root), *args])
        return code, buf.getvalue()

    def add(self, title, rule="Root cause and fix.", scope="both", cat="Build"):
        return self.run_main("--scope", scope, "--category", cat, "--title", title, "--rule", rule)

    @property
    def global_file(self) -> Path:
        return Path(os.environ["SENTINEL_HOME"]) / "lessons.md"

    def test_add_to_both_stores(self):
        self.add("Gradle cache breaks after JDK switch")
        self.assertIn("Gradle cache breaks", self.global_file.read_text())
        self.assertIn("Gradle cache breaks", (self.root / ".agent/lessons.md").read_text())

    def test_near_duplicate_reinforces(self):
        self.add("Gradle cache breaks after JDK switch")
        _, out = self.add("Gradle cache broke after JDK switch")
        self.assertIn("reinforced", out)
        text = self.global_file.read_text()
        self.assertEqual(text.count("- **["), 1)
        self.assertIn("seen 2×", text)

    def test_same_fix_under_unrelated_title_is_kept(self):
        self.add("Expo build fails on CI", "Clear the cache and rebuild.")
        _, out = self.add("Gradle daemon hangs", "Clear the cache and rebuild.")
        self.assertIn("logged", out)

    def test_short_title_is_not_a_false_duplicate(self):
        self.add("DB", "Use WAL mode for SQLite on Android.")
        _, out = self.add("DB migrations need PRAGMA table_info check", "Check columns before ALTER TABLE.")
        self.assertIn("logged", out)

    def test_old_format_is_read_and_upgraded(self):
        self.global_file.parent.mkdir(parents=True)
        self.global_file.write_text("# Notes\n\nKeep this line.\n- **[React] Old lesson** (2026-01-01): Some rule.\n")
        self.run_main("--scope", "global", "--touch", "old lesson")
        text = self.global_file.read_text()
        self.assertIn("Keep this line.", text)
        self.assertIn("added 2026-01-01 · seen 2×", text)

    def test_list_search_and_top(self):
        self.add("Alpha lesson about gradle", "Clear the gradle cache.", scope="global")
        self.add("Beta lesson about react", "Never setState in an effect.", scope="global")
        self.run_main("--scope", "global", "--touch", "Beta lesson")
        _, out = self.run_main("--list", "--top", "1", "--scope", "global")
        self.assertIn("Beta", out)
        self.assertNotIn("Alpha", out)
        _, out = self.run_main("--search", "gradle")
        self.assertIn("Alpha", out)
        self.assertNotIn("Beta", out)

    def test_prune_archives_stale(self):
        self.global_file.parent.mkdir(parents=True)
        self.global_file.write_text("# G\n\n- **[A] Stale one** (added 2020-01-01): x\n- **[A] Fresh one** (added 2020-01-01 · seen 5× · last 2020-01-02): y\n")
        _, out = self.run_main("--scope", "global", "--prune", "--max-age-days", "30")
        self.assertIn("archived: Stale one", out)
        text = self.global_file.read_text()
        self.assertNotIn("Stale one", text)
        self.assertIn("Fresh one", text)  # seen often enough to keep
        self.assertIn("Stale one", (self.global_file.parent / "lessons-archive.md").read_text())

    def test_import_and_legacy_migration_do_not_inflate_counts(self):
        legacy = Path(os.environ["HOME"]) / ".gemini/config/skills/self-improve/references/lessons.md"
        legacy.parent.mkdir(parents=True)
        legacy.write_text("# Old\n\n- **[Android] Legacy lesson** (2026-12-08): Fix it.\n")
        self.add("Something new", scope="global")  # triggers migration
        self.run_main("--scope", "global", "--import", str(legacy))
        text = self.global_file.read_text()
        self.assertEqual(text.count("Legacy lesson"), 1)
        self.assertNotIn("seen 2×", text)

    def test_adding_requires_all_fields(self):
        with self.assertRaises(SystemExit):
            with redirect_stderr(io.StringIO()):
                ll.main(["--title", "only a title"])


if __name__ == "__main__":
    unittest.main()
