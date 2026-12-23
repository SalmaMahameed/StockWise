"""Install verified local demo data without replacing StockWise source code.

Run: python prepare_demo.py --start
The original shared ZIP must already be on your computer. No network download,
model training, package installation, or Git upload is performed by this script.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parent
PACKAGE_PATTERN = "StockWise_Semester_A_Full_Package*.zip"
PACKAGE_SHA256 = "29c7221bc3bce7f4ca19da5177e9c147b96f6d45a514ee2dead6b234dad637ef"
ARCHIVE_PREFIX = "StockWise_Semester_A/"
CHUNK_SIZE = 1024 * 1024
REQUIRED_FILES = frozenset({
    "data/raw/train_sales_until_2026_08_31.csv",
    "data/raw/student_inventory_history.csv",
    "data/raw/products.csv", "data/raw/stores.csv", "data/raw/suppliers.csv",
    "data/raw/calendar.csv", "data/raw/promotions.csv",
    "data/raw/student_purchase_orders_history.csv",
    "data/raw/student_purchase_order_lines_history.csv",
    "data/raw/student_inventory_movements_history.csv",
    "data/raw/holdout_prediction_template.csv",
    "database/stockwise.db",
    "outputs/recommendations.csv", "outputs/holdout_predictions.csv",
    "reports/validation_metrics.csv", "reports/data_quality.csv",
    "reports/simulation_results.csv", "reports/eda_insights.json",
    "reports/model_selection.json",
})


def sha256(path: Path) -> str:
    """Hash a file without loading the entire file into memory."""
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            result.update(chunk)
    return result.hexdigest()


def selected_path(name: str) -> str | None:
    """Accept only the four requested data/output locations."""
    if not name.startswith(ARCHIVE_PREFIX) or name.endswith("/"):
        return None
    relative = name[len(ARCHIVE_PREFIX):]
    parts = PurePosixPath(relative).parts
    if (not parts or relative.startswith("/") or "\\" in relative
            or ":" in relative or any(p in (".", "..") for p in parts)):
        raise ValueError("Unsafe path in the package; nothing was installed.")
    if relative == "database/stockwise.db":
        return relative
    if relative.startswith(("data/raw/", "outputs/", "reports/")):
        if PurePosixPath(relative).suffix.lower() not in {
            ".csv", ".json", ".md", ".txt", ".xml", ".png"
        }:
            raise ValueError(f"Unexpected data file type: {relative}")
        return relative
    return None


def safe_target(root: Path, relative: str) -> Path:
    """Refuse symbolic links and paths outside the project."""
    target = root.joinpath(*PurePosixPath(relative).parts)
    current = root
    for part in PurePosixPath(relative).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Refusing a symbolic-link destination: {relative}")
    if not target.resolve().is_relative_to(root):
        raise ValueError(f"Destination is outside the project: {relative}")
    return target


def install_demo(package: Path, root: Path, *,
                 expected_sha256: str = PACKAGE_SHA256) -> tuple[int, int]:
    """Stage and verify first; never overwrite different existing files.

    Returns (installed files, identical files kept). On a copy error, removes
    only files created by this call; existing user files are not removed.
    """
    package, root = package.resolve(), root.resolve()
    if not package.is_file():
        raise ValueError(f"Package was not found: {package}")
    if not root.is_dir():
        raise ValueError("The project directory does not exist.")
    with package.open("rb") as package_stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: package_stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
        if digest.hexdigest() != expected_sha256:
            raise ValueError(
                "This is not the verified demo package. Use the original "
                "StockWise_Semester_A_Full_Package.zip shared with the project. "
                "Nothing was installed."
            )
        package_stream.seek(0)
        with ZipFile(package_stream) as archive, tempfile.TemporaryDirectory(
                prefix="stockwise_demo_") as temporary:
            stage = Path(temporary)
            paths: list[str] = []
            seen: set[str] = set()
            for info in archive.infolist():
                relative = selected_path(info.filename)
                if relative is None:
                    continue
                if stat.S_ISLNK(info.external_attr >> 16):
                    raise ValueError(f"Symbolic link in package: {relative}")
                if relative.casefold() in seen:
                    raise ValueError(f"Duplicate package path: {relative}")
                seen.add(relative.casefold())
                destination = stage / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, destination.open("xb") as out:
                    shutil.copyfileobj(source, out, CHUNK_SIZE)
                paths.append(relative)
            missing = REQUIRED_FILES.difference(paths)
            if missing:
                raise ValueError("Incomplete demo package: " + ", ".join(sorted(missing)))

            pending: list[str] = []
            identical = 0
            conflicts: list[str] = []
            for relative in paths:
                target = safe_target(root, relative)
                if target.exists():
                    if target.is_file() and sha256(target) == sha256(stage / relative):
                        identical += 1
                    else:
                        conflicts.append(relative)
                else:
                    pending.append(relative)
            if conflicts:
                raise ValueError(
                    "Existing files differ; nothing was changed. Keep your current "
                    "results, or use a separate clean checkout for the demo. Conflicts:\n"
                    + "\n".join(conflicts)
                )

            created: list[Path] = []
            try:
                for relative in pending:
                    target = safe_target(root, relative)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    # Exclusive creation also protects files appearing after preflight.
                    with target.open("xb") as out:
                        created.append(target)
                        with (stage / relative).open("rb") as source:
                            shutil.copyfileobj(source, out, CHUNK_SIZE)
            except BaseException:
                for target in reversed(created):
                    target.unlink(missing_ok=True)
                raise
    return len(pending), identical


def find_package(root: Path) -> Path | None:
    """Look only for StockWise packages in the project and common download paths."""
    directories = [root, root.parent, Path.cwd(), Path.home() / "Downloads",
                   Path.home() / "Desktop"]
    found: dict[Path, float] = {}
    for directory in directories:
        try:
            for candidate in directory.glob(PACKAGE_PATTERN):
                if candidate.is_file():
                    found[candidate.resolve()] = candidate.stat().st_mtime
        except OSError:
            continue
    for candidate in sorted(found, key=found.get, reverse=True):
        try:
            if sha256(candidate) == PACKAGE_SHA256:
                return candidate
        except OSError:
            continue
    return None


def choose_package() -> Path | None:
    """Offer a local file picker when the browser uses another download folder."""
    window = None
    try:
        import tkinter as tk
        from tkinter import filedialog
        window = tk.Tk()
        window.withdraw()
        filename = filedialog.askopenfilename(
            title="Select StockWise_Semester_A_Full_Package.zip",
            filetypes=[("ZIP archives", "*.zip")],
        )
        return Path(filename) if filename else None
    except (ImportError, RuntimeError, OSError) as exc:
        print(f"File picker is unavailable: {exc}")
        return None
    except Exception as exc:
        # Tk may be installed without a graphical display.
        print(f"File picker is unavailable: {exc}")
        return None
    finally:
        if window is not None:
            window.destroy()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, help="Path to the original shared ZIP")
    parser.add_argument("--start", action="store_true", help="Start the dashboard after setup")
    parser.add_argument("--no-dialog", action="store_true", help="Do not open a file picker")
    args = parser.parse_args()
    if not (ROOT / "run_dashboard.py").is_file():
        print("Run this script from a StockWise checkout containing run_dashboard.py.", file=sys.stderr)
        return 1
    package = args.package or find_package(ROOT)
    if package is None and not args.no_dialog:
        package = choose_package()
    if package is None:
        print(
            "Download the original StockWise_Semester_A_Full_Package.zip from the "
            "project conversation (no extraction needed), then run this command again.\n"
            'Or run: python prepare_demo.py --package "C:\\path\\to\\package.zip"',
            file=sys.stderr,
        )
        return 1
    try:
        print(f"Checking package: {package.name}", flush=True)
        installed, identical = install_demo(package, ROOT)
    except (OSError, ValueError, BadZipFile) as exc:
        print(f"Setup failed: {exc}", file=sys.stderr)
        return 1
    print(f"Demo ready: {installed} files installed; {identical} identical files kept.")
    print("Source code and academic documents were not changed. No models were trained.")
    print("The files remain local and are excluded from Git by .gitignore.")
    if not args.start:
        print("Next: python -m pip install -r requirements_demo.txt")
        print("Then: python run_dashboard.py")
        return 0
    if importlib.util.find_spec("pandas") is None:
        print(
            "Data setup is complete. Install the demo dependency in this environment:\n"
            f'"{sys.executable}" -m pip install -r requirements_demo.txt\n'
            "Then run prepare_demo.py --start again.", file=sys.stderr,
        )
        return 1
    try:
        return subprocess.call([sys.executable, str(ROOT / "run_dashboard.py")], cwd=ROOT)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
