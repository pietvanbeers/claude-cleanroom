![Claude Cleanroom](docs/images/project_image.png)
# Claude cleanroom

[![secrets](https://github.com/pietvanbeers/claude-cleanroom/actions/workflows/secrets.yml/badge.svg?branch=main)](https://github.com/pietvanbeers/claude-cleanroom/actions/workflows/secrets.yml)

Start an isolated Claude Code project in one command. Several projects share one
`env/` folder, and each project only sees the files you pick for it.

## Requirements

- macOS, Linux or Windows with Docker (on macOS also OrbStack)
- VS Code with the Dev Containers extension
- Python 3.10 or newer, and Git
- `gpg` for backups on Linux and Windows

On Linux and Windows, read [docs/platforms.md](docs/platforms.md) first.

## Quick start

1. Clone the repository and prepare it (safe to run again):

   ```bash
   git clone https://github.com/pietvanbeers/claude-cleanroom.git
   cd claude-cleanroom
   ./setup.sh
   ```

2. Add your variable files to `env/`, for example `env/lab.env`. See
   `env.example` for the format. Run `./setup.sh` again to lock their permissions.

3. Create a project. The script lists the file names in `env/` and asks which
   ones the project may see:

   ```bash
   python3 tools/new_project.py "Customer project a.b.c"
   ```

   The name is the folder name under `projects/`. Quote it if it has spaces,
   also when you pass the path to other tools.

4. Open `projects/<name>/` in VS Code, choose "Reopen in Container" and start
   `claude` in the terminal. Each project needs its own login, unless you pass a
   token ([docs/login.md](docs/login.md)).

## Repository layout

```
env/                 your variable files (never in git)
projects/            your projects (never in git)
scripts/             reusable scripts, read-only inside containers
docs/                short docs per feature
.githooks/           blocks secrets and pushes to main
.github/             secret scan, ruleset, issue and PR templates
tests/               unit tests and a container test
tools/
  new_project.py     creates a project
  translate.py       real <-> dummy values
  doctor.py          checks host and projects
  backup.py          encrypted backup of projects/
  .template/         what every new project starts from (hidden)
setup.sh             creates env/ and sets permissions
CLAUDE.md            rules for Claude, shared by all projects
```

## Project layout

```
projects/<name>/
  .devcontainer/     container definition, host only
  private/           host only
    raw/             source files with real values
    translate.csv    real,dummy
    report/          reports with real values
  work/              the only folder the container sees
    CLAUDE.md  .claude/  data/  history/  output/  template/  requirements.txt
```

Files ending in `.example` show the expected format. They are not offered as env
files and are not translated.

## Git per project

Each new project is its own git repository without a remote, so commits and
pushes in the project never touch the cleanroom. `private/` and chat history are
ignored, and a `pre-push` hook refuses the cleanroom repository as destination
(`git push --no-verify` skips the hook). Add a remote of your own if you want one.

## Several environments

Want this repository five times on your laptop, one per environment? Clone it
under another folder name and run `setup.sh` in each clone:

```bash
git clone git@github.com:pietvanbeers/claude-cleanroom.git customer-a
cd customer-a && ./setup.sh
```

Each clone has its own `env/`, `projects/` and git history. Because the folder
name differs, `setup.sh` renames `origin` to `template` and disables pushing to
it, and creates a branch named after the folder (here `customer-a`).
`git pull template main` brings in updates. Add your own `origin` if you want
to push a clone somewhere.

## Working modes

Claude starts in **advise**. Name another mode to switch.

| Mode | Claude does |
| --- | --- |
| advise | investigates and recommends, changes nothing |
| plan | writes a plan with rollback and test to `history/`, then waits |
| write | carries out the agreed work, tests it and logs it |

The modes are instructions in `CLAUDE.md`, not a technical block.

## Real and dummy values

Run these on the host, from the repository root.

```bash
python3 tools/translate.py scan projects/<name>     # add IPs to the table
python3 tools/translate.py encode projects/<name>   # private/raw -> work/data
python3 tools/translate.py decode projects/<name>   # work/output -> private/report
```

- Each real /24 becomes its own dummy /24 in `198.18.0.0/15`; the last number stays.
  `decode` also translates addresses Claude added inside a known /24.
- Nothing is written when `encode` would leave a real value or an untranslated
  address in `work/data/`, or `decode` a dummy address. `--force` overrides.
- `encode` removes the files of an earlier run that no longer have a source.
- Add names (hosts, domains) to `private/translate.csv` by hand. Matching is case
  sensitive.
- IPv6, MAC addresses and binary files (xlsx, docx, pdf) are not translated.
- Check `work/data/` before you let Claude read it.

## Network, skills and login

`new_project.py` also asks which network access the project gets and whether it
may download external skills. Both default to no.

| Topic | Doc |
| --- | --- |
| Allow list, public internet, internal subnets | [docs/network.md](docs/network.md) |
| Skills downloaded at startup (`human-writing`) | [docs/skills.md](docs/skills.md) |
| Reusing your Claude login | [docs/login.md](docs/login.md) |

## Python packages

Add them to `work/requirements.txt` and rebuild the container.

## Check and backup

```bash
python3 tools/doctor.py                 # is everything ready?
python3 tools/backup.py [destination]   # encrypted backup of projects/
```

`projects/` is not in git, so back it up. The default destination is on the same
disk; point it at an external or synced folder to survive a disk failure. A lost
passphrase means a lost backup. `env/` is not included. Press Enter at the
passphrase question to have one generated.

## Chat history

Every chat is copied to `.claude-history/` as JSON lines, one file per session:
in the repository root for host sessions, in `work/` for project containers.

```bash
grep -ri "word" .claude-history projects/*/work/.claude-history
```

The files hold everything Claude read, possibly including secrets. They stay out
of git. Project history is part of the backup; root history is not.

## Limits of the isolation

- A chosen `env/` file is readable inside that container, and whatever Claude
  reads is sent to Anthropic.
- DNS is open, so the firewall does not stop a deliberate attempt to leak data.
- VS Code may forward your SSH agent and git credentials into containers.
- `work/` is writable from the container. Don't run git in it on the host: a
  repository made there can run commands on your computer. New projects turn off
  repository detection in VS Code, and `doctor.py` fails on a `.git` in `work/`.
- Claude running directly on the host is not contained. It asks before reading
  `env/` or `projects/*/private/` with its file tools, but those rules do not stop
  shell commands. Work on real data in the container.
- Inside a container Claude cannot reach `private/`, including `translate.csv`,
  and cannot change the firewall. It can read the allow list, so it sees the
  internal hosts and subnets you opened.

## No secrets in git

Three layers, described in [docs/secrets.md](docs/secrets.md): `.gitignore`, git
hooks that refuse a commit or push, and a GitHub Action.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and the commit, issue and
pull request templates. Report security problems as described in
[SECURITY.md](SECURITY.md).

## Never to main

`setup.sh` turns on the hooks in `.githooks/`. They refuse commits, merges and
pushes to `main`. In the cleanroom, work on a `feat/`, `fix/`, `docs/`, `chore/`
or `refactor/` branch and open a pull request. In a clone, work on the branch
named after its folder.

Local hooks can be skipped (`--no-verify`) and do not cover the merge button on
GitHub. Branch protection does: see
[docs/branch-protection.md](docs/branch-protection.md).

## License

[MIT](LICENSE)
