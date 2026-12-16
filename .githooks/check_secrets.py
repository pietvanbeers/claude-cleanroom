#!/usr/bin/env python3
"""
Name:    check_secrets.py
Purpose: Keep keys, certificates, env files and other secrets out of git.
How:     1. Takes the files that are staged, or changed in a set of commits.
         2. Refuses file names that normally hold secrets (*.example is fine).
         3. Refuses content that looks like a key, token or password hash.
         It reports file and reason, never the value. It only catches known
         patterns, so it is a safety net and not a guarantee.
Usage:   python3 .githooks/check_secrets.py --staged
         python3 .githooks/check_secrets.py --commits <git rev-list arguments>
         Add a line with "allow-secret" to accept a false positive in content.
Input:   the git repository in the current directory.
Output:  findings on stderr; exit code 1 when there is at least one.
"""
import re
import subprocess
import sys

NAMES = re.compile(
    r"^env/|^projects/(?!\.gitkeep$)|^private/|(^|/)\.claude-history/"
    r"|(^|/)\.env(\..*)?$|\.env$"
    r"|\.(pem|key|p12|pfx|ppk|kdbx|crt|cer|der|jks|keystore|ovpn|tfstate|tfvars)(\.backup)?$"
    r"|(^|/)id_(rsa|dsa|ecdsa|ed25519)$"
)
CONTENT = {
    "Claude session link": r"claude\.ai/code/session_[A-Za-z0-9]{10,}",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY( BLOCK)?-----",
    "certificate": r"-{5}BEGIN CERTIFICATE-{5}",
    "Anthropic key": r"sk-ant-[A-Za-z0-9_-]{20,}",
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,}",
    "AWS key": r"AKIA[0-9A-Z]{16}",
    "Slack token": r"xox[abpr]-[A-Za-z0-9-]{20,}",
    "FortiGate encrypted secret": r"\bENC [A-Za-z0-9+/=]{20,}",
    "network device password": r"\b(secret|password|key) [05789] \S{6,}",
    "SNMP community": r"\bsnmp(-server)? community (?![<$])\S{4,}",
    "TACACS or RADIUS key": r"\b(tacacs|radius)-server key (?![<$]|\d )\S{4,}",
    "FortiGate password": r"^\s*set (psksecret|passwd|password|secret|auth-pwd|priv-pwd) (?!ENC\b|[<$*])\S{6,}",
    "Junos secret": r"\$9\$[A-Za-z0-9./-]{8,}",
    "password hash": r"\$[156]\$[A-Za-z0-9./]{4,16}\$[A-Za-z0-9./]{20,}",
    # The value needs a digit, so placeholders and code are left alone
    "password or token value": (
        r"(?i:password|passwd|secret|token|api_?key)[\"']?\s*[:=]\s*[\"']?"
        r"(?=[A-Za-z_!@#%^&*+-]*\d)[A-Za-z0-9_!@#%^&*+-]{8,}(?=[\"'\s,;]|$)"
    ),
}
PATTERNS = {reason: re.compile(pattern) for reason, pattern in CONTENT.items()}


def git(*arguments: str) -> bytes:
    return subprocess.run(["git", *arguments], capture_output=True, check=True).stdout


def paths(output: bytes) -> list[str]:
    return [p.decode("utf-8", "surrogateescape") for p in output.split(b"\0") if p]


def candidates(arguments: list[str]):
    """Yields (path, git object name) for every added or changed file."""
    if arguments == ["--staged"]:
        for path in paths(git("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=AMT", "-z")):
            yield path, f":{path}"
    elif arguments[:1] == ["--commits"] and len(arguments) > 1:
        for commit in git("rev-list", *arguments[1:]).decode().split():
            changed = git("diff-tree", "-r", "-m", "--root", "--no-commit-id", "--name-only",
                          "--no-renames", "--diff-filter=AMT", "-z", commit)
            for path in paths(changed):
                yield path, f"{commit}:{path}"
    else:
        sys.exit("Usage: check_secrets.py --staged | --commits <rev-list arguments>")


def problems(path: str, name: str):
    if NAMES.search(path) and not path.endswith(".example"):
        yield "this file name usually holds secrets"
    if git("cat-file", "-t", name).strip() != b"blob":
        return
    for number, line in enumerate(git("cat-file", "blob", name).decode("utf-8", "replace").splitlines(), 1):
        if "allow-secret" not in line:
            for reason, pattern in PATTERNS.items():
                if pattern.search(line):
                    yield f"line {number}: {reason}"


def main() -> None:
    found = sorted({f"{path}: {reason}" for path, name in candidates(sys.argv[1:])
                    for reason in problems(path, name)})
    if found:
        print("Refused: possible secrets.", *found, sep="\n  ", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
