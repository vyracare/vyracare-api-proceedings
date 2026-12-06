#!/usr/bin/env python3
"""Create a synthetic-only ZIP for the isolated .NET 11 Lambda experiment."""
import json
import os
from pathlib import Path
import stat
import sys
import zipfile


def build(stage: Path, output: Path) -> None:
    stage = stage.resolve(strict=True)
    output = output.resolve()
    if output.exists() or output.suffix != '.zip' or stage == output or stage in output.parents:
        raise ValueError('Output must be a new ZIP outside the input directory')
    for item in ('bootstrap', 'lib/libicudata.so.67', 'lib/libicui18n.so.67', 'lib/libicuuc.so.67'):
        if not (stage / item).is_file():
            raise ValueError(f'Missing {item}')
    config = json.loads((stage / 'appsettings.json').read_text(encoding='utf-8-sig'))
    if (config.get('Mongo', {}).get('Database') != 'synthetic'
            or config.get('Jwt', {}).get('Issuer') != 'synthetic'
            or config.get('Jwt', {}).get('Audience') != 'synthetic'
            or 'Parameters' in config or 'Secrets' in config
            or 'Key' in config.get('Jwt', {}) or 'ConnectionString' in config.get('Mongo', {})):
        raise ValueError('Only synthetic configuration without credentials is permitted')
    files = []
    for root, dirs, names in os.walk(stage, followlinks=False):
        for name in dirs + names:
            if (Path(root) / name).is_symlink():
                raise ValueError('Symlinks are not permitted')
        for name in names:
            file = Path(root) / name
            relative = file.relative_to(stage).as_posix()
            if name != 'appsettings.json' and name.startswith('appsettings.') and name.endswith('.json'):
                raise ValueError('Additional appsettings files are not permitted')
            if relative != 'Dockerfile.zip-pilot':
                files.append((file, relative))
    if sum(file.stat().st_size for file, _ in files) > 250 * 1024 * 1024:
        raise ValueError('Package exceeds the Lambda uncompressed size limit')
    created = False
    try:
        with zipfile.ZipFile(output, mode='x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            created = True
            for file, relative in sorted(files, key=lambda item: item[1]):
                # ZIP timestamps must not depend on the build machine's filesystem.
                info = zipfile.ZipInfo(relative, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | (0o755 if relative == 'bootstrap' else 0o644)) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    except Exception:
        if created:
            output.unlink(missing_ok=True)
        raise


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: make-zip.py STAGE NEW_ZIP')
    try:
        build(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
