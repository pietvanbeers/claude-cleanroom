#!/usr/bin/env python3
"""
Name:    backup.py
Purpose: Encrypted backup of projects/, which is not in git.
How:     1. Asks for a passphrase twice. Press Enter to have one generated; it
            is shown once, after the backup is verified, and stored nowhere.
            Generating needs a real terminal, so it does not end up in a log.
         2. Packs projects/ into an AES-256 encrypted file. The passphrase goes
            in over stdin, so it is never in the process list or on disk.
            macOS: a disk image, made with hdiutil.
            Linux and Windows: a .tar.gz encrypted with gpg (on Windows the one
            that comes with Git for Windows). No unencrypted copy is written.
         3. Verifies the result.
         env/ is not included. Existing backups are never overwritten.
         Without the passphrase a backup cannot be restored.
Usage:   python3 tools/backup.py [destination folder]     (on the host)
         Default destination: ~/Backups/claude-projects
Restore: macOS: double-click the .dmg, enter the passphrase, copy what you need.
         Linux and Windows: gpg -o projects.tar.gz -d <file>.tar.gz.gpg
                            tar -xzf projects.tar.gz
Input:   projects/.
Output:  <destination>/projects-YYYY-MM-DD-HHMMSS.dmg or .tar.gz.gpg
"""
import datetime
import getpass
import os
import secrets
import shutil
import subprocess
import sys
import tarfile
import threading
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


def find_gpg() -> str:
    found = shutil.which("gpg")
    git = shutil.which("git")
    if not found and git and sys.platform == "win32":
        # <Git>/cmd/git.exe -> <Git>/usr/bin/gpg.exe
        bundled = Path(git).resolve().parent.parent / "usr" / "bin" / "gpg.exe"
        found = str(bundled) if bundled.is_file() else None
    return found or sys.exit("gpg not found. Install GnuPG (Windows: it comes with Git for Windows).")


def gpg_command(gpg: str, *arguments: str) -> list[str]:
    # The first line on stdin is the passphrase, everything after it is the data
    return [gpg, "--batch", "--quiet", "--no-symkey-cache", "--pinentry-mode", "loopback",
            "--passphrase-fd", "0", *arguments]


def gpg_backup(gpg: str, passphrase: str, source: Path, target: Path) -> None:
    """Streams source as .tar.gz through gpg into target, then reads it all back."""
    line = passphrase.encode() + b"\n"
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(descriptor, "wb") as out:
        process = subprocess.Popen(gpg_command(gpg, "--symmetric", "--cipher-algo", "AES256"),
                                   stdin=subprocess.PIPE, stdout=out)
        try:
            process.stdin.write(line)
            with tarfile.open(fileobj=process.stdin, mode="w|gz") as archive:
                archive.add(source, arcname=source.name)
            process.stdin.close()
        except BaseException:
            process.kill()
            process.wait()
            out.close()  # Windows cannot remove an open file
            target.unlink()  # never leave half a backup behind
            raise
    if process.wait() != 0:
        target.unlink()
        sys.exit("gpg could not encrypt the backup.")

    process = subprocess.Popen(gpg_command(gpg, "--decrypt"), stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def feed():
        with process.stdin, target.open("rb") as encrypted:
            process.stdin.write(line)
            shutil.copyfileobj(encrypted, process.stdin)

    feeder = threading.Thread(target=feed)
    feeder.start()
    with process.stdout:
        with tarfile.open(fileobj=process.stdout, mode="r|gz") as archive:
            for member in archive:
                if member.isfile():
                    content = archive.extractfile(member)
                    while content.read(1 << 20):
                        pass
        process.stdout.read()
    feeder.join()
    if process.wait() != 0:
        sys.exit(f"Verification failed: {target}")


def main() -> None:
    if len(sys.argv) > 2:
        sys.exit("Usage: backup.py [destination folder]")
    destination = Path(sys.argv[1] if len(sys.argv) == 2 else "~/Backups/claude-projects")
    destination = destination.expanduser().resolve()
    if destination == ROOT or ROOT in destination.parents:
        sys.exit("Choose a destination outside the repository.")
    if not any(p.is_dir() for p in PROJECTS.glob("*")):
        sys.exit("No projects to back up.")

    mac = sys.platform == "darwin"
    gpg = None if mac else find_gpg()  # before asking, so a missing tool stops early
    passphrase, generated = ask_passphrase()

    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    image = destination / f"projects-{datetime.datetime.now():%Y-%m-%d-%H%M%S}.{'dmg' if mac else 'tar.gz.gpg'}"
    if image.exists():
        sys.exit(f"Already exists: {image}")
    if mac:
        hdiutil(passphrase, "create", "-encryption", "AES-256", "-format", "UDZO",
                "-volname", "claude-projects", "-srcfolder", str(PROJECTS), str(image))
        image.chmod(0o600)
        hdiutil(passphrase, "verify", str(image))
    else:
        gpg_backup(gpg, passphrase, PROJECTS, image)
    print(f"Backup written and verified: {image}")
    if generated:
        print(f"\nPassphrase: {passphrase}\n"
              "Save it in your password manager now. It is not shown again.")


if __name__ == "__main__":
    main()
