import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import translate


class TranslateTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name).resolve()
        for name in ("private/raw", "work/data", "work/output"):
            (self.project / name).mkdir(parents=True)
        self.table = self.project / "private" / "translate.csv"
        self.table.write_text("real,dummy\n10.1.2.1,198.18.0.1\nfw-acme,fw-a\n")

    def write(self, name, text):
        (self.project / name).write_text(text)

    def read(self, name):
        return (self.project / name).read_text()

    def run_translate(self, direction, force=False):
        with contextlib.redirect_stdout(io.StringIO()):
            translate.translate(self.project, self.table, direction, force)

    def refused(self, direction):
        with self.assertRaises(SystemExit):
            self.run_translate(direction)

    def test_encode_replaces_content_and_file_name(self):
        self.write("private/raw/fw-acme.cfg", "hostname fw-acme\nip 10.1.2.1\n")
        self.run_translate("encode")
        self.assertEqual(self.read("work/data/fw-a.cfg"), "hostname fw-a\nip 198.18.0.1\n")

    def test_address_after_a_letter_is_translated(self):
        self.write("private/raw/a.json", r'{"c": "a\n10.1.2.1"}')
        self.run_translate("encode")
        self.assertEqual(self.read("work/data/a.json"), r'{"c": "a\n198.18.0.1"}')

    def test_longer_address_is_not_touched(self):
        self.write("private/raw/a.cfg", "10.1.2.10\n")
        self.refused("encode")

    def test_nothing_is_written_with_an_untranslated_address(self):
        self.write("private/raw/a.cfg", "ip 10.1.2.1\n")
        self.write("private/raw/b.cfg", "ip 10.9.9.9\n")
        self.refused("encode")
        self.assertEqual(list((self.project / "work/data").iterdir()), [])

    def test_force_writes_anyway(self):
        self.write("private/raw/b.cfg", "ip 10.9.9.9\n")
        self.run_translate("encode", force=True)
        self.assertEqual(self.read("work/data/b.cfg"), "ip 10.9.9.9\n")

    def test_other_casing_is_refused(self):
        self.write("private/raw/a.cfg", "desc FW-ACME uplink\n")
        self.refused("encode")

    def test_files_of_an_earlier_run_are_removed(self):
        self.table.write_text("real,dummy\n10.1.2.1,198.18.0.1\n")
        self.write("private/raw/fw-acme.cfg", "hostname fw-acme\n")
        self.run_translate("encode")
        self.table.write_text("real,dummy\nfw-acme,fw-a\n")
        self.write("work/data/notes.txt", "made in the container\n")
        self.run_translate("encode")
        names = sorted(p.name for p in (self.project / "work/data").iterdir())
        self.assertEqual(names, ["fw-a.cfg", "notes.txt"])

    def test_real_value_in_another_file_in_data_is_refused(self):
        self.write("private/raw/a.cfg", "hostname fw-acme\n")
        self.write("work/data/old.cfg", "hostname fw-acme\n")
        self.refused("encode")

    @unittest.skipIf(sys.platform == "win32", "symlinks need extra rights on Windows")
    def test_stale_removal_does_not_follow_a_symlink(self):
        outside = self.project / "outside"
        outside.mkdir()
        (outside / "keep.txt").write_text("x")
        (self.project / "private/encoded.json").write_text('["link/keep.txt"]')
        (self.project / "work/data/link").symlink_to(outside)
        self.write("private/raw/a.cfg", "ok\n")
        self.refused("encode")
        self.assertTrue((outside / "keep.txt").exists())

    def test_decode_maps_new_addresses_in_a_known_subnet(self):
        self.write("work/output/plan.txt", "add 198.18.0.50 gw 198.18.0.1\n")
        self.run_translate("decode")
        self.assertEqual(self.read("private/report/plan.txt"), "add 10.1.2.50 gw 10.1.2.1\n")

    def test_decode_refuses_an_unknown_dummy_subnet(self):
        self.write("work/output/plan.txt", "add 198.18.77.1\n")
        self.refused("decode")
        self.assertFalse((self.project / "private/report").exists())

    @unittest.skipIf(sys.platform == "win32", "symlinks need extra rights on Windows")
    def test_symlinked_output_folder_is_refused(self):
        (self.project / "work/output").rmdir()
        (self.project / "work/output").symlink_to(self.project / "private")
        self.refused("decode")


if __name__ == "__main__":
    unittest.main()
