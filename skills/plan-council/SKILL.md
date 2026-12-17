---
name: plan-council
description: >-
  Stress-test a plan before writing code. Use before a new feature, a refactor
  touching several modules, a schema or API change, or whenever the user asks
  to "plan", "design" or "think through" something. Reviews the plan through
  three critic lenses (architecture and simplicity, edge cases and reliability,
  security and performance), in parallel subagents when the agent has them.
---

# Plan Council

## 1. Write the plan (4–6 bullets)

- Goal and the behaviour the user will see.
- Files and modules to create or change (take them from `.agent/KNOWLEDGE_GRAPH.md`),
  and the callers in their blast radius (`imported_by`).
- Data, schema or API changes, and how existing data migrates.
- How it will be tested.

Also read the top lessons (`self-improve`) so known traps shape the plan.

## 2. Run three critic lenses

Run them in parallel when subagents exist (Claude Code subagents, Antigravity
`invoke_subagent` with `Model: "flash"`, Codex/OpenCode sub-tasks); otherwise answer each
in turn. Each lens returns concrete risks, not general advice.

1. **Architect & simplicity**: Is there existing code to reuse? Is anything speculative
   or over-built? Is there a smaller change that solves the same problem?
2. **Edge cases & reliability**: Empty/null data, offline, slow network, cold start,
   permission denied, concurrent edits, partial failure, rollback.
3. **Security & performance**: New input boundaries, authz, secrets, injection, data
   exposure; N+1 queries, unbounded loops or payloads, main-thread work, memory.

## 3. Decide

- List each risk with its mitigation, folded back into the plan.
- Ask the user only about real trade-offs (cost, scope, UX); decide the rest yourself.
- After the work ships, log any surprise as a lesson with `self-improve`.
