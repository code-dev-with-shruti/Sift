from functools import lru_cache

import tiktoken
from app.core.config import CHUNK_SIZE_TOKENS, CHUNK_OVERLAP_TOKENS


@lru_cache(maxsize=1)
def get_encoding() -> tiktoken.Encoding:
    # The first call downloads the vocabulary, so don't do it at import time.
    return tiktoken.get_encoding("cl100k_base")


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE_TOKENS, overlap: int = CHUNK_OVERLAP_TOKENS) -> list[str]:
    if not text:
        return []

    encoding = get_encoding()
    tokens = encoding.encode(text)
    chunks = []
    start = 0

    while start < len(tokens):
        end = start + chunk_size
        chunk_tokens = tokens[start:end]
        chunk_text_piece = encoding.decode(chunk_tokens)
        chunks.append(chunk_text_piece.strip())

        if end >= len(tokens):
            break
        start = end - overlap  # move forward, keeping overlap for context continuity

    return [c for c in chunks if c]