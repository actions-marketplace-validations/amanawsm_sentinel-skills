<div align="center">

<img src="assets/banner.svg" alt="Sentinel Skills: security-first, self-improving skills for AI coding agents" width="100%"/>

# 🛡️ Sentinel Skills

**Make any AI coding agent check security before it edits, know your codebase before it reads, run the tests before it says "done", and remember every mistake so it never makes it twice.**

[![CI](https://github.com/amakshofficial/sentinel-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/amakshofficial/sentinel-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Skills](https://img.shields.io/badge/Skills-9-2563EB.svg)](#-skill-catalog)
[![Security rules](https://img.shields.io/badge/Security%20rules-80%2B-DC2626.svg)](skills/security-guard/RULES.md)
[![Dependencies](https://img.shields.io/badge/Dependencies-0%20(Python%203.9%2B%20stdlib)-16A34A.svg)](#-quick-install)
[![SARIF](https://img.shields.io/badge/Output-SARIF%20%7C%20JSON-0EA5E9.svg)](#-ci-github-action-and-pre-commit)
[![Works with](https://img.shields.io/badge/Works%20with-Claude%20Code%20%7C%20Antigravity%20%7C%20Codex%20%7C%20OpenCode%20%7C%20Cursor-7C3AED.svg)](#-cross-agent-setup)
[![Version](https://img.shields.io/badge/version-2.0.3-64748B.svg)](CHANGELOG.md)

<img src="assets/demo.gif" alt="Demo: the pre-commit hook blocks a commit with a hardcoded OpenAI key and an f-string SQL query; the agent fixes both and the commit passes" width="760"/>

<sub>Real output from the pre-commit hook on a demo project: blocked, fixed, committed.</sub>

[Quick install](#-quick-install) · [Skill catalog](#-skill-catalog) · [Security scanner](#-the-security-scanner) · [How it works](#-how-it-works) · [CI](#-ci-github-action-and-pre-commit) · [Cross-agent setup](#-cross-agent-setup)

</div>

---

## Why?

AI coding agents are fast, but left alone they:

- 🔓 **ship insecure code**: hardcoded keys, string-built SQL, `innerHTML`, TLS checks turned off;
- 🐢 **waste tokens** reading the repo file by file to find one function;
- 🔁 **repeat yesterday's bug**, because nothing they learned survives the session;
- ✅ **say "done" without running the tests.**

**Sentinel Skills** fixes all four with nine plain-Markdown `SKILL.md` playbooks and four small Python scripts. They need **no dependencies** (standard library only) and work in **any agent** that can run a shell command.

| | Without | With Sentinel Skills |
| :--- | :--- | :--- |
| **Security** | Reviewed by eye, if at all | 80+ rules across 12 languages, Docker, Terraform and GitHub Actions run before edits and on every commit |
| **Finding code** | `ls`, `grep`, read 20 files | One read of `.agent/KNOWLEDGE_GRAPH.md` → exact file, symbol and line |
| **Changing a shared API** | Hope nothing else used it | `imported_by` lists every caller first |
| **Tests** | Thousands of log lines in context | `PASS`/`FAIL` + the failing lines; full log kept on disk |
| **Mistakes** | Forgotten next session | Logged once, deduplicated, shared by every agent |

---

## 📦 Quick install

```bash
git clone https://github.com/amakshofficial/sentinel-skills.git
cd sentinel-skills

./install.sh                 # every agent: Antigravity, Claude Code, Codex, OpenCode
./install.sh claude --link   # one agent; --link = symlinks, so `git pull` updates it

python3 scripts/init_project.py ~/code/my-app --hook   # connect a project
```

`init_project.py` builds the project's Knowledge Graph, creates `.agent/lessons.md`, adds a Sentinel section to `AGENTS.md` (plus a `CLAUDE.md` that imports it), installs a pre-commit security hook with `--hook`, and prints a first security report.

<details>
<summary><b>All installer commands</b></summary>

| Command | What it does |
| :--- | :--- |
| `./install.sh [all\|antigravity\|claude\|codex\|opencode]` | Install globally (default `all`) |
| `./install.sh claude-project [dir]` | Into `<dir>/.claude/skills` |
| `./install.sh codex-project [dir]` | Into `<dir>/.agents/skills` |
| `./install.sh project [dir]` | Into `<dir>/.agent/skills` (Antigravity workspace) |
| `./install.sh update` | `git pull`, then reinstall wherever it's installed |
| `./install.sh status` | Where it's installed, which version, how many lessons |
| `./install.sh uninstall [target]` | Remove the skills (your lessons stay) |
| `./install.sh list` | List the skills |

| Agent | Global folder |
| :--- | :--- |
| Claude Code | `~/.claude/skills` |
| Antigravity | `~/.gemini/config/skills` |
| Codex | `~/.agents/skills` |
| OpenCode | `~/.config/opencode/skills` |

</details>

---

## 🧰 Skill catalog

| Skill | What it does | Use it when |
| :--- | :--- | :--- |
| 🛡️ **[`security-guard`](skills/security-guard/SKILL.md)** | SAST + secret scan for 12 languages, Docker, Terraform and GitHub Actions; SARIF/JSON output, dependency audits, licence check, blast radius. | Before editing sensitive code, before every commit or release |
| 🧠 **[`knowledge-graph`](skills/knowledge-graph/SKILL.md)** | Builds `.agent/KNOWLEDGE_GRAPH.md`: file roles, symbols with line numbers, imports and `imported_by` for 10 languages. | Start of every task; before changing a shared module |
| 📈 **[`self-improve`](skills/self-improve/SKILL.md)** | One lesson store shared by every agent: log, dedupe, reinforce, search and prune root-cause fixes. | Before a task (read) and after every fix or correction (write) |
| 🧪 **[`test-runner`](skills/test-runner/SKILL.md)** | Detects and runs tests for 13 ecosystems; prints only the result and the failing lines. | After every change, before commit, during review |
| 🔍 **[`code-reviewer`](skills/code-reviewer/SKILL.md)** | Reviews a diff with the scan, blast radius, lessons and tests; can hand the checklist to a cheaper subagent. | "Review this", "is it ready to commit?" |
| 🏛️ **[`plan-council`](skills/plan-council/SKILL.md)** | Three critic lenses (architecture, edge cases, security/performance) review the plan before any code. | New features, refactors, schema or API changes |
| ⏱️ **[`quota-saver`](skills/quota-saver/SKILL.md)** | Routes simple jobs to cheaper models, slices reads, batches calls, compacts context. | Long threads, rate limits, cost |
| 🔐 **[`github-security`](skills/github-security/SKILL.md)** | Secret hygiene, pre-commit hooks, workflow hardening, repo settings and signed releases. | Before going public, pushing, releasing or editing CI |
| 🎨 **[`animated-web`](skills/animated-web/SKILL.md)** | 60fps, accessible, SEO-ready animated landing pages. | Landing pages, promo sites, scroll animations |

### Scripts

| Script | Job |
| :--- | :--- |
| [`security_scan.py`](skills/security-guard/scripts/security_scan.py) | The scanner: rules, audits, licences, SARIF/JSON, staged/changed modes |
| [`build_kg.py`](skills/knowledge-graph/scripts/build_kg.py) | Knowledge Graph builder |
| [`log_lesson.py`](skills/self-improve/scripts/log_lesson.py) | Lesson store: add, `--list --top`, `--search`, `--touch`, `--prune`, `--import` |
| [`run_tests.py`](skills/test-runner/scripts/run_tests.py) | Test detection and compact results |
| [`init_project.py`](scripts/init_project.py) | One-command project setup |

---

## 🔎 The security scanner

```bash
python3 skills/security-guard/scripts/security_scan.py --path ~/code/my-app --target src/lib/db.ts
```

```text
=== Sentinel security scan: my-app (5 files) ===
Findings: 5  (CRITICAL 1  HIGH 4)
  [CRITICAL] SEC-STRIPE-KEY .env.production:1 — Hardcoded Stripe live secret key
  [HIGH] SEC-ENV-SECRET .env.production:1 — Secret value in an env file; make sure this file is git-ignored
  [HIGH] PY-SHELL-TRUE api/jobs.py:5 — Command injection risk via subprocess(..., shell=True)
  [HIGH] JS-XSS src/users.ts:2 — Raw HTML injection (DOM XSS); sanitize (e.g. DOMPurify) or render text
  [HIGH] JS-SQL-TEMPLATE src/users.ts:3 — Possible SQL injection via template string; use parameters or a sql`` tag
Blast radius for src/lib/db.ts: imported by 2: src/orders.ts, src/users.ts
BLOCKED: 5 finding(s) at or above HIGH
```

Same project, same files: `model.eval()`, `yaml.safe_load()`, `regex.exec()`, `el.innerHTML = ''`, `.env.example` and `password = "changeme"` are **not** flagged. Every rule has a test for what it must catch and for what it must leave alone.

| Covers | Examples |
| :--- | :--- |
| **Secrets** (every file) | AWS, Google, GitHub, OpenAI/Anthropic `sk-…`, Stripe, Slack, private keys, DB URLs with passwords, `.env` values |
| **Python** | `eval`/`exec`, pickle, unsafe YAML, `shell=True`, SQL via f-string/`%`/`+`, `verify=False`, `torch.load` |
| **JS / TS / React / Vue / Node** | `dangerouslySetInnerHTML`, `innerHTML`, `v-html`, `eval`, shell and SQL template strings, TLS off, `postMessage('*')`, tokens in `localStorage` |
| **Java / Kotlin / Android** | SQL concat, trust-all TLS, `ObjectInputStream`, ECB ciphers, debuggable/cleartext manifests, WebView file access |
| **C# · Go · Rust · PHP · Ruby · Swift** | `BinaryFormatter`, `FromSqlRaw($"…")`, `InsecureSkipVerify`, `format!` SQL, `unserialize`, `$_GET` echo/include, Rails `where("#{}")`, ATS exceptions |
| **Docker · Terraform · GitHub Actions** | secrets in `ENV`, `curl \| sh`, root containers, public buckets, `0.0.0.0/0`, workflow script injection, `pull_request_target`, actions pinned to `@main` |
| **`--audit`** | `npm audit`, `pip-audit`, `govulncheck`, `cargo audit`, `dotnet list package --vulnerable`, `composer audit`, unpinned requirements |
| **`--licenses`** | GPL/AGPL/SSPL and unlicensed production dependencies (npm and Python) |

Useful flags: `--staged` / `--changed` (only what you're committing), `--format sarif|json`, `-o report.sarif`, `--fail-on critical|high|medium|low|none`, `--list-rules`. Silence a reviewed line with `# sentinel-ignore: RULE-ID reason`, or skip paths in `.sentinelignore`. Full list: **[RULES.md](skills/security-guard/RULES.md)**.

---

## 🔄 How it works

```mermaid
flowchart LR
    subgraph before ["1 · Before coding"]
        direction TB
        A(["🎯 New task"]) --> B["🧠 Read the map<br/>+ top lessons"]
        B --> C["🏛️ plan-council"]
        C --> D["🛡️ security-guard<br/>scan + blast radius"]
    end

    subgraph during ["2 · While coding"]
        direction TB
        E["✍️ Implement<br/>quota-saver routing"] --> F{"🧪 test-runner"}
        F -->|fail| E
        F -->|pass| P(["✔ green"])
    end

    subgraph after ["3 · Before commit"]
        direction TB
        G["🔍 code-reviewer"] --> H["📈 log_lesson.py<br/>(read by every agent next time)"]
        H --> I["🔁 build_kg.py"]
        I --> J(["✅ Commit<br/>hook scans staged files"])
    end

    before ==> during ==> after
```

Lessons live in `~/.sentinel/lessons.md` (global) and `<project>/.agent/lessons.md`, outside the installed skills, so reinstalls never wipe them and Claude Code, Codex, Antigravity and OpenCode all read the same memory. Example:

```text
$ log_lesson.py --list --top 3
[global] **[Android/R8] pdfbox-android missing JP2 classes in release** (added 2026-12-08 · seen 4× · last 2026-12-16): Add `-dontwarn com.gemalto.jp2.**` to proguard-rules.pro …
[project] **[DB] Safe schema evolution** (added 2026-12-08 · seen 3× · last 2026-12-15): Check `PRAGMA table_info(<table>)` before `ALTER TABLE ADD COLUMN` …
[global] **[React/Compiler] set-state-in-effect** (added 2026-12-08 · seen 2× · last 2026-12-12): Never call setState synchronously inside useEffect …
```

Near-duplicate lessons reinforce the existing one (`seen N×`) instead of piling up, and `--prune` archives lessons nobody has needed for months.

---

## 🤖 CI: GitHub Action and pre-commit

**GitHub Action** with code-scanning alerts:

```yaml
# .github/workflows/sentinel.yml
name: Sentinel
on: [push, pull_request]
permissions:
  contents: read
  security-events: write
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: amakshofficial/sentinel-skills@v2
        with:
          fail-on: high          # critical | high | medium | low | none
          audit: "false"         # dependency audits
      - uses: github/codeql-action/upload-sarif@v4
        if: always()
        with:
          sarif_file: sentinel.sarif
```

**[pre-commit](https://pre-commit.com)** framework:

```yaml
repos:
  - repo: https://github.com/amakshofficial/sentinel-skills
    rev: v2.0.3
    hooks:
      - id: sentinel-security-scan
```

Or without any framework: `python3 scripts/init_project.py . --hook`.

---

## 🌐 Cross-agent setup

| Agent | Setup |
| :--- | :--- |
| **Claude Code** | `./install.sh claude` (or `claude-project`). Skills load automatically; `init_project.py` adds a `CLAUDE.md` that imports `AGENTS.md`. |
| **Antigravity** | `./install.sh antigravity`. Skills load from `~/.gemini/config/skills`. |
| **Codex** | `./install.sh codex` (or `codex-project`) and `init_project.py` for `AGENTS.md`. |
| **OpenCode** | `./install.sh opencode`; it also reads `AGENTS.md`. |
| **Cursor, Windsurf, Aider, others** | Run `init_project.py`: the `AGENTS.md` section tells any agent which commands to run. |
| **ChatGPT / web chats** | Paste a `SKILL.md` and `.agent/KNOWLEDGE_GRAPH.md` into the project instructions. |

Inside a `SKILL.md`, `$SKILLS` means the folder the skills are installed in, so the same file works in every agent.

---

## 🤝 Contributing

New rules, language parsers and skills are welcome. See **[CONTRIBUTING.md](CONTRIBUTING.md)**: every scanner rule needs a test for what it catches **and** what it must not flag, and everything stays standard-library Python.

```bash
python3 -m unittest discover -s tests -t tests   # 45 tests
python3 scripts/validate_skills.py               # frontmatter, skills.json, README
```

What changed in 2.0: **[CHANGELOG.md](CHANGELOG.md)**.

## 📄 License

[MIT](LICENSE) © Aman Singh
