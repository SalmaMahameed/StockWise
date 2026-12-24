"""Source packaging tests run only in disposable Git repositories."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

SPEC = importlib.util.spec_from_file_location('build_submission', Path(__file__).resolve().parents[1] / 'tools/build_submission.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Disposable test')
        (self.root/'README.md').write_text('Test source')
        self.git('add', 'README.md')
        self.git('commit', '-qm', 'Test fixture')

    def tearDown(self): self.temp.cleanup()
    def git(self, *args):
        return subprocess.run(['git','-C',str(self.root),*args],check=True,capture_output=True)

    def test_source_only_and_commit_metadata(self):
        (self.root/'users.db').write_bytes(b'private untracked fixture')
        output=MODULE.build(self.root)
        with zipfile.ZipFile(output) as z:
            self.assertNotIn('StockWise/users.db',z.namelist())
            self.assertIn('StockWise/README.md',z.namelist())
            self.assertFalse(json.loads(z.read('StockWise/SOURCE_SNAPSHOT.json'))['accounts_included'])
        with self.assertRaises(ValueError): MODULE.build(self.root)

    def test_dirty_tracked_source_is_not_discarded(self):
        (self.root/'README.md').write_text('Uncommitted work')
        with self.assertRaises(ValueError): MODULE.build(self.root)
        self.assertEqual((self.root/'README.md').read_text(),'Uncommitted work')

    def test_tracked_private_files_are_refused(self):
        for name in ['users.db', 'data/raw/private.csv']:
            with self.subTest(name=name):
                path=self.root/name; path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(b'fixture')
                self.git('add',name); self.git('commit','-qm','Unsafe fixture')
                with self.assertRaises(ValueError): MODULE.build(self.root)
                self.git('rm',name); self.git('commit','-qm','Remove fixture')

if __name__=='__main__': unittest.main()
