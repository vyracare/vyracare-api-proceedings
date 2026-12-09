#!/usr/bin/env python3
"""Generate or verify a hash inventory for an experimental Lambda ZIP."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile


def inventory(package):
    package = Path(package)
    with zipfile.ZipFile(package) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)):
            raise ValueError('Archive has duplicate entry names')
        components = []
        for entry in sorted(entries, key=lambda item: item.filename):
            if entry.is_dir():
                raise ValueError('Unexpected directory entry')
            digest = hashlib.sha256()
            with archive.open(entry) as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b''):
                    digest.update(chunk)
            components.append({'path': entry.filename, 'size': entry.file_size, 'sha256': digest.hexdigest()})
    digest = hashlib.sha256()
    with package.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return {'format': 'vyracare-pilot-zip-sha256-v1', 'archiveSha256': digest.hexdigest(), 'files': components}


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] not in ('create', 'verify', 'compare'):
        raise SystemExit('Usage: package_manifest.py create|verify ZIP MANIFEST | compare ZIP ZIP')
    mode, package, manifest = sys.argv[1:]
    current = inventory(package)
    if mode == 'create':
        with open(manifest, 'x', encoding='utf-8') as output:
            json.dump(current, output, indent=2, ensure_ascii=False)
            output.write('\n')
    elif mode == 'verify':
        with open(manifest, encoding='utf-8') as source:
            expected = json.load(source)
        if current != expected:
            raise SystemExit('Package inventory verification failed')
        print('Package inventory verified')
    else:
        if current['files'] != inventory(manifest)['files']:
            raise SystemExit('Package contents differ')
        print('Package contents match')
