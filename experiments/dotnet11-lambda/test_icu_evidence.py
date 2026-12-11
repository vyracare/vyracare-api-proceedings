import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('icu_evidence', Path(__file__).with_name('icu_evidence.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class IcuEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.hashes = {name: str(index) * 64 for index, name in enumerate(module.LIBRARIES, 1)}
        self.inventory = {'archiveSha256': 'a' * 64, 'files': [
            {'path': 'lib/' + name, 'sha256': digest} for name, digest in self.hashes.items()]}
        self.checksums = '\n'.join(f'{digest}  /usr/lib64/{name}' for name, digest in self.hashes.items())
        self.rpm = 'libicu|67.1|7.amzn2023.0.4|x86_64|icu.src.rpm|license'

    def test_matches_all_packaged_libraries(self):
        result = module.evidence(self.inventory, self.rpm, self.checksums)
        self.assertEqual(len(result['libraries']), 3)
        self.assertEqual(result['archiveSha256'], self.inventory['archiveSha256'])

    def test_mismatch_or_wrong_package_fails(self):
        self.inventory['files'][0]['sha256'] = 'b' * 64
        with self.assertRaises(ValueError):
            module.evidence(self.inventory, self.rpm, self.checksums)
        with self.assertRaises(ValueError):
            module.evidence(self.inventory, self.rpm.replace('67.1', '68.1'), self.checksums)

    def test_missing_library_fails(self):
        with self.assertRaises(ValueError):
            module.evidence(self.inventory, self.rpm, self.checksums.splitlines()[0])
