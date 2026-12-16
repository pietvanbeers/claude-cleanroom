# Claude cleanroom: instructions

One shared `env/` folder, used by several projects, each isolated in its own
dev container. Reply in the user's language. Write files in English.

## Layout

| Path | Contents |
| --- | --- |
| `env/` | Variables and secrets. Off limits, see below. |
| `projects/<name>/` | One folder per project or change. |
| `scripts/` | Reusable Python scripts (config indexers, parsers, etc.). |
| `tools/` | Host-side tools (`new_project.py`, `translate.py`) and `.template/`. |

A project has `.devcontainer/` and `private/` (host only: source files, translate
table, reports with real values) and `work/` (all that the container sees).

## Rules for `env/`

- Do nothing in `env/`: do not read, search or list it.
- Exception: an explicit request for specific variables
  (e.g. "get env variable A, B and C"). Get only those.
- Never write, change, move or delete anything in `env/`.
- Never put values from `env/` in the chat, code, logs or other files.
  Scripts read them at run time.
- Leave `env/` out of broad searches (`grep -r`, `find`, `ls -R`).

## Projects

- New project: `python3 tools/new_project.py <name>`. The user runs this,
  because it asks which `env/` files the project may see.
- No loose project files in the root.
- On the host, do not open `projects/*/private/` unless the user asks.

## Dev containers

- Work on a project inside its own container.
- Install Python packages only there, listed in `work/requirements.txt`.
- Do not add mounts, sudo rights or firewall entries unless the user asks.
- The template is in `tools/.template/`.

## Scripts

- Reusable scripts live in `scripts/`. Containers mount it read-only, so a new
  script made inside a container goes to `output/` for the user to promote.
- Every script starts with an explanation of what it does and how.

```python
#!/usr/bin/env python3
"""
Name:    <file name>
Purpose: <what it does>
How:     <how it works, in a few steps>
Usage:   python3 scripts/<file name> <arguments>
Input:   <files, arguments, env variables (names only)>
Output:  <what it produces and where>
"""
```
