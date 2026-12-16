#!/usr/bin/env python3
"""
Name:    save_history.py
Purpose: Keep every Claude Code chat in .claude-history/, so it can be searched.
How:     Claude Code runs this as a hook after each reply and when a session
         ends. It passes JSON on stdin with the path of the transcript (one JSON
         object per line). The transcript is copied to the history folder.
         One file per session, replaced on every run.
         Never fails the session: problems are reported on stderr, exit code 0.
Usage:   configured in .claude/settings.json, not run by hand.
         Search with: grep -ri "word" .claude-history/
Input:   hook JSON on stdin; CLAUDE_PROJECT_DIR.
Output:  .claude-history/YYYY-MM-DD_<session id>.jsonl, readable only by you.
         A transcript holds everything Claude read, including any secrets.
"""
import json
import os
import re
import sys
from pathlib import Path


def started(transcript: Path) -> str:
    """Date of the first record that has a timestamp."""
    with transcript.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            match = re.search(r'"timestamp":\s*"(\d{4}-\d{2}-\d{2})', line)
            if match:
                return match.group(1)
    return "undated"


def main() -> None:
    data = json.load(sys.stdin)
    transcript = Path(data["transcript_path"]).expanduser()
    session = re.sub(r"[^A-Za-z0-9-]", "", data["session_id"])
    history = Path(os.environ["CLAUDE_PROJECT_DIR"]) / ".claude-history"
    if history.is_symlink():
        raise OSError(".claude-history is a symlink")
    history.mkdir(mode=0o700, exist_ok=True)

    target = history / f"{started(transcript)}_{session}.jsonl"
    temporary = target.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        out.write(transcript.read_bytes())
    temporary.replace(target)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # a hook must never block the session
        print(f"save_history: {error}", file=sys.stderr)
