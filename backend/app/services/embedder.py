from abc import ABC, abstractmethod
from app.core.config import EMBEDDING_PROVIDER, EMBEDDING_MODEL_NAME


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Takes a list of text strings, returns a list of embedding vectors (same order)."""
        pass


class LocalEmbedder(EmbeddingProvider):
    _model = None  # loaded once, reused across calls — loading the model is slow, embedding is fast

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