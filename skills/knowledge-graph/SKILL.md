---
name: knowledge-graph
description: >-
  Build and read a compact Project Knowledge Graph (.agent/KNOWLEDGE_GRAPH.md and
  .agent/knowledge-graph.json): every file's role, exported symbols with line numbers,
  imports and imported_by (blast radius). Use at the start of any task in a project,
  before editing a shared module, and after adding, moving or renaming files, so
  any model, including small or free ones, jumps straight to the right file and
  line instead of reading the repo file by file.
---

# Project Knowledge Graph

`$SKILLS` = the folder these skills are installed in (e.g. `~/.claude/skills`).

## 1. Read it first (one tool call)

Open `.agent/KNOWLEDGE_GRAPH.md`. It lists:

- **Most depended-on files**: the biggest blast radius in the project.
- Every file grouped by role (Screen, Component, Service, Database, Store, Library,
  Native, Module, Test, Config) with line count, `used by N`, and symbols as `name L42`.

Jump straight to `file` + line. Only search the repo if the symbol isn't listed.

## 2. Build or refresh it

```bash
python3 $SKILLS/knowledge-graph/scripts/build_kg.py .
```

Run it when the file is missing, after adding, moving or renaming files, or when a
listed line number turns out to be wrong. It takes about a second and needs no
dependencies.

| Language | Symbols | Import edges |
| :--- | :--- | :--- |
| TypeScript / JavaScript / Vue / Svelte | exports | ESM (multi-line), `export … from`, `require()`, `import()`, tsconfig `paths`, `@/` and `~/` |
| Python | top-level `def` / `class` | `import a.b`, `from .x import y`, `from pkg import module` |
| Java / Kotlin | classes, objects, functions | `import` by package + class |
| Go | funcs, types | packages inside the `go.mod` module |
| Rust | fn, struct, enum, trait, mod | `mod x;`, `use crate::…` |
| C#, PHP, Ruby, Swift | classes and methods | PHP `require`, Ruby `require_relative` |

## 3. Check blast radius before changing an API

Look up the file in `.agent/knowledge-graph.json` → `nodes["path"].imported_by`, or run:

```bash
python3 $SKILLS/security-guard/scripts/security_scan.py --path . --target src/lib/db.ts
```

Update or at least re-check every caller in that list after changing a signature,
return type or default.

## Notes

- `.agent/` is generated. Commit it if the team wants a shared map; otherwise add it to `.gitignore`.
- Files over 2 MB, `node_modules`, build output and virtualenvs are skipped.
