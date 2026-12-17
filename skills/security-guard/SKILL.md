---
name: security-guard
description: >-
  Security gate for code changes. Use before editing auth, payments, crypto,
  file, network or database code, before every commit or release, and when the
  user asks to "scan", "audit" or "check security". Runs a zero-dependency scanner
  for hardcoded secrets, injection, XSS, unsafe deserialization, TLS bypasses,
  weak crypto and Docker/Terraform/GitHub Actions misconfiguration across Python,
  JS/TS/React/Vue, Java/Kotlin/Android, C#, Go, Rust, PHP, Ruby and Swift, plus
  dependency audits, licence checks and Knowledge Graph blast radius.
---

# Security Guard (pre-change and pre-commit gate)

`$SKILLS` below means the folder these skills are installed in (for example
`~/.claude/skills`, `~/.gemini/config/skills`, `~/.agents/skills` or
`~/.config/opencode/skills`). This skill's script is
`$SKILLS/security-guard/scripts/security_scan.py`.

## 1. Scan before you edit

```bash
python3 $SKILLS/security-guard/scripts/security_scan.py --path . --target src/db/client.ts
```

- `--target` prints every file that imports the target (needs `.agent/knowledge-graph.json`
  from the `knowledge-graph` skill). Check those callers after changing its API.
- Read the findings for the files you are about to touch and fix them as part of the change.

## 2. Scan before you commit

```bash
python3 $SKILLS/security-guard/scripts/security_scan.py --path . --staged     # staged files only
python3 $SKILLS/security-guard/scripts/security_scan.py --path . --changed    # changed + untracked
python3 $SKILLS/security-guard/scripts/security_scan.py --path . --audit --licenses   # before a release
```

Exit code `1` means a finding at or above `--fail-on` (default `high`). **Do not commit**
until each one is fixed, or proven to be a safe test fixture and suppressed on that line
with a comment containing `sentinel-ignore: RULE-ID` plus a reason.

| Flag | Use |
| :--- | :--- |
| `--format sarif -o results.sarif` | GitHub code scanning (see the repo's `action.yml`) |
| `--format json` | Machine-readable output for other tools |
| `--fail-on critical\|high\|medium\|low\|none` | Choose the blocking threshold |
| `--audit` | `npm audit`, `pip-audit`, `govulncheck`, `cargo audit`, `dotnet list package --vulnerable`, `composer audit`, unpinned requirements |
| `--licenses` | Flags copyleft (GPL/AGPL/SSPL) and unlicensed production dependencies |
| `--list-rules` | Every rule with its severity and languages |

Skip generated or fixture paths with a `.sentinelignore` file (glob per line). Full rule
list: [RULES.md](RULES.md).

## 3. What the scanner can't see

The scanner matches lines; it does not follow data flow. After it passes, still check:

1. **Input validation** at every boundary (API payloads, file paths, URLs, uploads).
2. **Parameterized queries** and argument arrays, never string-built SQL or shell commands.
3. **AuthZ**: every new endpoint or screen checks who the user is *and* what they may do.
4. **Secrets** live in a keystore or the platform's secret manager (Keychain,
   `expo-secure-store`, AWS/GCP Secret Manager), never in `.env` files that are committed.
5. **Logs** never contain tokens, passwords or personal data.

## 4. Learn

If a finding was real, log the root cause with the `self-improve` skill so the same
mistake isn't written again.
