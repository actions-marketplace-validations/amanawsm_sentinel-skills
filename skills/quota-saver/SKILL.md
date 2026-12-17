---
name: quota-saver
description: >-
  Spend fewer tokens and less quota on long or repetitive work. Use when the user
  mentions rate limits, quota, cost or slowness, in very long threads, and for
  bulk mechanical work (searching, summarizing logs, small edits). Routes simple
  jobs to cheaper models, reads code in small slices, batches tool calls and
  compacts context. Works in Claude Code, Antigravity, Codex and OpenCode.
---

# Quota Saver

## 1. Send simple work to a cheaper model

| Work | Where |
| :--- | :--- |
| Search files, list symbols, summarize a long log or diff | Cheapest model / subagent |
| Small single-file edit, docs, formatting, running checks and reporting only failures | Light model / subagent |
| Architecture, multi-file refactors, security decisions, final review | Main model |

How, per agent:

- **Claude Code**: a subagent with `model: haiku` (or `sonnet`) for the cheap rows.
- **Antigravity**: `invoke_subagent` with `Model: "flash_lite"` or `"flash"`.
- **Codex / OpenCode**: a sub-task or second session on a `mini` / small model.
- **No subagents**: do the cheap rows yourself but keep their output short (step 2).

Give the subagent the exact files and the answer format you want back, so its reply is short.

## 2. Keep context small

1. **Map before reading**: `.agent/KNOWLEDGE_GRAPH.md` (from `knowledge-graph`) gives file + line.
2. **Search, then slice**: `grep -n` / `rg -n` first; read 50–150 lines around the hit, never whole large files, never the same lines twice.
3. **Short command output**: pipe through `tail`, `head` or `grep`; use
   `test-runner` (it prints only failures and keeps the full log on disk).
4. **Batch**: send independent reads and searches in one turn.
5. **Compact**: in long threads, suggest `/compact` (Claude Code, Antigravity) or a fresh
   session with a short hand-over note.

## 3. Don't pay twice for the same lesson

Read `self-improve` lessons before starting; a known fix costs zero tokens to rediscover.
