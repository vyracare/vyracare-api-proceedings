#!/usr/bin/env python3
"""Check the packaged ICU files against the pilot image and record RPM metadata."""
import json
from pathlib import Path
import re
import sys

LIBRARIES = ('libicudata.so.67', 'libicui18n.so.67', 'libicuuc.so.67')


def evidence(inventory, rpm_line, checksum_lines):
    fields = rpm_line.strip().split('|')
    if len(fields) != 6 or fields[:4] != ['libicu', '67.1', '7.amzn2023.0.4', 'x86_64']:
        raise ValueError('Unexpected ICU RPM metadata')
    if not fields[4] or not fields[5]:
        raise ValueError('Incomplete ICU RPM metadata')
    expected = {}
    for line in checksum_lines.splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})  /usr/lib64/(libicu(?:data|i18n|uc)\.so\.67)', line)
        if not match or match.group(2) in expected:
            raise ValueError('Unexpected ICU checksum entry')
        expected[match.group(2)] = match.group(1)
    if set(expected) != set(LIBRARIES):
        raise ValueError('Incomplete ICU checksums')
    entries = inventory['files']
    actual = {item['path']: item['sha256'] for item in entries}
    if len(actual) != len(entries):
        raise ValueError('Duplicate inventory entries')
    for library in LIBRARIES:
        if actual.get('lib/' + library) != expected[library]:
            raise ValueError('ICU ZIP content does not match pilot image')
    return {
        'format': 'vyracare-pilot-icu-evidence-v1',
        'archiveSha256': inventory['archiveSha256'],
        'rpm': dict(zip(('name', 'version', 'release', 'architecture', 'sourceRpm', 'licenseMetadata'), fields)),
        'libraries': [{'path': 'lib/' + name, 'sha256': expected[name]} for name in LIBRARIES],
    }


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('Usage: icu_evidence.py INVENTORY RPM CHECKSUMS OUTPUT')
    inventory_path, rpm_path, checksums_path, output_path = map(Path, sys.argv[1:])
    result = evidence(json.loads(inventory_path.read_text(encoding='utf-8')),
                      rpm_path.read_text(encoding='utf-8'), checksums_path.read_text(encoding='utf-8'))
    with output_path.open('x', encoding='utf-8') as output:
        json.dump(result, output, indent=2)
        output.write('\n')
