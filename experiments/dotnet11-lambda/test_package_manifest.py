import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

spec = importlib.util.spec_from_file_location('package_manifest', Path(__file__).with_name('package_manifest.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class InventoryTest(unittest.TestCase):
    def test_compare_accepts_same_contents_and_rejects_changed_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = Path(directory) / 'first.zip', Path(directory) / 'second.zip'
            script = Path(__file__).with_name('package_manifest.py')
            with zipfile.ZipFile(first, 'w', compression=zipfile.ZIP_STORED) as archive:
                archive.writestr('bootstrap', b'synthetic')
            with zipfile.ZipFile(second, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr('bootstrap', b'synthetic')
            result = subprocess.run([sys.executable, script, 'compare', first, second], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            with zipfile.ZipFile(second, 'w') as archive:
                archive.writestr('bootstrap', b'changed')
            result = subprocess.run([sys.executable, script, 'compare', first, second], capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def test_inventory_changes_when_package_content_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / 'pilot.zip'
            with zipfile.ZipFile(package, 'w') as archive:
                archive.writestr('bootstrap', b'first')
            first = module.inventory(package)
            with zipfile.ZipFile(package, 'w') as archive:
                archive.writestr('bootstrap', b'second')
            second = module.inventory(package)
            self.assertNotEqual(first['archiveSha256'], second['archiveSha256'])
            self.assertNotEqual(first['files'][0]['sha256'], second['files'][0]['sha256'])

    def test_duplicate_names_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / 'pilot.zip'
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                with zipfile.ZipFile(package, 'w') as archive:
                    archive.writestr('bootstrap', b'first')
                    archive.writestr('bootstrap', b'second')
            with self.assertRaises(ValueError):
                module.inventory(package)

    def test_verify_detects_a_changed_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / 'pilot.zip'
            manifest = Path(directory) / 'inventory.json'
            script = Path(__file__).with_name('package_manifest.py')
            with zipfile.ZipFile(package, 'w') as archive:
                archive.writestr('bootstrap', b'first')
            subprocess.run([sys.executable, script, 'create', package, manifest], check=True)
            subprocess.run([sys.executable, script, 'verify', package, manifest], check=True, capture_output=True)
            with zipfile.ZipFile(package, 'w') as archive:
                archive.writestr('bootstrap', b'second')
            result = subprocess.run([sys.executable, script, 'verify', package, manifest], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
