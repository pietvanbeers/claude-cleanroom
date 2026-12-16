import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import backup


class GpgBackupTest(unittest.TestCase):
    def setUp(self):
        try:
            self.gpg = backup.find_gpg()
        except SystemExit:
            self.skipTest("gpg is not installed")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        (self.folder / "projects" / "demo").mkdir(parents=True)
        # Larger than a pipe buffer, so writer and reader have to run together
        self.content = bytes(range(256)) * 20000
        (self.folder / "projects" / "demo" / "a.bin").write_bytes(self.content)
        self.target = self.folder / "backup.tar.gz.gpg"

    def test_backup_can_be_restored(self):
        backup.gpg_backup(self.gpg, "a-long-passphrase", self.folder / "projects", self.target)
        done = subprocess.run(backup.gpg_command(self.gpg, "--decrypt"),
                              input=b"a-long-passphrase\n" + self.target.read_bytes(),
                              capture_output=True, check=True)
        (self.folder / "restored.tar.gz").write_bytes(done.stdout)
        shutil.unpack_archive(self.folder / "restored.tar.gz", self.folder / "restored")
        self.assertEqual((self.folder / "restored/projects/demo/a.bin").read_bytes(), self.content)

    def test_existing_backup_is_not_overwritten(self):
        self.target.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            backup.gpg_backup(self.gpg, "a-long-passphrase", self.folder / "projects", self.target)
        self.assertEqual(self.target.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
