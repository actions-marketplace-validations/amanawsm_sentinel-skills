---
name: self-improve
description: >-
  Cross-agent memory of past mistakes. Use before any non-trivial task (read the
  top lessons), and right after fixing a bug, build error, failed command or a
  user correction ("no, do it like this", "why did you…", "remember…") to log the
  root cause and fix. Lessons are deduplicated, reinforced when they help again,
  and stale ones are archived, so every agent and model gets smarter over time.
---

# Continuous Self-Improvement

`$SKILLS` = the folder these skills are installed in. Lessons are stored outside it so
they survive reinstalls and are shared by every agent:

- **Global** (all projects, all agents): `~/.sentinel/lessons.md` (`$SENTINEL_HOME` to move it)
- **Project**: `<project>/.agent/lessons.md`

## 1. Before a task: read what you already learned

```bash
python3 $SKILLS/self-improve/scripts/log_lesson.py --list --top 20 --project .
python3 $SKILLS/self-improve/scripts/log_lesson.py --search gradle      # topic lookup
```

Apply the relevant lessons up front. If one prevents a mistake, reinforce it:

```bash
python3 $SKILLS/self-improve/scripts/log_lesson.py --touch "pdfbox JP2" --scope both --project .
```

## 2. After a fix or a correction: log it at once

```bash
python3 $SKILLS/self-improve/scripts/log_lesson.py --scope both --project . \
  --category "Android/R8" \
  --title "pdfbox-android missing JP2 classes in release" \
  --rule "Add -dontwarn com.gemalto.jp2.** to android/app/proguard-rules.pro when minifyEnabled is true."
```

- `--scope project` for repo-specific facts, `global` for tool/platform rules, `both` when unsure.
- A near-duplicate title or rule is not added twice: the existing lesson is reinforced
  (`seen N×`). Add `--replace` to update its rule with a better fix.

## 3. What makes a good lesson

- One or two sentences: **problem → root cause → verified fix**.
- Exact names: file, flag, command, version, error text.
- Never vague advice ("be careful with Gradle"). Never secrets, tokens or personal data.

## 4. Housekeeping (monthly, or when the list gets long)

```bash
python3 $SKILLS/self-improve/scripts/log_lesson.py --prune --max-age-days 180 --min-seen 2 --dry-run
python3 $SKILLS/self-improve/scripts/log_lesson.py --prune --max-age-days 180 --min-seen 2
```

Pruned lessons move to `lessons-archive.md` next to the store; nothing is deleted.
`--import FILE` merges another lessons file (see `references/example-lessons.md`).
