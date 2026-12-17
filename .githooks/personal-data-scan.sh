#!/bin/bash
# Blocks staged files that contain personal emails, home-folder paths or bearer tokens.
cd "$(git rev-parse --show-toplevel)"
files=$(git diff --cached --name-only --diff-filter=ACMR | grep -v '^\.githooks/' || true)
[ -z "$files" ] && exit 0
pat='(Bearer [A-Za-z0-9._-]{20,}|[A-Za-z0-9._%+-]+@(gmail|yahoo|outlook|hotmail|icloud|proton)\.(com|me)|/Users/[a-z][a-z0-9_-]+/|/home/[a-z][a-z0-9_-]+/)'
hits=$(echo "$files" | tr '\n' '\0' | xargs -0 grep -nIE "$pat" 2>/dev/null || true)
if [ -n "$hits" ]; then
  echo "BLOCKED: possible personal data or token:"; echo "$hits" | cut -c1-160; exit 1
fi
echo "personal-data scan: clean"
