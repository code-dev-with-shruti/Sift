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

OCR_PROVIDER = os.getenv("OCR_PROVIDER", "tesseract")  # tesseract | paddleocr | huggingface
HF_API_KEY = os.getenv("HF_API_KEY", "")

CHUNK_SIZE_TOKENS = 700
CHUNK_OVERLAP_TOKENS = 100

OCR_MIN_CONFIDENCE = 0.4  # below this, flag as low-confidence rather than trust it

EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local")  # local | openai | ollama
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
EMBEDDING_DIMENSION = 384  # must match the model above and the Vector() column in schemas.py
EMBEDDING_BATCH_SIZE = 32