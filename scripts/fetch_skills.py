#!/usr/bin/env python3
"""
Name:    fetch_skills.py
Purpose: Make sure the skills every project needs are installed.
How:     1. For each skill, check whether SKILL.md exists in the Claude config.
         2. If it is missing, download it (skipped without a network).
         3. Install it only if the SHA-256 matches the pinned value.
Usage:   python3 scripts/fetch_skills.py   (run by the SessionStart hook)
Input:   env variable CLAUDE_CONFIG_DIR (default ~/.claude)
Output:  <config>/skills/<name>/SKILL.md; a message only when something happened
"""
import hashlib
import os
import urllib.request
from pathlib import Path

# name: (url, sha256). The URL names a commit. Update both after reviewing a new version.
SKILLS = {
    "human-writing": (
        "https://raw.githubusercontent.com/gscalzo/gscalzo.github.io/8199efa0f7e89e8b1106c089d3f7ee645549f03d/"
        ".codex/skills/human-writing/SKILL.md",
        "4665b527ba9eb3eaf0e11f3b4ffbb56cec50c1ff27160c73fac1e4bd3fbe451c",
    ),
}


def main():
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    for name, (url, sha256) in SKILLS.items():
        target = config / "skills" / name / "SKILL.md"
        if target.exists():
            continue
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != sha256:
                print(f"Skill {name} not installed: the file at the source has changed.")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            print(f"Skill {name} installed. Restart Claude if it is not listed.")
        except OSError as error:
            print(f"Skill {name} not installed: {error}")


if __name__ == "__main__":
    main()
