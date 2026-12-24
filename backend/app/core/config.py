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
    ".pdf", ".docx", ".pptx", ".java", ".txt", ".md",
    ".png", ".jpg", ".jpeg", ".webp",
}

MAX_FILE_SIZE_MB = 50

DATABASE_URL = os.getenv("DATABASE_URL")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip()  # only used by HS256 projects

OCR_PROVIDER = os.getenv("OCR_PROVIDER", "tesseract")  # tesseract | paddleocr | huggingface
HF_API_KEY = os.getenv("HF_API_KEY", "")

CHUNK_SIZE_TOKENS = 700  # upper limit; the local model's own limit is used when it is lower
CHUNK_OVERLAP_RATIO = 1 / 7  # share of each chunk that is repeated in the next one

OCR_MIN_CONFIDENCE = 0.4  # below this, flag as low-confidence rather than trust it

EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local")  # local | openai | ollama
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
EMBEDDING_DIMENSION = 384  # must match the model above and the Vector() column in schemas.py
EMBEDDING_BATCH_SIZE = 32

RERANK_MODEL_NAME = os.getenv("RERANK_MODEL_NAME", "cross-encoder/ms-marco-MiniLM-L-6-v2")
# Chunks to rerank. Search time grows with this number. In eval.tune, 10 to 60 found the same files;
# 30 leaves room for libraries much larger than the test one.
SEARCH_CANDIDATES_K = 30
SEARCH_TOP_K = 10  # how many files to return
# Results the reranker scores below this are dropped, so a search can return nothing. The reranker
# scores unrelated text close to -11, and right answers to vague descriptions often between -10 and 0.
# Chosen with eval.tune. Raise it (for example to -7) if too many unrelated files appear.
SEARCH_MIN_SCORE = float(os.getenv("SEARCH_MIN_SCORE", "-10.0"))

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")  # groq | ollama | openai
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL_NAME = os.getenv("GROQ_MODEL_NAME", "openai/gpt-oss-20b")
OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL_NAME", "llama3.1")

DRIVE_ENABLED = os.getenv("DRIVE_ENABLED", "false").lower() == "true"