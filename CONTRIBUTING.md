# Contributing to Sentinel Skills

Thanks for helping. New skills, scanner rules and language parsers all make every
agent that uses this repo a little safer and smarter.

## Setup

```bash
git clone https://github.com/amakshofficial/sentinel-skills.git
cd sentinel-skills
git config core.hooksPath .githooks     # secret + personal-data scan before each commit
./install.sh claude --link              # optional: test your changes live in an agent
```

Everything runs on the Python 3.9+ standard library. No `pip install` needed.

## Before you open a pull request

```bash
python3 -m unittest discover -s tests -t tests       # all tests
python3 scripts/validate_skills.py                   # frontmatter, skills.json, README
python3 skills/security-guard/scripts/security_scan.py --path .
```

## Add a scanner rule

1. Add an `R(...)` line to `RULES` in `skills/security-guard/scripts/security_scan.py`:
   unique ID (`LANG-WHAT`), severity, languages, regex, and a message that says **how to fix it**.
2. Add a test in `tests/test_security_scan.py` that the rule fires on bad code **and** stays
   quiet on the safe version. False positives cost trust; most rules need a negative test.
3. Regenerate the table in `skills/security-guard/RULES.md` (`--list-rules`).

Severity guide: `CRITICAL` = exploitable as written (leaked key, TLS off), `HIGH` = likely
injection/RCE/XSS, `MEDIUM` = risky pattern to review, `LOW` = hygiene.

## Add a skill

1. Create `skills/<skill-name>/SKILL.md` (lowercase, hyphenated) with frontmatter:
   ```markdown
   ---
   name: your-skill-name
   description: >-
     What it does in one or two sentences. Use when <the situations and phrases
     that should trigger it>.
   ---
   ```
   The description is how agents decide to load the skill: say **when** to use it.
2. Refer to scripts as `$SKILLS/<skill-name>/scripts/...` so it works in every agent.
3. Add it to `skills.json` and add a row to the README catalog (and bump the Skills badge).
4. Add tests for any script.

## Ideas

- Language parsers for `build_kg.py`: C/C++, Scala, Elixir, Dart imports.
- Rules: Kubernetes manifests, Helm, Ansible, Next.js/Express middleware, Django settings.
- Skills: `api-contract-tester`, `db-migration-guard`, `ui-accessibility`, `docker-hardening`.
