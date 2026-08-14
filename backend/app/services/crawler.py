# Walks folders, calls registry functions 

import os
from pathlib import Path
from app.core.config import SCAN_ROOTS, EXCLUDE_DIRS, ALLOWED_EXTENSIONS, MAX_FILE_SIZE_MB
from app.services.registry import upsert_file
from app.db.schemas import init_db

def should_skip_dir(dirname: str) -> bool:
    return dirname in EXCLUDE_DIRS or dirname.startswith(".")

def crawl():
    init_db()
    count = 0
    for root in SCAN_ROOTS:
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
    print(f"Crawl complete. {count} files processed.")

if __name__ == "__main__":
    crawl()