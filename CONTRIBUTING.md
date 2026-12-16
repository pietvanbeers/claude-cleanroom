# How to contribute

Bug reports, ideas and pull requests are welcome. This repository is public, so
keep real hostnames, IP addresses, customer names and secrets out of everything
you write here.

## Set up

1. Fork the repository on GitHub.
2. Clone your fork and keep the folder name `claude-cleanroom`.
3. Run `./setup.sh`. It turns on the git hooks and the commit template.

## Make a change

1. Branch from `main`: `git switch -c feat/short-name`.
2. Keep the change to one subject. Update `docs/` and the README with it.
3. Scripts start with the header described in [CLAUDE.md](CLAUDE.md). Write files
   in English.
4. Run `python3 -m unittest discover -s tests`, and `bash tests/container.sh` when
   you change the container (needs Docker). Try it: `python3 tools/new_project.py
   test` creates a project in `projects/`, which stays out of git. Say in the pull
   request what you did not test.
5. Push the branch and open a pull request.

GitHub refuses other branch names. `main` is protected. Changes go through a pull request, and the `scan` and `test`
checks must pass before it can be merged.

Commit with your GitHub noreply address, and leave Claude session links out of
commits and pull requests. A check refuses both.

## Names and templates

Start the branch name and the commit message with the same type: `feat`, `fix`,
`docs`, `chore` or `refactor`.

```
feat: ask for internal subnets

A project for one site only needs that subnet.

Closes #12
```

| What | Template | How you get it |
| --- | --- | --- |
| Commit message | `.gitmessage` | run `git commit` without `-m` |
| Issue | `.github/ISSUE_TEMPLATE/` | GitHub, New issue: Bug or Feature |
| Pull request | `.github/pull_request_template.md` | filled in when you open one |

## Security problems

Don't open an issue for those. See [SECURITY.md](SECURITY.md).
