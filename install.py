"""Local Light Mode entry point for a new workspace or a side-by-side preview."""
import argparse
import hashlib
import os
import runpy
import shutil
import stat
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
UPGRADE_SHA256 = "ff29d68a001a80a8d756bf0b3189d64ea69385e9726dd41e5065b7425f9616d2"
SETUP_SHA256 = "d58a75c53d792f7bf73e445165c2d880861a86f26515ed01f6afb49becbb84f1"
MANIFEST_SHA256 = "184e9a32048d64299b9cf4bfaeb69acc5f4e374331d38b1621045be3560b7d29"
PRIOR_MANIFEST_SHA256 = "b996e2dfa5369c998e1d3f973ebcf649f85795ef3d2b4829f6f4159028eb161b"


def verify_digest(path, expected):
    if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Package integrity check failed for {path.name}. Extract a fresh verified ZIP.")


def verify_fresh(root, manifest_hash):
    if root.is_symlink():
        raise ValueError("The fresh dashboard folder cannot be a symbolic link.")
    verify_digest(root / "setup.py", SETUP_SHA256)
    verify_digest(root / "SHA256SUMS.txt", manifest_hash)
    runpy.run_path(str(root / "setup.py"))["verify"]()


def check_backup_space(archive, old, target):
    # Use the same source selection and overlap checks as the actual backup.
    sys.path.insert(0, str(archive))
    try:
        import app
        import guarded_install
        import legacy111
        old = app.safe_path(old)
        target = app.safe_path(target)
        if target.exists():
            raise ValueError("The preview destination already exists. Use reopen for a verified installation.")
        legacy111.validate(old)
        sources = [old, *legacy111.source_roots(old)]
        for source in sources:
            guarded_install.disjoint(source, target)
    finally:
        sys.path.pop(0)
    size = 0
    def fail(error):
        raise error
    for source in sources:
        for directory, _, names in os.walk(source, onerror=fail, followlinks=False):
            for name in names:
                info = (Path(directory) / name).lstat()
                if stat.S_ISREG(info.st_mode):
                    size += info.st_size
    # Verification rehearses recovery on the same volume while the backup exists.
    minimum = 2 * size
    if shutil.disk_usage(target.parent).free < minimum:
        raise ValueError(f"Insufficient disk space for the backup and recovery check (at least {minimum:,} bytes required).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("new", "upgrade", "reopen", "restore", "rollback"))
    parser.add_argument("--old", type=Path)
    parser.add_argument("--from-preview", type=Path, help="reuse a separate preview.3 fresh installation")
    parser.add_argument("--origin")
    parser.add_argument("--root", type=Path, help="separate upgrade preview directory")
    parser.add_argument("--restore-to", type=Path)
    parser.add_argument("--no-open", action="store_true")
    opt = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Install Python 3.11 or later first.")
    if opt.mode != "upgrade" and (opt.old or opt.origin):
        parser.error("--old and --origin apply to an upgrade only")
    if opt.from_preview and opt.mode != "new":
        parser.error("--from-preview applies to a fresh Light installation only.")
    if bool(opt.restore_to) != (opt.mode == "restore"):
        parser.error("Only restore takes --restore-to and requires a new destination")
    if opt.mode == "new":
        if opt.root:
            parser.error("For a new installation, extract this ZIP to a new folder and run it there.")
        target = BASE / "fresh"
        try:
            verify_fresh(target, MANIFEST_SHA256)
            launch = runpy.run_path(str(target / "fresh_session.py"))["fresh"]
            if opt.from_preview:
                previous = opt.from_preview.expanduser().absolute() / "fresh"
                verify_fresh(previous, PRIOR_MANIFEST_SHA256)
                if not (previous.parent / ".light-session.json").is_file():
                    raise ValueError("Choose the previous Light folder that has been launched before.")
                launch(previous, opt.no_open, index=(target / "index.html").read_bytes())
            else:
                launch(target, opt.no_open)
        except (OSError, ValueError, KeyError) as error:
            parser.exit(1, f"Light could not open: {error}\n")
        return
    else:
        if sys.platform not in ("darwin", "linux"):
            parser.error("Existing-install backup and restore in this preview require macOS or Linux. Your installation has not been opened.")
        root = opt.root or Path.home() / "AI OS Light Workspace"
        archive = BASE / "Light.pyz"
        try:
            verify_digest(archive, UPGRADE_SHA256)
        except (OSError, ValueError) as error:
            parser.exit(1, f"Light could not open: {error}\n")
        if opt.mode == "upgrade" and not (opt.old and opt.origin):
            parser.error("Choose the existing 1.1.1 folder and provide its exact old browser address.")
        if opt.mode == "upgrade":
            try:
                check_backup_space(archive, opt.old, root)
            except (OSError, ValueError) as error:
                parser.exit(1, f"Light could not prepare the backup: {error}\n")
        if opt.mode in ("reopen", "rollback", "restore") and not (root / "preview.json").is_file():
            parser.error("No installed preview was found at this location.")
        command = [str(archive), "--root", str(root)]
        if opt.mode == "rollback":
            command.append("--rollback")
        if opt.old:
            command.extend(["--old", str(opt.old), "--origin", opt.origin])
        if opt.restore_to:
            command.extend(["--restore-to", str(opt.restore_to)])
    if opt.no_open:
        command.append("--no-open")
    os.execv(sys.executable, [sys.executable, "-I", "-B", "-u", *command])

if __name__ == "__main__":
    main()
