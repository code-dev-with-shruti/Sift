# Role: Scan roots, excludes, allowed extensions, Database_url

import os
from dotenv import load_dotenv

load_dotenv()

SCAN_ROOTS = [
    os.path.expanduser("~/Documents"),
    os.path.expanduser("~/Downloads"),
    os.path.expanduser("~/Desktop"),
    os.path.expanduser("~/Pictures"),
]

EXCLUDE_DIRS = {
    "node_modules", ".git", "__pycache__", "venv", ".venv",
    ".cache", "AppData", "Library", "$RECYCLE.BIN"
}

ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".txt", ".md",
    ".png", ".jpg", ".jpeg", ".webp",
}

MAX_FILE_SIZE_MB = 50

DATABASE_URL = os.getenv("DATABASE_URL")