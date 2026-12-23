"""Standard-library tests for safe local demo installation; no real data needed."""
from pathlib import Path
import importlib.util
import tempfile
import unittest
import warnings
from zipfile import ZipFile

SPEC = importlib.util.spec_from_file_location(
    "prepare_demo", Path(__file__).resolve().parents[1] / "prepare_demo.py"
)
demo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(demo)


class DemoSetupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / "StockWise"
        self.root.mkdir()
        self.package = self.base / "package.zip"

    def make_package(self, extra=None, missing=None):
        with ZipFile(self.package, "w") as archive:
            for name in sorted(demo.REQUIRED_FILES):
                if name != missing:
                    archive.writestr(demo.ARCHIVE_PREFIX + name, b"fixture data\x00\xff")
            for name, content in (extra or {}).items():
                archive.writestr(demo.ARCHIVE_PREFIX + name, content)
        return demo.sha256(self.package)

    def install(self, digest):
        return demo.install_demo(self.package, self.root, expected_sha256=digest)

    def test_installs_only_selected_paths_and_keeps_source(self):
        (self.root / "run_dashboard.py").write_text("# Current source", encoding="utf8")
        digest = self.make_package({
            "run_dashboard.py": "# Old source", "docs/submission.docx": "private",
            "web/index.html": "old interface", "models/model.pkl": "not needed",
            "database/schema_sqlserver.sql": "old schema",
        })
        self.assertEqual(self.install(digest), (len(demo.REQUIRED_FILES), 0))
        self.assertEqual((self.root / "run_dashboard.py").read_text(), "# Current source")
        self.assertFalse((self.root / "docs").exists())
        self.assertFalse((self.root / "web").exists())
        self.assertFalse((self.root / "models").exists())
        self.assertFalse((self.root / "database/schema_sqlserver.sql").exists())

    def test_repeat_run_keeps_identical_files(self):
        digest = self.make_package()
        self.install(digest)
        self.assertEqual(self.install(digest), (0, len(demo.REQUIRED_FILES)))

    def test_conflict_aborts_before_other_files_are_written(self):
        target = self.root / "outputs/recommendations.csv"
        target.parent.mkdir()
        target.write_bytes(b"User-edited results")
        digest = self.make_package()
        with self.assertRaisesRegex(ValueError, "Existing files differ"):
            self.install(digest)
        self.assertEqual(target.read_bytes(), b"User-edited results")
        self.assertFalse((self.root / "database/stockwise.db").exists())

    def test_wrong_checksum_writes_nothing(self):
        self.make_package()
        with self.assertRaisesRegex(ValueError, "verified demo package"):
            self.install("0" * 64)
        self.assertFalse(list(self.root.iterdir()))

    def test_incomplete_package_writes_nothing(self):
        digest = self.make_package(missing="database/stockwise.db")
        with self.assertRaisesRegex(ValueError, "Incomplete demo package"):
            self.install(digest)
        self.assertFalse(list(self.root.iterdir()))

    def test_path_traversal_is_rejected(self):
        digest = self.make_package({"reports/../../escape.txt": "unsafe"})
        with self.assertRaisesRegex(ValueError, "Unsafe path"):
            self.install(digest)
        self.assertFalse(list(self.root.iterdir()))
        self.assertFalse((self.base / "escape.txt").exists())

    def test_executable_inside_data_is_rejected(self):
        digest = self.make_package({"reports/unexpected.py": "print('unsafe')"})
        with self.assertRaisesRegex(ValueError, "Unexpected data file type"):
            self.install(digest)
        self.assertFalse(list(self.root.iterdir()))

    def test_case_insensitive_duplicate_is_rejected(self):
        digest = self.make_package({"outputs/RECOMMENDATIONS.CSV": "duplicate"})
        with self.assertRaisesRegex(ValueError, "Duplicate package path"):
            self.install(digest)
        self.assertFalse(list(self.root.iterdir()))

    def test_symbolic_link_destination_is_rejected(self):
        outside = self.base / "outside"
        outside.mkdir()
        try:
            (self.root / "reports").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this platform")
        digest = self.make_package()
        with self.assertRaisesRegex(ValueError, "symbolic-link destination"):
            self.install(digest)
        self.assertFalse(list(outside.iterdir()))

    def test_binary_bytes_are_preserved(self):
        digest = self.make_package()
        self.install(digest)
        for relative in demo.REQUIRED_FILES:
            self.assertEqual((self.root / relative).read_bytes(), b"fixture data\x00\xff")


if __name__ == "__main__":
    unittest.main()
