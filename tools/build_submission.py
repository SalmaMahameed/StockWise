"""Package the current committed source, never local retail/account databases."""
from __future__ import annotations
import argparse
import datetime as dt
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile


def git(root: Path, *args: str) -> str:
    result = subprocess.run(['git', '-C', str(root), *args], check=True,
                            capture_output=True, text=True, encoding='utf-8')
    return result.stdout.strip()


def build(root: Path, output: Path | None = None) -> Path:
    root = root.resolve()
    if git(root, 'status', '--porcelain', '--untracked-files=no'):
        raise ValueError('Tracked files have local edits. Review and commit them before packaging; do not discard your work.')
    commit = git(root, 'rev-parse', 'HEAD')
    paths = [name for name in git(root, 'ls-tree', '-r', '-z', '--name-only', 'HEAD').split('\0') if name]
    blocked = []
    for name in paths:
        p = Path(name)
        if (p.name.startswith('.env') and p.name != '.env.example') or p.suffix.lower() in {
                '.db', '.sqlite', '.sqlite3', '.pem', '.key', '.docx', '.pdf', '.pptx', '.zip'} \
                or (p.parts[:2] == ('data', 'raw') and name != 'data/raw/README.md') \
                or any(part in {'.venv', 'venv', '__pycache__', 'models', 'outputs', 'reports'} for part in p.parts):
            blocked.append(name)
    if blocked:
        raise ValueError('Refusing to package tracked private/generated files: ' + ', '.join(blocked))
    output = (output or root / 'reports' / f'StockWise_Semester_A_Source_{commit[:7]}.zip').resolve()
    if output.exists():
        raise ValueError(f'Output already exists: {output.name}. Preserve it or choose a new --output path.')
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(suffix='.zip', dir=output.parent, delete=False) as f:
            temporary = Path(f.name)
        subprocess.run(['git', '-C', str(root), 'archive', '--format=zip', '--prefix=StockWise/',
                        f'--output={temporary}', commit], check=True, capture_output=True)
        metadata = {'commit': commit, 'created_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
                    'scope': 'Committed source only; no account database, data package or academic documents',
                    'data_included': False, 'accounts_included': False,
                    'test_execution_implied': False}
        with zipfile.ZipFile(temporary, 'a', compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('StockWise/SOURCE_SNAPSHOT.json', json.dumps(metadata, indent=2) + '\n')
        temporary.replace(output)
        return output
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        destination = build(Path(__file__).resolve().parents[1], args.output)
        print(f'Source archive created: {destination}')
        print('Share the approved data package and Hebrew submission documents separately.')
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'Packaging stopped: {error}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
