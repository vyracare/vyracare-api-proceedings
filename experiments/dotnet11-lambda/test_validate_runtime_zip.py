import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location('validate_runtime_zip', Path(__file__).with_name('validate_runtime_zip.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

ELF = b'\x7fELF\x02\x01' + b'\x00' * 12 + b'\x3e\x00' + b'\x00' * 8
CONFIG = {'runtimeOptions': {'tfm': 'net11.0', 'includedFrameworks': [
    {'name': 'Microsoft.NETCore.App', 'version': '11.0.1'},
    {'name': 'Microsoft.AspNetCore.App', 'version': '11.0.1'}]}}


class RuntimeZipTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.package = Path(self.temp.name) / 'package.zip'
        self.files = {'bootstrap': ELF, 'App.dll': b'assembly', 'App.deps.json': b'{}',
                      'App.runtimeconfig.json': json.dumps(CONFIG).encode()}
        self.files.update({name: ELF for name in (*module.ICU, *module.RUNTIME_LIBRARIES)})

    def create(self, mode=0o755, extra=()):
        with zipfile.ZipFile(self.package, 'w') as archive:
            for name, data in [*self.files.items(), *extra]:
                info = zipfile.ZipInfo(name)
                # ZipInfo normalizes OS separators on Windows; preserve the malicious
                # name to test an archive actually containing a backslash.
                info.filename = name
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | (mode if name == 'bootstrap' else 0o644)) << 16
                archive.writestr(info, data)

    def test_accepts_structurally_valid_self_contained_zip(self):
        self.create()
        self.assertEqual(module.validate(self.package, 'App')['entries'], len(self.files))

    def test_rejects_unpatched_runtime_frameworks(self):
        for name in ('Microsoft.NETCore.App', 'Microsoft.AspNetCore.App'):
            config = json.loads(json.dumps(CONFIG))
            for framework in config['runtimeOptions']['includedFrameworks']:
                if framework['name'] == name:
                    framework['version'] = '11.0.0'
            self.files['App.runtimeconfig.json'] = json.dumps(config).encode()
            self.create()
            with self.assertRaisesRegex(ValueError, 'security baseline'):
                module.validate(self.package, 'App')

    def test_rejects_missing_runtime_or_non_executable_bootstrap(self):
        del self.files['libcoreclr.so']
        self.create()
        with self.assertRaisesRegex(ValueError, 'Missing runtime'):
            module.validate(self.package, 'App')
        self.files['libcoreclr.so'] = ELF
        self.create(mode=0o644)
        with self.assertRaisesRegex(ValueError, 'executable'):
            module.validate(self.package, 'App')

    def test_rejects_missing_application_artifacts(self):
        for name in ('App.dll', 'App.deps.json'):
            with self.subTest(name=name):
                data = self.files.pop(name)
                self.create()
                with self.assertRaisesRegex(ValueError, 'Missing runtime file'):
                    module.validate(self.package, 'App')
                self.files[name] = data

    def test_rejects_wrong_architecture_and_framework(self):
        self.files['bootstrap'] = b'not an ELF'
        self.create()
        with self.assertRaisesRegex(ValueError, 'ELF'):
            module.validate(self.package, 'App')
        self.files['bootstrap'] = ELF
        self.files['App.runtimeconfig.json'] = b'{"runtimeOptions":{"tfm":"net10.0"}}'
        self.create()
        with self.assertRaisesRegex(ValueError, 'self-contained'):
            module.validate(self.package, 'App')

    def test_rejects_unsafe_or_duplicate_paths(self):
        for name in ('../outside', '/absolute', 'a\\b', 'a//b', 'C:/file', 'bootstrap'):
            with self.subTest(name=name):
                with self.assertWarns(UserWarning) if name == 'bootstrap' else _no_warning():
                    self.create(extra=[(name, b'x')])
                with self.assertRaises(ValueError):
                    module.validate(self.package, 'App')

    def test_rejects_invalid_assembly_name(self):
        self.create()
        with self.assertRaisesRegex(ValueError, 'assembly'):
            module.validate(self.package, '../App')

    def test_rejects_symlink_and_duplicate_framework(self):
        self.create()
        with zipfile.ZipFile(self.package, 'a') as archive:
            info = zipfile.ZipInfo('link')
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, 'target')
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            module.validate(self.package, 'App')
        bad = json.loads(json.dumps(CONFIG))
        bad['runtimeOptions']['includedFrameworks'].append({'name': 'Microsoft.NETCore.App', 'version': '11.0.1'})
        self.files['App.runtimeconfig.json'] = json.dumps(bad).encode()
        self.create()
        with self.assertRaisesRegex(ValueError, 'framework'):
            module.validate(self.package, 'App')


class _no_warning:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False
