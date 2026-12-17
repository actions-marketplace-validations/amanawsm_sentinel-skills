#!/usr/bin/env python3
"""
Check that the repo is consistent: every skill has valid SKILL.md frontmatter,
skills.json lists exactly the skill folders, listed scripts exist, and the README
badge and catalog match. Run in CI and before a pull request.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def frontmatter(text: str) -> dict[str, str]:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    out, key = {}, None
    for line in m.group(1).splitlines():
        km = re.match(r"^([a-zA-Z_-]+):\s*(.*)$", line)
        if km:
            key = km.group(1)
            val = km.group(2).strip()
            out[key] = "" if val in {">-", ">", "|", "|-"} else val
        elif key and line.startswith((" ", "\t")):
            out[key] = (out[key] + " " + line.strip()).strip()
    return out


def main() -> int:
    errors: list[str] = []
    folders = sorted(p.name for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").exists())
    for name in folders:
        fm = frontmatter((ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))
        if not fm:
            errors.append(f"{name}: SKILL.md has no YAML frontmatter")
            continue
        if fm.get("name") != name:
            errors.append(f"{name}: frontmatter name '{fm.get('name')}' must match the folder name")
        if not NAME_RE.match(fm.get("name", "")) or len(fm.get("name", "")) > 64:
            errors.append(f"{name}: name must be lowercase-hyphenated, max 64 chars")
        desc = fm.get("description", "")
        if not (40 <= len(desc) <= 1024):
            errors.append(f"{name}: description must be 40-1024 chars (is {len(desc)})")
        if "use " not in desc.lower():
            errors.append(f"{name}: description should say when to use the skill ('Use when/before/after ...')")
        if "<" in desc or ">" in desc:
            errors.append(f"{name}: description must not contain angle brackets")

    data = json.loads((ROOT / "skills.json").read_text(encoding="utf-8"))
    listed = [s["name"] for s in data["skills"]]
    if sorted(listed) != folders:
        errors.append(f"skills.json lists {sorted(listed)} but skills/ has {folders}")
    for s in data["skills"]:
        if not (ROOT / s["path"]).exists():
            errors.append(f"skills.json: missing {s['path']}")
        for script in s.get("scripts", []):
            if not (ROOT / script).exists():
                errors.append(f"skills.json: {s['name']} script missing: {script}")
        if not s.get("description"):
            errors.append(f"skills.json: {s['name']} has no description")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    badge = re.search(r"badge/Skills-(\d+)", readme)
    if not badge or int(badge.group(1)) != len(folders):
        errors.append(f"README skills badge says {badge.group(1) if badge else 'nothing'}, repo has {len(folders)}")
    for name in folders:
        if f"skills/{name}/SKILL.md" not in readme:
            errors.append(f"README catalog has no row linking skills/{name}/SKILL.md")
    scan_src = (ROOT / "skills/security-guard/scripts/security_scan.py").read_text(encoding="utf-8")
    sv = re.search(r'^VERSION = "([^"]+)"', scan_src, re.M)
    if not sv or sv.group(1) != data["version"]:
        errors.append(f"security_scan.py VERSION {sv.group(1) if sv else 'missing'} != skills.json {data['version']}")
    ver = re.search(r"badge/version-([\d.]+)", readme)
    if ver and ver.group(1) != data["version"]:
        errors.append(f"README version badge {ver.group(1)} != skills.json {data['version']}")

    if errors:
        print("Validation failed:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"Validated {len(folders)} skills: frontmatter, skills.json and README are consistent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
