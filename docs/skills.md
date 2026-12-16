# External skills

**What:** when Claude starts in a container, it downloads skills the project is
missing. Right now that is one: `human-writing`, for text that doesn't read like
a machine wrote it.

**Where:**

| Part | Place |
| --- | --- |
| Skill list and checksums | `scripts/fetch_skills.py` |
| Startup hook | `work/.claude/settings.json` (`SessionStart`) |
| Installed skill, in the container | `/home/vscode/.claude/skills/<name>/SKILL.md` |

**How:** answer `y` to "Allow external skills" in `new_project.py`. That opens
`raw.githubusercontent.com` and keeps the hook. With `n`, the default, you get
neither.

Opening that host lets the container fetch any public file from GitHub, not just
this skill. And if you allowed all public internet, GitHub is reachable whatever
you answer here.

## Add or update a skill

Add a line to `SKILLS` in `fetch_skills.py`: name, URL and SHA-256.

```bash
curl -fsSL <url> | shasum -a 256
```

Read the file before you pin it. Claude follows what a skill says.

The URL points at a commit, so a change at the source has no effect until you
update the URL and the checksum. An installed skill is never
downloaded again, so delete its folder to get a new version.

The script fetches a single `SKILL.md`. Skills with extra files need more work.

## Existing projects

1. Add the `SessionStart` block from `tools/.template/work/.claude/settings.json`.
2. Add `raw.githubusercontent.com` to `.devcontainer/allowed-domains.txt`.
3. Rebuild the container.
