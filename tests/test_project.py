import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import doctor
import new_project


class ProjectTest(unittest.TestCase):
    """Creates a project in a copy of the repository and checks it with doctor."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        for name in ("tools", ".githooks"):
            shutil.copytree(ROOT / name, self.root / name)
        (self.root / "env").mkdir()
        (self.root / "env" / "lab.env").write_text("A=1\n")
        template = self.root / "tools" / ".template"
        for module, attribute, value in (
            (new_project, "ROOT", self.root), (new_project, "TEMPLATE", template),
            (new_project, "ENV_DIR", self.root / "env"),
            (doctor, "ROOT", self.root), (doctor, "TEMPLATE", template),
        ):
            patch = mock.patch.object(module, attribute, value)
            patch.start()
            self.addCleanup(patch.stop)
        environment = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        patch = mock.patch.dict("os.environ", environment)
        patch.start()
        self.addCleanup(patch.stop)
        # Env file 1, no public internet, one subnet, no skills, do not open VS Code
        with mock.patch("builtins.input", side_effect=["1", "n", "10.1.2.0/24", "n", "n"]), \
                mock.patch.object(sys, "argv", ["new_project.py", "demo"]), \
                contextlib.redirect_stdout(io.StringIO()):
            new_project.main()
        self.project = self.root / "projects" / "demo"
        if os.name != "nt":
            subprocess.run(["chmod", "-R", "go-rwx", str(self.project / "private")], check=True)

    def doctor(self):
        doctor.failed = False
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            doctor.check_project(self.project)
        return output.getvalue()

    def test_new_project_passes(self):
        output = self.doctor()
        self.assertNotIn("FAIL", output)
        self.assertNotIn("warn", output)
        self.assertIn("extra network access: 10.1.2.0/24", output)

    def test_files_for_the_container_have_unix_line_endings(self):
        for name in (".devcontainer/devcontainer.json", ".devcontainer/allowed-domains.txt",
                     ".git/hooks/pre-commit", ".git/hooks/pre-push", "work/CLAUDE.md"):
            with self.subTest(name=name):
                self.assertNotIn(b"\r", (self.project / name).read_bytes())

    def test_repository_in_work_fails(self):
        subprocess.run(["git", "init", "-q", str(self.project / "work")], check=True)
        self.assertIn("FAIL  no git repository in work/", self.doctor())

    def test_added_mount_is_reported(self):
        config = self.project / ".devcontainer" / "devcontainer.json"
        config.write_text(config.read_text().replace('"mounts": [', '"mounts": [ "source=/,target=/host",'))
        self.assertIn("warn  devcontainer.json matches", self.doctor())

    def test_private_is_ignored_by_the_project(self):
        tracked = subprocess.run(["git", "-C", str(self.project), "ls-files"],
                                 capture_output=True, text=True, check=True).stdout
        self.assertIn(".vscode/settings.json", tracked)
        self.assertNotIn("private/", tracked)


if __name__ == "__main__":
    unittest.main()
