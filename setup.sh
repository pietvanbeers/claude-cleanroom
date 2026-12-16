#!/usr/bin/env bash
# Name:    setup.sh
# Purpose: Prepare a fresh clone: create env/ and set safe file permissions.
# How:     1. Creates env/ and copies env.example to env/example.env.example.
#          2. env/ and projects/*/private/: only you (folders 700, files 600).
#          3. Makes the scripts executable.
#          4. Cloned into a folder with another name (git clone <repo> <name>):
#             renames origin to "template", disables pushing to it
#             and creates and switches to a branch named after
#             the folder. In a folder named like the repository nothing changes.
#          5. Turns on .githooks/: no commit, merge or push to main, and no
#             secrets. Sets .gitmessage as the commit template.
#          6. Warns if Claude Code is not installed on this machine.
#          Never overwrites, reads or prints the contents of your env files.
#          Symlinks are not followed.
# Usage:   ./setup.sh     (on the host, safe to run again)
set -euo pipefail
cd "$(dirname "$0")"
umask 077

lock() {
  find "$1" -type d -exec chmod 700 {} +
  find "$1" -type f -exec chmod 600 {} +
}

[[ -L env ]] && { echo "env is a symlink, stopping." >&2; exit 1; }
mkdir -p env projects
[[ -e env/example.env.example ]] || cp env.example env/example.env.example
lock env
if [[ -d .claude-history && ! -L .claude-history ]]; then lock .claude-history; fi

for dir in projects/*/private; do
  if [[ -d $dir && ! -L $dir ]]; then lock "$dir"; fi
done

chmod 755 setup.sh
find tools scripts -type f \( -name '*.py' -o -name '*.sh' \) -exec chmod 755 {} +

# A clone under its own name must never push over the cleanroom
repo=claude-cleanroom
url=$(git remote get-url origin 2>/dev/null || true)
url=${url%/}
url=${url%.git}
if [[ -d .git && ${PWD##*/} != "$repo" && ${url##*[/:]} == "$repo" ]]; then
  git remote rename origin template
  git remote set-url --push template DISABLED
  echo "Pushing to the cleanroom is disabled. Updates: git pull template main"

  branch=${PWD##*/}
  if ! git check-ref-format "refs/heads/$branch"; then
    echo "WARNING: '$branch' is not a valid branch name, no branch created." >&2
  elif git show-ref --verify --quiet "refs/heads/$branch"; then
    echo "Branch $branch already exists, not switching."
  else
    git switch -q -c "$branch"
    echo "Created branch $branch."
  fi
fi

# Never to main: see .githooks/
if [[ -d .git ]]; then
  chmod 755 .githooks/*
  git config core.hooksPath .githooks
  git config commit.template .gitmessage
  # A fast-forward would skip the merge hook
  git config branch.main.mergeoptions --no-ff
fi

if ! command -v claude >/dev/null 2>&1 && [[ ! -x $HOME/.local/bin/claude ]]; then
  echo "WARNING: Claude Code is not installed on this machine." >&2
  echo "         Containers install their own. For the host, see https://code.claude.com/docs" >&2
fi

echo "Done. Put your variable files in env/."
