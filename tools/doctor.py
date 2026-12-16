#!/usr/bin/env python3
"""
Name:    doctor.py
Purpose: Check that the host and every project are ready before you start.
How:     1. Host: Python, Docker, VS Code and the Dev Containers extension.
         2. Repository: env/ present, private (not checked on Windows), and ignored by git.
         3. Per project: the env files it mounts still exist, private/ is only
            readable by you, and work/ holds no git repository. The container
            definition, Claude settings and secret hook are compared with the
            current template, and extra network access is listed.
         Looks at names and permissions only. Never opens a file in env/ and
         changes nothing.
Usage:   python3 tools/doctor.py     (on the host)
Input:   none.
Output:  one line per check. Exit code 1 if something fails.
"""
import filecmp
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from new_project import devcontainer

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "tools" / ".template"
ENV_MOUNT = re.compile(r'"source=\$\{localWorkspaceFolder\}/\.\./\.\./env/(.+?),target=')
# Identical in every project
SHARED = ("Dockerfile", "init-firewall.sh")

failed = False


def report(level: str, message: str) -> None:
    global failed
    failed = failed or level == "FAIL"
    print(f"{level:4}  {message}")


def check(ok: bool, message: str, fix: str, level: str = "FAIL") -> bool:
    report("ok" if ok else level, message if ok else f"{message} -> {fix}")
    return ok


def output(*command: str) -> str | None:
    program = shutil.which(command[0]) or command[0]  # on Windows "code" is code.cmd
    try:
        done = subprocess.run((program, *command[1:]), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def is_private(path: Path) -> bool:
    return not stat.S_IMODE(path.lstat().st_mode) & 0o077


def open_entries(folder: Path) -> int:
    """Number of files and folders that others can access."""
    count = 0 if is_private(folder) else 1
    for base, dirs, names in os.walk(folder):
        count += sum(not is_private(Path(base) / n) for n in dirs + names
                     if not (Path(base) / n).is_symlink())
    return count


def check_private(folder: Path, name: str) -> None:
    if os.name == "nt":  # Windows uses access lists, the mode bits say nothing there
        report("info", f"{name} permissions are not checked on Windows")
    else:
        check(open_entries(folder) == 0, f"{name} is only accessible to you", "run ./setup.sh")


def check_host() -> None:
    check(sys.version_info >= (3, 10), "Python 3.10 or newer", "install a newer Python")
    check(output("docker", "info") is not None, "Docker is running", "start Docker, or OrbStack on macOS")
    if check(shutil.which("code") is not None, "VS Code 'code' command",
             "install it from the VS Code command palette", "warn"):
        extensions = (output("code", "--list-extensions") or "").lower().split()
        check("ms-vscode-remote.remote-containers" in extensions, "Dev Containers extension",
              "code --install-extension ms-vscode-remote.remote-containers", "warn")


def check_repository() -> None:
    env = ROOT / "env"
    if check(env.is_dir() and not env.is_symlink(), "env/ folder", "run ./setup.sh"):
        check_private(env, "env/")
    if (ROOT / ".git").exists():
        check(output("git", "-C", str(ROOT), "check-ignore", "-q", "env/probe") is not None,
              "git ignores env/", "restore .gitignore")
        check(not output("git", "-C", str(ROOT), "ls-files", "env", "projects/*/*"),
              "no env or project files in git", "remove them with git rm --cached")


def nested_repositories(work: Path) -> list[str]:
    """.git entries in work/. The container can write them, the host would run them."""
    return sorted(
        (Path(base) / name).relative_to(work).as_posix()
        for base, dirs, names in os.walk(work)
        for name in dirs + names
        if name.lower() == ".git"
    )


def read(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.is_file() and not path.is_symlink() else None


def settings_match(path: Path) -> bool:
    """Equal to the template, with or without the hook for external skills."""
    expected = json.loads((TEMPLATE / "work" / ".claude" / "settings.json").read_text(encoding="utf-8"))
    try:
        mine = json.loads(read(path) or "")
    except ValueError:
        return False
    if mine == expected:
        return True
    del expected["hooks"]["SessionStart"]
    return mine == expected


def network_lines(path: Path) -> set[str]:
    lines = (read(path) or "").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")}


def check_project(project: Path) -> None:
    print(f"\nProject {project.name}")
    config = project / ".devcontainer" / "devcontainer.json"
    if not check(config.is_file() and (project / "work").is_dir(), "layout",
                 "not created by new_project.py?"):
        return
    text = config.read_text(encoding="utf-8")
    chosen = ENV_MOUNT.findall(text)
    for name in chosen:
        check((ROOT / "env" / name).is_file(), f"env file {name}",
              "put it back or remove its mount from devcontainer.json")
    private = project / "private"
    if private.is_dir():
        check_private(private, "private/")
    nested = nested_repositories(project / "work")
    check(not nested, "no git repository in work/",
          f"do not run git there, remove: {', '.join(nested)}")

    expected = devcontainer(read(TEMPLATE / ".devcontainer" / "devcontainer.json"), chosen)
    check(text == expected, "devcontainer.json matches the template",
          "compare the mounts and settings, then rebuild", "warn")
    for name in SHARED:
        mine = project / ".devcontainer" / name
        check(mine.is_file() and filecmp.cmp(mine, TEMPLATE / ".devcontainer" / name, shallow=False),
              f"{name} matches the template", "copy it from tools/.template/ and rebuild", "warn")
    check(settings_match(project / "work" / ".claude" / "settings.json"),
          "Claude settings match the template", "compare with tools/.template/", "warn")
    hook = project / ".git" / "hooks" / "check_secrets.py"
    check(read(hook) == read(ROOT / ".githooks" / "check_secrets.py"), "secret hook is current",
          "copy .githooks/check_secrets.py to .git/hooks/", "warn")
    check(read(project / ".vscode" / "settings.json") is not None, "VS Code settings",
          'set "git.autoRepositoryDetection": false in .vscode/settings.json', "warn")
    listed = "allowed-domains.txt"
    extra = network_lines(project / ".devcontainer" / listed) - network_lines(TEMPLATE / ".devcontainer" / listed)
    if extra:
        report("info", f"extra network access: {', '.join(sorted(extra))}")


def main() -> None:
    print("Host")
    check_host()
    print("\nRepository")
    check_repository()
    projects = ROOT / "projects"
    for project in sorted(p for p in projects.glob("*") if p.is_dir()):
        check_project(project)
    print("\nSomething needs attention." if failed else "\nReady.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
