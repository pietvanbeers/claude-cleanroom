"""The samples are built from parts, so this file does not trip the scanners."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / ".githooks" / "check_secrets.py"
VALUE = "Abc123" + "Def456"
SECRETS = [
    "tacacs-server key 7 " + "094F471A1A0A",
    "snmp-server community " + "S3cretComm RW",
    "set snmp community " + "S3cretComm",
    "radius-server key " + VALUE,
    "  set psksecret " + "SuperGeheim123",
    "password" + ": hunter2hunter2",
    "API_TOKEN" + "=" + VALUE,
    '"client_secret": "' + VALUE + '"',
    "secret " + '"$9$' + 'abcdEFGH1234"',
    "encrypted-password " + "$6$" + "saltsalt$" + "a" * 40,
    "neighbor x password 7 " + "094F471A1A0A",
]
HARMLESS = [
    "API_TOKEN=replace-me",
    'passphrase = getpass.getpass("Passphrase: ")',
    "token = response.json()",
    '"CLAUDE_CODE_OAUTH_TOKEN": "${localEnv:CLAUDE_CODE_OAUTH_TOKEN}"',
    "snmp-server community <name> RO",
    "set password ******",
]


class CheckSecretsTest(unittest.TestCase):
    def scan(self, name, text):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["git", "init", "-q", folder], check=True)
            (Path(folder) / name).write_text(text + "\n")
            subprocess.run(["git", "-C", folder, "add", "-f", name], check=True)
            return subprocess.run([sys.executable, str(SCRIPT), "--staged"], cwd=folder,
                                  capture_output=True, text=True, check=False).returncode

    def test_secrets_are_refused(self):
        for line in SECRETS:
            with self.subTest(line=line):
                self.assertEqual(self.scan("a.txt", line), 1)

    def test_harmless_lines_pass(self):
        for line in HARMLESS:
            with self.subTest(line=line):
                self.assertEqual(self.scan("a.txt", line), 0)

    def test_env_file_name_is_refused(self):
        self.assertEqual(self.scan("lab.env", "A=1"), 1)


if __name__ == "__main__":
    unittest.main()
