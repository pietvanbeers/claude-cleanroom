#!/usr/bin/env python3
"""
Name:    new_project.py
Purpose: Create a new project (e.g. per change) with the standard layout and
         its own isolated dev container for Claude Code.
How:     1. Asks for the project name (or takes it from the argument).
         2. Lists the FILE NAMES in env/ and asks which ones the container may
            see. Files are never opened or copied.
         3. Asks about network access: all of the public internet (yes/no) and
            which internal subnets (none by default). Without either, only the
            hosts in allowed-domains.txt are reachable.
         Asks whether external skills are allowed (no by default). Yes opens
            raw.githubusercontent.com; no removes the SessionStart hook that
            downloads them.
         Then it copies tools/.template/ to projects/<name>/ and writes the
            network choice to .devcontainer/allowed-domains.txt.
         4. Adds a read-only mount per chosen file to devcontainer.json (a
            reference) and fills in work/CLAUDE.md. If claude.env is chosen,
            Docker also loads it as environment variables (KEY=value lines),
            instead of taking the token from the host.
         5. Gives the project its own git repository without a remote, which
            ignores private/ and chat history. A pre-push hook refuses to push
            to the cleanroom repository, and a pre-commit hook refuses secrets.
         6. Offers to open the project in VS Code.
         Existing projects are never overwritten.
Usage:   python3 tools/new_project.py [name]     (on the host)
         python3 tools/new_project.py "Customer project a.b.c"
Input:   folder name (letters, digits, spaces, . - _), a choice from the
         file names in env/, the network access and external skills.
Output:  the folder projects/<name>/.
"""
import datetime
import ipaddress
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "tools" / ".template"
ENV_DIR = ROOT / "env"
PLACEHOLDER = "    // @ENV_MOUNTS@\n"
# The env/ file that Docker loads as environment variables
TOKEN_FILE = "claude.env"
ENV_FILE_PLACEHOLDER = "    // @ENV_FILE@\n"
ENV_FILE_ARGUMENT = (
    "    // CLAUDE_CODE_OAUTH_TOKEN and friends, read on the host when the container is created\n"
    f'    "--env-file=${{localWorkspaceFolder}}/../../env/{TOKEN_FILE}",\n'
)
# Removed with TOKEN_FILE: containerEnv would override the value from the file
HOST_TOKEN = (
    ',\n    // Subscription token from the host (claude setup-token); empty means log in by hand\n'
    '    "CLAUDE_CODE_OAUTH_TOKEN": "${localEnv:CLAUDE_CODE_OAUTH_TOKEN}"'
)
# Where scripts/fetch_skills.py downloads from
SKILLS_HOST = "raw.githubusercontent.com"
# Starts and ends with a letter or digit, so no paths, hidden or odd folders
NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 ._-]*[A-Za-z0-9])?")
# Ranges an internal subnet must fall within
INTERNAL = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")]
VSCODE_SETTINGS = {"git.autoRepositoryDetection": False, "git.repositoryScanMaxDepth": 0}
GITIGNORE = """# Real values and chat history never go into git
private/
.claude-history/
env/
.env
*.env
*.pem
*.key
.DS_Store
"""


def write(path: Path, text: str) -> None:
    """UTF-8 with Unix line endings on every system, because containers read these files."""
    path.write_text(text, encoding="utf-8", newline="\n")


def env_files() -> list[str]:
    """Names only. Skips symlinks, .DS_Store, *.example and names with a comma."""
    found = []
    for folder, _, names in os.walk(ENV_DIR):
        for name in names:
            path = Path(folder) / name
            relative = path.relative_to(ENV_DIR).as_posix()
            if name != ".DS_Store" and not name.endswith(".example") and "," not in relative and not path.is_symlink():
                found.append(relative)
    return sorted(found)


def choose(files: list[str]) -> list[str]:
    if not files:
        print("No files in env/, nothing to offer.")
        return []
    print("\nWhich files from env/ may the container see?")
    for number, name in enumerate(files, 1):
        print(f"  {number}. {name}")
    while True:
        answer = input("Numbers (e.g. 1,3) or Enter for none: ").replace(",", " ").split()
        if all(a.isdecimal() and 1 <= int(a) <= len(files) for a in answer):
            return [files[i - 1] for i in sorted({int(a) for a in answer})]
        print("Invalid choice.")


def choose_network() -> tuple[bool, list[str]]:
    public = input("\nAllow all public internet? [y/N] ").strip().lower() == "y"
    while True:
        answer = input("Internal subnets to allow (e.g. 10.1.2.0/24,192.168.5.0/24) or Enter for none: ")
        try:
            subnets = [ipaddress.IPv4Network(a) for a in answer.replace(",", " ").split()]
        except ValueError as error:
            print(f"Invalid subnet: {error}")
            continue
        if all(any(s.subnet_of(n) for n in INTERNAL) for s in subnets):
            return public, [str(s) for s in subnets]
        print("Only internal (private) ranges are allowed here.")


def choose_skills() -> bool:
    return input(f"\nAllow external skills (opens {SKILLS_HOST})? [y/N] ").strip().lower() == "y"


