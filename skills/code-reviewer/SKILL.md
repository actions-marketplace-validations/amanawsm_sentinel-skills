---
name: code-reviewer
description: >-
  Review a diff or branch before commit or merge. Use when the user asks to
  "review", "check my changes" or "is this ready to commit", and after finishing
  a multi-file change. Combines the security scan, Knowledge Graph blast radius,
  past lessons and the project's tests into one verdict, and can hand the
  checklist to a cheaper subagent.
---

# Code Reviewer

`$SKILLS` = the folder these skills are installed in.

## 1. Collect the change and its impact

1. `git diff --stat` then `git diff` (or `git diff main...HEAD` for a branch).
2. Security: `python3 $SKILLS/security-guard/scripts/security_scan.py --path . --changed`
3. Blast radius: for every changed file with a changed signature, read `imported_by`
   in `.agent/knowledge-graph.json` (or `--target <file>` on the scan above) and check those callers.
4. Lessons: `python3 $SKILLS/self-improve/scripts/log_lesson.py --list --top 20 --project .`
   and make sure none of them is broken again.

## 2. Review checklist

Delegate this to a cheaper subagent when one is available (Claude Code subagent with
`model: haiku`, Antigravity `invoke_subagent` with `Model: "flash"`, Codex `gpt-*-mini`),
giving it the diff and the lists from step 1. Otherwise go through it yourself.

- **Correctness**: null/empty input, off-by-one, error paths, async errors awaited,
  resources closed, cleanup on unmount/delete.
- **Contracts**: every caller in the blast radius still matches the new signature and return type.
- **Security & privacy**: no secrets, no string-built SQL/shell/HTML, authz on new endpoints,
  tokens in a secure store, no personal data in logs.
- **Tests**: new behaviour has a test; changed behaviour updates its test.
- **Simplicity**: no copy-pasted blocks, dead code or speculative options.
- **Framework rules** that apply to this stack (e.g. React: no synchronous `setState` in
  `useEffect`; Android: scoped storage for media writes).

Report findings as `file:line: problem → fix`, most severe first.

## 3. Verify and learn

1. Run the tests: `python3 $SKILLS/test-runner/scripts/run_tests.py .` (plus lint/typecheck if the project has them).
2. Log any new recurring mistake with `self-improve` (`--scope both`).
3. If files were added, moved or renamed, refresh the map:
   `python3 $SKILLS/knowledge-graph/scripts/build_kg.py .`
