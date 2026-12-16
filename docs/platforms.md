# Linux and Windows

**What:** the differences from macOS. The containers are the same everywhere.

## Linux

- Install Docker Engine or Docker Desktop. Your user must be able to run `docker`.
- Dev Containers gives the container user your user id, so it can read the env
  files that only you can read.
- With SELinux (for example Fedora) bind mounts can be refused. This is not tested.

## Windows

Pick one of two ways.

**WSL 2 (recommended).** Clone inside the Linux file system (`~/`, not `/mnt/c/`),
turn on WSL integration in Docker Desktop and follow the Linux steps. File
permissions work as on Linux.

**Native.** Install Docker Desktop, Git for Windows, Python and VS Code.

- Run `./setup.sh` in Git Bash.
- Use `python` where the README says `python3`.
- File permissions are not set or checked. Keep the repository inside your own
  user folder, so other accounts cannot read `env/`.
- The chat history hook on the host calls `python3`. Without that command, host
  chats are not copied. Containers are not affected.

## Backup

| System | File | Restore |
| --- | --- | --- |
| macOS | `.dmg` | double-click |
| Linux, Windows | `.tar.gz.gpg` | `gpg -o projects.tar.gz -d <file>`, then `tar -xzf projects.tar.gz` |

## Existing projects

Copy `tools/.template/.devcontainer/init-firewall.sh` to a project and rebuild if
you edit its allow list on Windows.
