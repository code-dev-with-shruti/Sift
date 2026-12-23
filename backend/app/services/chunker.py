from app.core.config import CHUNK_OVERLAP_RATIO
from app.services.embedder import get_embedding_provider


def _is_between_words(before: str, after: str) -> bool:
    return before.isspace() or after.isspace()


def _is_at_punctuation(before: str, after: str) -> bool:
    return not (before.isalnum() and after.isalnum())


def _move_back_to_boundary(text: str, spans: list[tuple[int, int]], index: int, lowest: int) -> int:
    """Move index back to a token that doesn't split a word, if there is one after lowest."""
    for is_boundary in (_is_between_words, _is_at_punctuation):
        for candidate in range(index, lowest, -1):
            start = spans[candidate][0]
            if is_boundary(text[start - 1], text[start]):
                return candidate
    return index


def chunk_text(text: str) -> list[str]:
    """Split text into overlapping chunks that the embedding model can read to the end."""
    if not text:
        return []

    provider = get_embedding_provider()
    size = provider.max_chunk_tokens()
    overlap = int(size * CHUNK_OVERLAP_RATIO)
    spans = provider.token_spans(text)
    chunks = []
    start = 0

    while start < len(spans):
        end = start + size
        if end >= len(spans):
            chunks.append(text[spans[start][0]:].strip())
            break
        # Cut between words, unless that would make the chunk less than half full.
        end = _move_back_to_boundary(text, spans, end, start + size // 2)
        chunks.append(text[spans[start][0]:spans[end][0]].strip())
        # Repeat the end of this chunk in the next one, to keep context.
        start = _move_back_to_boundary(text, spans, end - overlap, end - 2 * overlap)

    return [c for c in chunks if c]
