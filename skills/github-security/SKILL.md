---
name: github-security
description: >-
  Keep a GitHub repository and its CI safe. Use before making a repo public, before
  every push or release, when adding or editing GitHub Actions workflows, and when
  the user asks about secrets, tokens, .gitignore, signing or Dependabot. Covers
  secret scanning and pre-commit hooks, .gitignore hygiene, workflow hardening,
  least-privilege tokens and signed releases.
---

# GitHub Security & Release Hygiene

`$SKILLS` = the folder these skills are installed in.

## 1. Before every commit and push

1. **Install the hook once per repo**: `python3 <sentinel-skills>/scripts/init_project.py . --hook`
   (runs `security_scan.py --staged` and blocks CRITICAL/HIGH findings).
2. **Check `.gitignore`** covers `.env*` (except `.env.example`), `*.keystore`, `*.jks`, `*.p12`,
   `*.pem`, `*.key`, `keystore.properties`, `google-services.json` if it holds private
   keys, `build/`, `dist/` and local databases.
3. **Look at what is staged**: `git diff --cached`. No tokens, no private paths like
   `/Users/<name>/`, no personal emails. Commit with the GitHub no-reply address for public
   repos (`git config user.email <id>+<user>@users.noreply.github.com`).
4. **If a secret was ever committed**: revoke/rotate it first, then clean history
   (`git filter-repo`); deleting the line is not enough.

## 2. Workflows (`.github/workflows/*.yml`)

`security_scan.py` checks these automatically (`GHA-*` rules):

- Never put `${{ github.event.issue.title }}`, PR titles/bodies, commit messages or
  `github.head_ref` straight into `run:`; pass them through `env:` and quote them.
- `pull_request_target` must never check out or run the PR's code.
- Set `permissions:` to the least needed (`contents: read` by default), never `write-all`.
- Pin third-party actions to a release tag or commit SHA, not `@main`.
- Add code scanning with the Sentinel action (`uses: amakshofficial/sentinel-skills@v2`) and upload SARIF.

## 3. Repository settings

- Turn on **Secret scanning**, **Push protection**, **Dependabot alerts** and security
  updates (Settings → Code security).
- Protect `main`: require PR reviews and passing checks; block force pushes.
- Use fine-grained PATs scoped to one repo with an expiry; prefer `GITHUB_TOKEN` or OIDC in CI.

## 4. Releases

- Keep signing keys outside the repo (CI secrets or a keystore on the build machine).
- Publish binaries with `gh release create vX.Y.Z --notes-file CHANGELOG.md <files>`, not by
  committing `.apk`/`.aab`/`.ipa` files. Publish checksums (`shasum -a 256`) with them.
- Run `security_scan.py --audit --licenses` before tagging.
