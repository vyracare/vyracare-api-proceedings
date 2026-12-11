#!/usr/bin/env python3
"""Validate structural requirements of an experimental .NET 11 Lambda ZIP.

This is not a security scan, signature check, or proof that the package runs.
"""
import json
from pathlib import PurePosixPath
import re
import stat
import sys
import zipfile

MAX_BYTES = 250 * 1024 * 1024
MAX_ENTRIES = 10000
ICU = ('lib/libicudata.so.67', 'lib/libicui18n.so.67', 'lib/libicuuc.so.67')
RUNTIME_LIBRARIES = ('libcoreclr.so', 'libhostfxr.so', 'libhostpolicy.so')


def _check_elf(archive, name):
    with archive.open(name) as item:
        header = item.read(20)
    # ELF64, little endian, x86-64. This does not validate the complete binary.
    if len(header) < 20 or header[:6] != b'\x7fELF\x02\x01' or header[18:20] != b'\x3e\x00':
        raise ValueError(f'Not a Linux x86-64 ELF: {name}')


def validate(package, assembly):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', assembly or '') or '..' in assembly:
        raise ValueError('Invalid assembly name')
    with zipfile.ZipFile(package) as archive:
        entries = archive.infolist()
        names = [item.filename for item in entries]
        if not entries or len(entries) > MAX_ENTRIES or len(names) != len(set(names)):
            raise ValueError('Invalid or duplicate ZIP entries')
        if sum(item.file_size for item in entries) > MAX_BYTES:
            raise ValueError('ZIP exceeds the uncompressed size limit')
        for item in entries:
            name = item.filename
            path = PurePosixPath(name)
            mode = item.external_attr >> 16
            if (item.is_dir() or '\\' in item.orig_filename or path.is_absolute() or
                    ':' in name or any(part in ('', '.', '..') for part in name.split('/')) or
                    stat.S_ISLNK(mode) or item.flag_bits & 1):
                raise ValueError('Unsafe ZIP entry')
        required = ('bootstrap', f'{assembly}.dll', f'{assembly}.deps.json',
                    f'{assembly}.runtimeconfig.json', *ICU, *RUNTIME_LIBRARIES)
        if any(name not in names for name in required):
            raise ValueError('Missing runtime file')
        bootstrap = archive.getinfo('bootstrap')
        if bootstrap.create_system != 3 or not (bootstrap.external_attr >> 16) & 0o100:
            raise ValueError('Bootstrap must be executable on Linux')
        config_entry = archive.getinfo(f'{assembly}.runtimeconfig.json')
        if config_entry.file_size > 1024 * 1024:
            raise ValueError('Runtime configuration is too large')
        options = json.loads(archive.read(config_entry)).get('runtimeOptions', {})
        frameworks = options.get('includedFrameworks', [])
        if options.get('tfm') != 'net11.0' or not isinstance(frameworks, list):
            raise ValueError('Expected self-contained .NET 11 runtime')
        for name in ('Microsoft.NETCore.App', 'Microsoft.AspNetCore.App'):
            matches = [item.get('version') for item in frameworks if isinstance(item, dict) and item.get('name') == name]
            if len(matches) != 1 or not isinstance(matches[0], str) or not re.fullmatch(r'11\.\d+\.\d+', matches[0]):
                raise ValueError('Missing or invalid self-contained .NET 11 frameworks')
            if tuple(map(int, matches[0].split('.'))) < (11, 0, 1):
                raise ValueError('Self-contained .NET runtime is below the security baseline 11.0.1')
        for name in ('bootstrap', *ICU, *RUNTIME_LIBRARIES):
            _check_elf(archive, name)
        if archive.testzip() is not None:
            raise ValueError('ZIP integrity check failed')
    return {'entries': len(entries), 'uncompressedBytes': sum(item.file_size for item in entries)}


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: validate_runtime_zip.py ZIP ASSEMBLY')
    try:
        print(json.dumps(validate(sys.argv[1], sys.argv[2])))
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        raise SystemExit(str(error)) from error
