#!/usr/bin/env python3
"""
Name:    check_public.py
Purpose: Keep Claude session links and personal email addresses out of what
         GitHub shows: commit messages, commit authors and pull request texts.
How:     Looks for a session link or a Claude-Session line. For commits also
         requires a noreply address for author and committer.
Usage:   python3 .githooks/check_public.py --message <commit message file>
         python3 .githooks/check_public.py --commits <git rev-list arguments>
         python3 .githooks/check_public.py --env <variable names>
Input:   a message file, the git repository or environment variables.
Output:  findings on stderr without the values; exit code 1 when there is one.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

SESSION = re.compile(r"claude\.ai/code/session_|^\s*claude-session\s*:", re.IGNORECASE | re.MULTILINE)
NOREPLY = re.compile(r"@users\.noreply\.github\.com$|^noreply@(github|anthropic)\.com$", re.IGNORECASE)


def commits(arguments: list[str]):
    """Yields what is wrong with each commit."""
    log = subprocess.run(["git", "log", "-z", "--format=%h%x01%ae%x01%ce%x01%B", *arguments],
                         capture_output=True, check=True).stdout.decode("utf-8", "replace")
    for record in filter(None, log.split("\0")):
        commit, author, committer, message = record.split("\x01", 3)
        if SESSION.search(message):
            yield f"commit {commit}: Claude session link in the message"
        for role, address in (("author", author), ("committer", committer)):
            if not NOREPLY.search(address):
                yield f"commit {commit}: {role} email is not a noreply address"


def main() -> None:
    mode, arguments = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 2 else ("", [])
    if mode == "--commits":
        found = list(commits(arguments))
    elif mode == "--message":
        text = Path(arguments[0]).read_text(encoding="utf-8", errors="replace")
        found = ["commit message: Claude session link"] if SESSION.search(text) else []
    elif mode == "--env":
        found = [f"{name}: Claude session link" for name in arguments if SESSION.search(os.environ.get(name, ""))]
    else:
        sys.exit("Usage: check_public.py --message <file> | --commits <rev-list arguments> | --env <names>")
    if found:
        print("Refused: this would become public.", *found, sep="\n  ", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