def devcontainer(template: str, chosen: list[str]) -> str:
    """devcontainer.json for the chosen env files."""
    mounts = "".join(
        "    " + json.dumps(
            f"source=${{localWorkspaceFolder}}/../../env/{f},"
            f"target=/workspaces/env/{f},type=bind,readonly",
            ensure_ascii=False,
        ) + ",\n"
        for f in chosen
    )
    text = template.replace(PLACEHOLDER, mounts)
    if TOKEN_FILE in chosen:
        return text.replace(HOST_TOKEN, "").replace(ENV_FILE_PLACEHOLDER, ENV_FILE_ARGUMENT)
    return text.replace(ENV_FILE_PLACEHOLDER, "")


def git(folder: Path, *arguments: str) -> bool:
    return subprocess.run(["git", "-C", str(folder), *arguments], check=False).returncode == 0


def cleanroom_name() -> str:
    """Repository name of the cleanroom. A clone knows it as "template"."""
    for remote in ("template", "origin"):
        done = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", remote],
                              capture_output=True, text=True, check=False)
        url = done.stdout.strip().rstrip("/").removesuffix(".git")
        if url:
            return re.split(r"[/:]", url)[-1]
    return ROOT.name


def init_git(project: Path) -> None:
    """Own repository, so git in the project never acts on the cleanroom."""
    write(project / ".gitignore", GITIGNORE)
    if not shutil.which("git") or not git(project, "init", "-q", "-b", "main"):
        sys.exit(f"git init failed. Do not use git in {project} until it has its own repository.")
    block_push(project)
    guard_secrets(project)
    if not (git(project, "add", "-A") and git(project, "commit", "-q", "-m", "New project")):
        print("Repository created, but the first commit failed. Commit it yourself.")


def guard_secrets(repository: Path) -> None:
    """pre-commit hook that refuses keys, env files and other secrets."""
    hooks = repository / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    shutil.copy(ROOT / ".githooks" / "check_secrets.py", hooks / "check_secrets.py")
    hook = hooks / "pre-commit"
    # Windows often has "python" only; "python3" there can be a Store placeholder
    write(hook, "#!/bin/sh\npy=python3; \"$py\" -c '' 2>/dev/null || py=python\n"
                'exec "$py" "$(dirname "$0")/check_secrets.py" --staged\n')
    hook.chmod(0o755)


def block_push(repository: Path) -> None:
    """pre-push hook that refuses the cleanroom as destination."""
    hooks = repository / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    hook = hooks / "pre-push"
    write(
        hook,
        "#!/bin/sh\n"
        "# Refuses to push this project to the cleanroom repository.\n"
        f"name={shlex.quote(cleanroom_name())}\n"
        'case "${2%/}" in\n'
        '  */"$name"|*/"$name".git|*:"$name"|*:"$name".git)\n'
        '    echo "Refused: $2 is the cleanroom repository." >&2; exit 1;;\n'
        "esac\n"
    )
    hook.chmod(0o755)
    # A global core.hooksPath would otherwise skip this hook
    git(repository, "config", "core.hooksPath", ".git/hooks")


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else input("Folder name (e.g. Customer project a.b.c): ").strip()
    if not NAME.fullmatch(name):
        sys.exit("Invalid name: use letters, digits, spaces, . - _ "
                 "and start and end with a letter or digit")
    project = ROOT / "projects" / name
    if project.exists():
        sys.exit(f"Already exists: {project}")

    chosen = choose(env_files())
    public, subnets = choose_network()
    skills = choose_skills()
    shutil.copytree(TEMPLATE, project, ignore=shutil.ignore_patterns(".DS_Store"))

    config = project / ".devcontainer" / "devcontainer.json"
    text = devcontainer(config.read_text(encoding="utf-8"), chosen)
    write(config, text)

    if not skills:
        settings = project / "work" / ".claude" / "settings.json"
        data = json.loads(settings.read_text(encoding="utf-8"))
        del data["hooks"]["SessionStart"]
        write(settings, json.dumps(data, indent=2) + "\n")

    entries = (["@public-internet"] if public else []) + subnets + ([SKILLS_HOST] if skills else [])
    if entries:
        with (project / ".devcontainer" / "allowed-domains.txt").open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("\n# Network access chosen at project creation\n" + "\n".join(entries) + "\n")
    network = (f"- Public internet: {'yes' if public else 'no, only the listed hosts'}\n"
               f"- Internal subnets: {', '.join(subnets) or 'none'}\n"
               f"- External skills: {'yes' if skills else 'no'}")

    listing = "\n".join(f"- `/workspaces/env/{f}`" for f in chosen) or "- none"
    claude_md = project / "work" / "CLAUDE.md"
    write(
        claude_md,
        claude_md.read_text(encoding="utf-8")
        .replace("{{PROJECT}}", name)
        .replace("{{DATE}}", datetime.date.today().isoformat())
        .replace("{{ENV_LIST}}", listing)
        .replace("{{NETWORK}}", network)
    )

    # work/ is writable from the container. A repository made there would run its
    # own hooks on the host as soon as VS Code looks at it.
    vscode = project / ".vscode"
    vscode.mkdir(exist_ok=True)
    write(vscode / "settings.json", json.dumps(VSCODE_SETTINGS, indent=2) + "\n")

    init_git(project)
    print(f"\nDone: {project}")
    code = shutil.which("code")  # full path: on Windows it is code.cmd
    if code and input("Open in VS Code now? [y/N] ").strip().lower() == "y":
        subprocess.run([code, str(project)], check=False)
        print("In VS Code choose: 'Reopen in Container'.")


if __name__ == "__main__":
    main()
