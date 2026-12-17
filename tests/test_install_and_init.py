from __future__ import annotations

import io
import os
import shutil
import subprocess
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from helpers import ROOT, TempProject, load

init = load("scripts/init_project.py", "init_project")
validate = load("scripts/validate_skills.py", "validate_skills")


def bash():
    return shutil.which("bash")


class InstallTests(TempProject):
    def sh(self, *args):
        env = {**os.environ}
        return subprocess.run([bash(), str(ROOT / "install.sh"), *args], capture_output=True, text=True, env=env, cwd=self.root)

    def test_install_status_uninstall(self):
        if not bash():
            self.skipTest("bash not available")
        home = Path(os.environ["HOME"])
        legacy = home / ".claude/skills/self-improve/references/lessons.md"
        legacy.parent.mkdir(parents=True)
        legacy.write_text("- **[X] Legacy kept** (2026-01-01): rule\n")
        r = self.sh("claude", "codex", "--link")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((home / ".claude/skills/security-guard").is_symlink())
        self.assertTrue((home / ".agents/skills/test-runner/SKILL.md").exists())
        self.assertIn("Legacy kept", (Path(os.environ["SENTINEL_HOME"]) / "lessons.md").read_text())
        r = self.sh("claude-project", str(self.root))
        self.assertTrue((self.root / ".claude/skills/knowledge-graph/.sentinel-skills").exists())
        r = self.sh("status")
        self.assertIn("claude", r.stdout)
        r = self.sh("uninstall", "claude")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((home / ".claude/skills/security-guard").exists())
        self.assertTrue((ROOT / "skills/security-guard/SKILL.md").exists(), "uninstall must never touch the repo")
        self.assertNotEqual(self.sh("nonsense").returncode, 0)


class InitProjectTests(TempProject):
    def test_init_creates_and_refreshes(self):
        self.write("src/a.ts", "export const a = 1\n")
        (self.root / "AGENTS.md").write_text("# Mine\n\nKeep me.\n")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=False)
        args = [str(self.root), "--skills-dir", str(ROOT / "skills"), "--no-scan", "--hook"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(init.main(args), 0)
            self.assertEqual(init.main(args), 0)  # idempotent
        agents = (self.root / "AGENTS.md").read_text()
        self.assertIn("Keep me.", agents)
        self.assertEqual(agents.count(init.BEGIN), 1)
        self.assertIn("security_scan.py --path . --changed", agents)
        self.assertEqual((self.root / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertTrue((self.root / ".agent/KNOWLEDGE_GRAPH.md").exists())
        self.assertTrue((self.root / ".agent/lessons.md").exists())
        hook = self.root / ".git/hooks/pre-commit"
        if hook.exists():
            self.assertIn("--staged", hook.read_text())
            self.assertTrue(os.access(hook, os.X_OK))

    def test_outdated_install_is_skipped(self):
        home = Path(os.environ["HOME"])
        old = home / ".claude/skills/security-guard/scripts/security_scan.py"
        old.parent.mkdir(parents=True)
        old.write_text("# sentinel 1.x scanner without a VERSION\n")
        err = io.StringIO()
        from contextlib import redirect_stderr
        with redirect_stderr(err):
            found = init.find_skills_dir(None)
        self.assertEqual(found, ROOT / "skills")
        self.assertIn("outdated", err.getvalue())
        current = (ROOT / "skills/security-guard/scripts/security_scan.py").read_text()
        old.write_text(current)
        self.assertEqual(init.find_skills_dir(None), home / ".claude/skills")

    def test_paths_are_written_with_tilde(self):
        home = Path(os.environ["HOME"])
        self.assertEqual(init.tilde(home / ".claude" / "skills"), "~/.claude/skills")


class RepoTests(unittest.TestCase):
    def test_repo_is_consistent(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(validate.main(), 0)


if __name__ == "__main__":
    unittest.main()
