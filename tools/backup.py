#!/usr/bin/env python3
"""
Name:    backup.py
Purpose: Encrypted backup of projects/, which is not in git.
How:     1. Asks for a passphrase twice. Press Enter to have one generated; it
            is shown once, after the backup is verified, and stored nowhere.
            Generating needs a real terminal, so it does not end up in a log.
         2. Packs projects/ into an AES-256 encrypted disk image with the
            macOS tool hdiutil. The passphrase goes in over stdin, so it is
            never in the process list or on disk.
         3. Verifies the image.
         env/ is not included. Existing backups are never overwritten.
         Without the passphrase a backup cannot be restored.
Usage:   python3 tools/backup.py [destination folder]     (on the host)
         Default destination: ~/Backups/claude-projects
Restore: double-click the .dmg, enter the passphrase, copy what you need.
Input:   projects/.
Output:  <destination>/projects-YYYY-MM-DD-HHMMSS.dmg
"""
import datetime
import getpass
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "projects"
# No 0/O or 1/l/I, so it can be typed over without mistakes
ALPHABET = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate() -> str:
    return "-".join("".join(secrets.choice(ALPHABET) for _ in range(5)) for _ in range(5))


def ask_passphrase() -> tuple[str, bool]:
    """Returns the passphrase and whether it was generated."""
    passphrase = getpass.getpass("Passphrase for this backup (Enter = generate one): ")
    if not passphrase:
        if not sys.stdout.isatty():
            sys.exit("Run this in a terminal to generate a passphrase.")
        return generate(), True
    if len(passphrase) < 12:
        sys.exit("Use at least 12 characters, or press Enter to generate one.")
    if getpass.getpass("Repeat passphrase: ") != passphrase:
        sys.exit("The passphrases differ.")
    return passphrase, False


def hdiutil(passphrase: str, *arguments: str) -> None:
    done = subprocess.run(["hdiutil", *arguments, "-stdinpass"], input=passphrase.encode(),
                          capture_output=True)
    if done.returncode != 0:
        sys.exit(f"hdiutil {arguments[0]} failed: {done.stderr.decode(errors='replace').strip()}")


def main() -> None:
    if len(sys.argv) > 2:
        sys.exit("Usage: backup.py [destination folder]")
    destination = Path(sys.argv[1] if len(sys.argv) == 2 else "~/Backups/claude-projects")
    destination = destination.expanduser().resolve()
    if destination == ROOT or ROOT in destination.parents:
        sys.exit("Choose a destination outside the repository.")
    if not any(p.is_dir() for p in PROJECTS.glob("*")):
        sys.exit("No projects to back up.")

    passphrase, generated = ask_passphrase()

    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    image = destination / f"projects-{datetime.datetime.now():%Y-%m-%d-%H%M%S}.dmg"
    if image.exists():
        sys.exit(f"Already exists: {image}")
    hdiutil(passphrase, "create", "-encryption", "AES-256", "-format", "UDZO",
            "-volname", "claude-projects", "-srcfolder", str(PROJECTS), str(image))
    image.chmod(0o600)
    hdiutil(passphrase, "verify", str(image))
    print(f"Backup written and verified: {image}")
    if generated:
        print(f"\nPassphrase: {passphrase}\n"
              "Save it in your password manager now. It is not shown again.")


if __name__ == "__main__":
    main()
