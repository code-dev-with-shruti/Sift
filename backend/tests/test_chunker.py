"""Chunks must fit the embedding model, which silently ignores any text past its limit."""

import random
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from transformers import AutoTokenizer

from app.services import chunker
from app.services.embedder import LocalEmbedder, OpenAIEmbedder

BACKEND = Path(__file__).resolve().parents[1]
MODEL_LIMIT = 256


class ChunkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The real tokenizer of the default model. The model itself is not needed to count tokens.
        cls.tokenizer = AutoTokenizer.from_pretrained("sentence-transformers/all-MiniLM-L6-v2")

    def setUp(self):
        model = SimpleNamespace(tokenizer=self.tokenizer, max_seq_length=MODEL_LIMIT)
        for name, value in (("_model", model), ("_tokenizer", None)):
            patcher = patch.object(LocalEmbedder, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.use(LocalEmbedder)

    def use(self, provider):
        patcher = patch.object(chunker, "get_embedding_provider", provider)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tokens(self, text):
        return len(self.tokenizer(text, truncation=False, verbose=False)["input_ids"])

    def assert_covers(self, text, chunks):
        """Every chunk is in the text, in order, and no text between two chunks is lost."""
        covered = 0
        position = 0
        for chunk in chunks:
            position = text.index(chunk, position)
            self.assertEqual(text[covered:position].strip(), "")
            covered = max(covered, position + len(chunk))
        self.assertEqual(text[covered:].strip(), "")

    def test_the_model_can_read_every_chunk_to_its_end(self):
        samples = {
            "prose": (BACKEND.parent / "README.md").read_text(encoding="utf-8"),
            "code": (BACKEND / "app/services/drive_source.py").read_text(encoding="utf-8"),
            "no spaces": "".join(random.Random(1).choices("abcdefghij(){};=.,_0123456789", k=20000)),
            "no spaces between words": "".join(f"学生{n}の平均点を計算するファイル" for n in range(200)),
            "accents and emoji": " ".join(f"Café {n} naïve résumé 🎉" for n in range(300)),
            "Hindi": " ".join(f"छात्र {n} के अंकों का औसत" for n in range(300)),
        }
        for name, text in samples.items():
            with self.subTest(name):
                chunks = chunker.chunk_text(text)
                self.assertGreater(len(chunks), 1)
                self.assertLessEqual(max(map(self.tokens, chunks)), MODEL_LIMIT)
                self.assert_covers(text, chunks)

    def test_chunks_overlap_and_do_not_cut_words(self):
        words = [f"word{number}" for number in range(1000)]
        chunks = [chunk.split() for chunk in chunker.chunk_text(" ".join(words))]
        for current, following in zip(chunks, chunks[1:]):
            self.assertIn(following[0], current)
            self.assertLess(current.index(following[0]), len(current) - 1)
        self.assertLessEqual({word for chunk in chunks for word in chunk}, set(words))

    def test_short_and_empty_text(self):
        self.assertEqual(chunker.chunk_text(""), [])
        self.assertEqual(chunker.chunk_text("  \n "), [])
        self.assertEqual(chunker.chunk_text(" Zumba Fiesta \n"), ["Zumba Fiesta"])

    def test_other_providers_keep_their_chunk_size(self):
        self.use(OpenAIEmbedder)
        text = "word " * 1000 + "<|endoftext|>"
        chunks = chunker.chunk_text(text)
        self.assertEqual(len(chunks), 2)
        self.assertTrue(chunks[-1].endswith("<|endoftext|>"))


if __name__ == "__main__":
    unittest.main()
