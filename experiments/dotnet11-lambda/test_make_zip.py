import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location('make_zip', Path(__file__).with_name('make-zip.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PackageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.stage = self.root / 'stage'
        (self.stage / 'lib').mkdir(parents=True)
        for name in ('bootstrap', 'lib/libicudata.so.67', 'lib/libicui18n.so.67', 'lib/libicuuc.so.67'):
            (self.stage / name).write_text('synthetic')
        (self.stage / 'appsettings.json').write_text(json.dumps({'Mongo': {'Database': 'synthetic'}, 'Jwt': {'Issuer': 'synthetic', 'Audience': 'synthetic'}}))
        self.output = self.root / 'pilot.zip'

    def test_builds_archive_with_executable_bootstrap(self):
        module.build(self.stage, self.output)
        with zipfile.ZipFile(self.output) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual((archive.getinfo('bootstrap').external_attr >> 16) & 0o777, 0o755)

    def test_rejects_non_synthetic_configuration(self):
        (self.stage / 'appsettings.json').write_text(json.dumps({'Mongo': {'Database': 'production'}}))
        with self.assertRaises(ValueError):
            module.build(self.stage, self.output)
        self.assertFalse(self.output.exists())

    def test_archive_does_not_depend_on_input_file_timestamps(self):
        module.build(self.stage, self.output)
        for file in self.stage.rglob('*'):
            if file.is_file():
                os.utime(file, (1700000000, 1700000000))
        second = self.root / 'second.zip'
        module.build(self.stage, second)
        self.assertEqual(self.output.read_bytes(), second.read_bytes())

    def test_refuses_existing_archive_and_output_inside_stage(self):
        self.output.write_text('preserve')
        with self.assertRaises(ValueError):
            module.build(self.stage, self.output)
        self.assertEqual(self.output.read_text(), 'preserve')
        with self.assertRaises(ValueError):
            module.build(self.stage, self.stage / 'pilot.zip')

    def test_rejects_connection_string_and_wrong_audience(self):
        for mongo, audience in (({'Database': 'synthetic', 'ConnectionString': 'mongodb://example'}, 'synthetic'),
                                ({'Database': 'synthetic'}, 'other')):
            with self.subTest(mongo=mongo, audience=audience):
                config = {'Mongo': mongo, 'Jwt': {'Issuer': 'synthetic', 'Audience': audience}}
                (self.stage / 'appsettings.json').write_text(json.dumps(config))
                with self.assertRaises(ValueError):
                    module.build(self.stage, self.output)
                self.assertFalse(self.output.exists())

    def test_rejects_additional_appsettings_file(self):
        (self.stage / 'appsettings.Production.json').write_text('{}')
        with self.assertRaises(ValueError):
            module.build(self.stage, self.output)
        self.assertFalse(self.output.exists())

    def test_rejects_symlinks(self):
        try:
            (self.stage / 'link').symlink_to(self.stage / 'bootstrap')
        except OSError as error:
            if getattr(error, 'winerror', None) == 1314:
                self.skipTest('Creating a symlink requires Windows developer mode or permission')
            raise
        with self.assertRaises(ValueError):
            module.build(self.stage, self.output)


if __name__ == '__main__':
    unittest.main()
