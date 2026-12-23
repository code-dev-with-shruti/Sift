# Walks folders, calls registry functions

import argparse
import os
from pathlib import Path
from app.core.config import SCAN_ROOTS, EXCLUDE_DIRS, ALLOWED_EXTENSIONS, MAX_FILE_SIZE_MB
from app.services.registry import remove_missing_files, upsert_file
from app.db.schemas import init_db


def should_skip_dir(dirname: str) -> bool:
    return dirname in EXCLUDE_DIRS or dirname.startswith(".")


def crawl_paths(user_id: str, roots: list[str]) -> int:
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
                upsert_file(user_id, full_path, fname, ext, stat.st_size, stat.st_mtime)
                count += 1
    return count


def crawl(user_id: str):
    init_db()
    count = crawl_paths(user_id, SCAN_ROOTS)
    removed = remove_missing_files(user_id, SCAN_ROOTS)
    print(f"Crawl complete. {count} files processed, {removed} deleted files forgotten.")


def crawl_file(user_id: str, path: str):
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
    upsert_file(user_id, path, os.path.basename(path), ext, stat.st_size, stat.st_mtime)
    print(f"Registered: {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-id", required=True, help="Supabase user ID that will own the files")
    parser.add_argument("--file", help="register a single file instead of crawling every scan root")
    args = parser.parse_args()
    if args.file:
        crawl_file(args.user_id, args.file)
    else:
        crawl(args.user_id)
