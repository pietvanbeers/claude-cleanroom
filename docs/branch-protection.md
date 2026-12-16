# Branch protection

**What:** GitHub itself refuses direct pushes to `main`. The local hooks can be
skipped, this can't.

**Where:** `.github/rulesets/`, two files: `protect-main.json` and
`branch-names.json`. GitHub doesn't read them on its own, you import each once.

**How:** on GitHub, open Settings, Rules, Rulesets, choose New ruleset, then
Import a ruleset. Pick a file, press Create, and repeat for the other one.

`branch-names` refuses to create a branch unless its name starts with `feat/`,
`fix/`, `docs/`, `chore/` or `refactor/`. The `pre-push` hook checks the same
list, so change both together.

| Rule | Effect on `main` |
| --- | --- |
| Pull request required | no direct pushes; open comments must be resolved |
| Status checks `scan`, `test` and `public-text` | secret scan, tests and public text check must pass |
| No force push | history can't be rewritten |
| No deletion | the branch can't be removed |

No approval is required, because you can't approve your own pull request. Working
with more people? Raise `required_approving_review_count` to 1.

Nobody can bypass the rules, the owner included. In an emergency, set the ruleset
to Disabled and turn it on again afterwards.

The checks are the jobs `scan` in `.github/workflows/secrets.yml` and `test` in
`.github/workflows/test.yml`, and `public-text` in `public-text.yml`. Rename one and you have to rename it in the ruleset
too, or merging stays blocked. After a change to a ruleset file, import it again.
