# Changelog

## 2.0.3 (2026-12-17)

### Added
- Demo GIF in the README (real pre-commit hook output) and a social preview image (`assets/social-preview.png`).

### Fixed
- `init_project.py --hook` could point the pre-commit hook at an outdated 1.x install, which fails on
  `--staged`/`--fail-on`. It now skips installs whose scanner version differs, warns, and uses the current copy.
- `security_scan.py --version` reported 2.0.0; it now matches the release, and `validate_skills.py` checks it.

## 2.0.2 (2026-12-17)

### Changed
- Shorter Action description (GitHub Marketplace allows at most 125 characters).

## 2.0.1 (2026-12-17)

### Changed
- The Action is listed as **Sentinel Skills Security Scan** (unique name for GitHub Marketplace).
- CI uses `github/codeql-action/upload-sarif@v4` (v3 is deprecated), `actions/checkout@v7` and `actions/setup-python@v7`.

## 2.0.0 (2026-12-17)

### Fixed
- **Skills worked only in Antigravity**: every SKILL.md hardcoded `~/.gemini/config/skills/...`.
  Skills now use `$SKILLS/...` and `init_project.py` writes the path where they are actually installed.
- **Reinstalling wiped your global lessons**: they lived inside the installed skill folder and
  `install.sh` deleted it. Lessons now live in `~/.sentinel/lessons.md`, shared by every agent;
  1.x lessons are migrated automatically.
- **Knowledge Graph found almost no edges**: multi-line imports, `require()`, `export … from`,
  Python, Java/Kotlin and Go imports were all missed. `build_kg.py --help` created a folder named `--help`.
- **Scanner false positives**: `model.eval()`, `yaml.load(..., Loader=SafeLoader)`, `regex.exec()`,
  `innerHTML = ''`, CSS classes like `sk-loading-…`, XML namespace URLs.
- **Scanner misses**: `sk-proj-` keys, unquoted secrets in `.env`/`.env.production`, `%`/`+`/`.format`
  SQL, `insertAdjacentHTML`, `exec(\`...${x}\`)`, files in `bin/`.
- `npm audit` timeouts crashed the scan; `pip list --outdated` reported the global environment,
  not the project; `--target ./src/x.ts` never matched.

### Added
- 80+ rules across 12 languages plus Dockerfile, Terraform and GitHub Actions; `RULES.md`.
- `--format sarif|json`, `--output`, `--fail-on`, `--staged`, `--changed`, file arguments,
  `--licenses` (copyleft/unknown licences), `--list-rules`, inline `sentinel-ignore` and `.sentinelignore`.
- Dependency audits via pip-audit, govulncheck, cargo-audit and composer; unpinned requirements check.
- GitHub Action (`uses: amakshofficial/sentinel-skills@v2`) and a pre-commit hook (`.pre-commit-hooks.yaml`).
- New skill: **test-runner** (detects 13 ecosystems, prints only what failed).
- `log_lesson.py`: fuzzy dedupe, `seen N×` reinforcement, `--list --top`, `--search`, `--touch`,
  `--prune` to an archive, `--import`.
- `install.sh`: `update`, `uninstall`, `status`, `list`, `--link`, per-project targets for Claude and Codex,
  Codex's current `~/.agents/skills` location.
- `init_project.py`: idempotent AGENTS.md section, `CLAUDE.md` import, `--hook` pre-commit install.
- 45 tests, CI on Python 3.10/3.12/3.13 (3.9 tested locally), `validate_skills.py`.

## 1.1.0
- Multi-language security scanner, Knowledge Graph, lessons, 8 skills.
