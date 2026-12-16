"""The samples are built from parts, so this file does not trip the scanners."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / ".githooks" / "check_public.py"
LINK = "https://claude.ai/code/" + "session_0123456789abcdef"
NOREPLY = "1+t@users.noreply.github.com"


class CheckPublicTest(unittest.TestCase):
    def run_script(self, *arguments, cwd=None, environment=None):
        return subprocess.run([sys.executable, str(SCRIPT), *arguments], cwd=cwd, capture_output=True,
                              env=os.environ | (environment or {}), check=False).returncode

    def commit(self, message, email):
        with tempfile.TemporaryDirectory() as folder:
            identity = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": email,
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": email}
            subprocess.run(["git", "init", "-q", folder], check=True)
            subprocess.run(["git", "-C", folder, "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
                            "commit", "-q", "--allow-empty", "-m", message],
                           env=os.environ | identity, check=True)
            return self.run_script("--commits", "HEAD", cwd=folder)

    def test_clean_commit_passes(self):
        self.assertEqual(self.commit("fix: x", NOREPLY), 0)

    def test_session_link_in_commit_is_refused(self):
        self.assertEqual(self.commit("fix: x\n\nClaude-Session: " + LINK, NOREPLY), 1)

    def test_personal_email_is_refused(self):
        self.assertEqual(self.commit("fix: x", "someone@example.com"), 1)

    def test_pull_request_text(self):
        self.assertEqual(self.run_script("--env", "BODY", environment={"BODY": "text\n" + LINK}), 1)
        self.assertEqual(self.run_script("--env", "BODY", environment={"BODY": "text"}), 0)


if __name__ == "__main__":
    unittest.main()
