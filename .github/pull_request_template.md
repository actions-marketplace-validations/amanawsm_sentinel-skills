## Summary
- What skill, rule or improvement does this add, and why?

## Checklist
- [ ] `python3 -m unittest discover -s tests -t tests` passes (new rules have a positive **and** a negative test)
- [ ] `python3 scripts/validate_skills.py` passes (frontmatter, `skills.json`, README catalog)
- [ ] `python3 skills/security-guard/scripts/security_scan.py --path .` has no CRITICAL/HIGH findings
- [ ] Scripts use only the Python 3.9+ standard library (or the dependency is documented)
- [ ] No secrets, tokens, personal emails or `/Users/<name>/` paths
