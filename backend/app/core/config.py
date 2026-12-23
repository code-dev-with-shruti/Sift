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

CHUNK_SIZE_TOKENS = 700
CHUNK_OVERLAP_TOKENS = 100

OCR_MIN_CONFIDENCE = 0.4  # below this, flag as low-confidence rather than trust it

EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local")  # local | openai | ollama
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
EMBEDDING_DIMENSION = 384  # must match the model above and the Vector() column in schemas.py
EMBEDDING_BATCH_SIZE = 32

RERANK_MODEL_NAME = os.getenv("RERANK_MODEL_NAME", "cross-encoder/ms-marco-MiniLM-L-6-v2")
SEARCH_CANDIDATES_K = 30 # how many candidates to retrieve before reranking with the cross-encoder
SEARCH_TOP_K = 10  # how many top results to return from the vector search before reranking
# Results the reranker scores below this are dropped, so a search can return nothing.
# Lower it (for example to -3) if good matches go missing; raise it if poor ones appear.
SEARCH_MIN_SCORE = float(os.getenv("SEARCH_MIN_SCORE", "0.0"))

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")  # groq | ollama | openai
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL_NAME = os.getenv("GROQ_MODEL_NAME", "openai/gpt-oss-20b")
OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL_NAME", "llama3.1")

DRIVE_ENABLED = os.getenv("DRIVE_ENABLED", "false").lower() == "true"