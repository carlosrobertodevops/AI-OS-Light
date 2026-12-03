"""Verify this extracted package, then launch its included local dashboard."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent


def verify() -> int:
    manifest = BASE / 'SHA256SUMS.txt'
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError('SHA256SUMS.txt is missing or linked')
    expected = {}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        digest, separator, name = line.partition('  ')
        if (separator != '  ' or len(digest) != 64 or
                any(c not in '0123456789abcdef' for c in digest) or
                not name or name in expected):
            raise ValueError('Invalid checksum entry')
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts or '\\' in name:
            raise ValueError('Unsafe checksum path')
        expected[name] = digest
    actual = {}
    for path in BASE.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'Linked package item: {path.relative_to(BASE)}')
        relative = path.relative_to(BASE)
        if path.is_file() and (path.name == '.DS_Store' or
                               (path.parent.name == '__pycache__' and path.suffix == '.pyc')):
            continue
        if path.is_file() and path != manifest and relative.parts[:2] != ('data', 'user'):
            # Imported user data is generated after distribution and is never in the manifest.
            actual[relative.as_posix()] = path
    if set(expected) != set(actual):
        missing = set(expected) - set(actual)
        extra = set(actual) - set(expected)
        raise ValueError(f'Package file list changed (missing {len(missing)}, extra {len(extra)})')
    for name, digest in expected.items():
        if hashlib.sha256(actual[name].read_bytes()).hexdigest() != digest:
            raise ValueError(f'Checksum mismatch: {name}')
    return len(expected)


def main() -> None:
    parser = argparse.ArgumentParser(description='Verify and launch the included dashboard locally.')
    parser.add_argument('--check-only', action='store_true', help='Verify the package without starting a server')
    parser.add_argument('--workspace', type=Path, help='Explicitly choose a folder of your own .md/.txt files to index')
    parser.add_argument('--user', action='store_true', help='Launch an already imported workspace')
    parser.add_argument('--name', help='Optional local dashboard title, for example Alex OS')
    parser.add_argument('--no-open', action='store_true', help='Print the local URL without opening a browser')
    args = parser.parse_args()
    if args.check_only and (args.workspace or args.user or args.no_open or args.name):
        parser.error('--check-only cannot be combined with launch options')
    if sys.version_info < (3, 11):
        parser.error('Python 3.11 or newer is required')
    try:
        count = verify()
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, f'Package verification failed: {error}\n')
    print(f'Package verified: {count} files. Python {sys.version.split()[0]}.', flush=True)
    if args.check_only:
        return
    if args.name is not None:
        name = args.name.strip()
        if not name or len(name) > 40 or any(ord(c) < 32 or ord(c) == 127 for c in name):
            parser.error('--name must be 1 to 40 printable characters')
        user_dir = BASE / 'data' / 'user'
        brand_file = user_dir / 'branding.json'
        if user_dir.is_symlink() or brand_file.is_symlink():
            parser.error('Refusing a linked branding path')
        user_dir.mkdir(parents=True, exist_ok=True)
        brand_file.write_text(json.dumps({'name':name}, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f'Saved local dashboard name: {name}', flush=True)
    if args.workspace:
        workspace = args.workspace.expanduser().resolve()
        if not workspace.is_dir():
            parser.error('--workspace must name an existing folder')
        result = subprocess.run([sys.executable, str(BASE / 'import_files.py'), str(workspace)], cwd=BASE)
        if result.returncode:
            parser.exit(result.returncode, 'Import failed; dashboard not started.\n')
    elif args.user and not (BASE / 'data' / 'user' / 'brain.json').is_file():
        parser.error('No imported workspace found; pass --workspace with your chosen folder')
    command = [sys.executable, str(BASE / 'server.py')]
    if args.workspace or args.user:
        command.append('--user')
    if args.no_open:
        command.append('--no-open')
    try:
        raise SystemExit(subprocess.call(command, cwd=BASE))
    except KeyboardInterrupt:
        return


if __name__ == '__main__':
    main()
