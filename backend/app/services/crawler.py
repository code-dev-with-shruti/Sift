# Walks folders, calls registry functions

import os
import sys
from pathlib import Path
from app.core.config import SCAN_ROOTS, EXCLUDE_DIRS, ALLOWED_EXTENSIONS, MAX_FILE_SIZE_MB
from app.services.registry import remove_missing_files, upsert_file
from app.db.schemas import init_db


def should_skip_dir(dirname: str) -> bool:
    return dirname in EXCLUDE_DIRS or dirname.startswith(".")


def crawl_paths(roots: list[str]) -> int:
    init_db()
    count = 0
    for root in roots:
        if not os.path.exists(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not should_skip_dir(d)]
            for fname in filenames:
                ext = Path(fname).suffix.lower()
                if ext not in ALLOWED_EXTENSIONS:
                    continue
                full_path = os.path.join(dirpath, fname)
                try:
                    stat = os.stat(full_path)
                except (PermissionError, FileNotFoundError):
                    continue
                if stat.st_size > MAX_FILE_SIZE_MB * 1024 * 1024:
                    continue
                upsert_file(full_path, fname, ext, stat.st_size, stat.st_mtime)
                count += 1
    return count


def crawl():
    count = crawl_paths(SCAN_ROOTS)
    removed = remove_missing_files(SCAN_ROOTS)
    print(f"Crawl complete. {count} files processed, {removed} deleted files forgotten.")


def crawl_file(path: str):
    init_db()
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        print(f"Not a file: {path}")
        return
    ext = Path(path).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        print(f"Extension {ext or '(none)'} is not allowed")
        return
    stat = os.stat(path)
    if stat.st_size > MAX_FILE_SIZE_MB * 1024 * 1024:
        print("File is over the size limit")
        return
    upsert_file(path, os.path.basename(path), ext, stat.st_size, stat.st_mtime)
    print(f"Registered: {path}")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--file": # To check the test file so, would be registering a single file instead of crawling the whole directory
        crawl_file(sys.argv[2])
    else:
        crawl()