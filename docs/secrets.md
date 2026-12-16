# No secrets in git

**What:** keys, certificates, env files and passwords are stopped before they reach
GitHub.

**Where and how:**

| Layer | Where | When it acts |
| --- | --- | --- |
| Ignore list | `.gitignore` | `git add` skips the file |
| Commit hook | `.githooks/pre-commit` | refuses the commit |
| Push hook | `.githooks/pre-push` | refuses the push |
| GitHub Action | `.github/workflows/secrets.yml` | marks the push or pull request red |

The hooks and the action use `.githooks/check_secrets.py`. The action also runs
[gitleaks](https://github.com/gitleaks/gitleaks).

**Turn the hooks on** with `./setup.sh`, once per clone. Without that only
`.gitignore` protects you. New projects get the commit hook automatically.

## Session links and email addresses

`.githooks/check_public.py` refuses a Claude session link in a commit message or
pull request text, and a commit whose author or committer is not a noreply
address. The `commit-msg` and `pre-push` hooks stop it before it leaves your
machine. The `public-text` check blocks the merge, but by then the text is
already visible on GitHub. `.claude/settings.json` stops Claude from adding the
link.

## When it refuses something

- A real secret: take it out of the commit. If it was already pushed, replace the
  secret. Deleting the file doesn't remove it from history.
- A false alarm in a file: put `allow-secret` on that line. Gitleaks has its own
  marker, `gitleaks:allow`.

## Limits

- Only known patterns are caught, for example common Cisco, FortiGate and Junos
  lines and `password=` or `token:` with a value that contains a digit. Other
  plain secrets can get through.
- `git commit --no-verify` and `git push --no-verify` skip the hooks.
- The action runs after the push, so it detects and doesn't prevent. It doesn't
  block the merge button either.
- Projects made earlier have no commit hook or an older one. `doctor.py` tells you.
