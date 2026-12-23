import copy
from abc import ABC, abstractmethod
from functools import lru_cache
from app.core.config import CHUNK_SIZE_TOKENS, EMBEDDING_PROVIDER, EMBEDDING_MODEL_NAME


@lru_cache(maxsize=1)
def _get_encoding():
    # The first call downloads the vocabulary, so don't do it at import time.
    import tiktoken
    return tiktoken.get_encoding("cl100k_base")


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Takes a list of text strings, returns a list of embedding vectors (same order)."""
        pass

    def max_chunk_tokens(self) -> int:
        """The longest chunk to embed, counted in the tokens that token_spans() returns."""
        return CHUNK_SIZE_TOKENS

    def token_spans(self, text: str) -> list[tuple[int, int]]:
        """Where each token starts and ends in text."""
        encoding = _get_encoding()
        _, starts = encoding.decode_with_offsets(encoding.encode(text, disallowed_special=()))
        return list(zip(starts, starts[1:] + [len(text)]))


class LocalEmbedder(EmbeddingProvider):
    _model = None  # loaded once, reused across calls — loading the model is slow, embedding is fast
    _tokenizer = None  # a separate copy, because a search may use the model's own one while files are indexed

    def _get_model(self):
        if LocalEmbedder._model is None:
            from sentence_transformers import SentenceTransformer
            print(f"Loading embedding model: {EMBEDDING_MODEL_NAME} ...")
            LocalEmbedder._model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        return LocalEmbedder._model

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        model = self._get_model()
        embeddings = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
        return embeddings.tolist()

    def _get_tokenizer(self):
        if LocalEmbedder._tokenizer is None:
            LocalEmbedder._tokenizer = copy.deepcopy(self._get_model().tokenizer)
        return LocalEmbedder._tokenizer

    def max_chunk_tokens(self) -> int:
        # The model silently ignores everything after max_seq_length, which includes its own marker tokens.
        limit = self._get_model().max_seq_length
        if limit is None:
            return CHUNK_SIZE_TOKENS
        return min(CHUNK_SIZE_TOKENS, limit - self._get_tokenizer().num_special_tokens_to_add())

    def token_spans(self, text: str) -> list[tuple[int, int]]:
        encoded = self._get_tokenizer()(
            text, add_special_tokens=False, truncation=False, return_offsets_mapping=True, verbose=False
        )
        return encoded["offset_mapping"]


class OpenAIEmbedder(EmbeddingProvider):
    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        import openai
        response = openai.embeddings.create(
            model="text-embedding-3-small",
            input=texts,
        )
        return [item.embedding for item in response.data]


class OllamaEmbedder(EmbeddingProvider):
    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        import requests
        vectors = []
        for text in texts:  # Ollama's embed endpoint typically takes one input at a time
            response = requests.post(
                "http://localhost:11434/api/embeddings",
                json={"model": EMBEDDING_MODEL_NAME, "prompt": text},
                timeout=30,
            )
            vectors.append(response.json()["embedding"])
        return vectors


def get_embedding_provider() -> EmbeddingProvider:
    if EMBEDDING_PROVIDER == "local":
        return LocalEmbedder()
    elif EMBEDDING_PROVIDER == "openai":
        return OpenAIEmbedder()
    elif EMBEDDING_PROVIDER == "ollama":
        return OllamaEmbedder()
    else:
        raise ValueError(f"Unknown EMBEDDING_PROVIDER: {EMBEDDING_PROVIDER}")