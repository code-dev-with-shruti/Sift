"""Finds good values for SEARCH_MIN_SCORE and SEARCH_CANDIDATES_K.

    cd backend
    python -m eval.tune

Runs the app's own search with every combination below. Settings are chosen on the development
queries only. The held-out queries are used once, to check the chosen pair. Changes no settings.
"""

import contextlib
import io
import tempfile
from pathlib import Path
from unittest.mock import patch

from eval.corpus import build_corpus
from eval.queries import HOLDOUT, QUERIES, Query
from eval.search import EVAL_USER, index_corpus, use_eval_database

CANDIDATES = [60, 30, 20, 10]
CUTOFFS = [0, -1, -2, -3, -4, -5, -6, -7, -8, -9, -10]


class CachedReranker:
    """Remembers scores, so trying another setting doesn't run the slow model again."""

    def __init__(self, model):
        self._model = model
        self._scores = {}

    def predict(self, pairs):
        new = list(dict.fromkeys(tuple(pair) for pair in pairs if tuple(pair) not in self._scores))
        if new:
            self._scores.update(zip(new, map(float, self._model.predict([list(pair) for pair in new]))))
        return [self._scores[tuple(pair)] for pair in pairs]


def outcome(query: Query, top5: list[str]) -> str:
    """found: a correct file is in the top five, or nothing was returned for a missing file."""
    if not query.answerable:
        return "wrong" if top5 else "found"
    return "found" if query.expected & set(top5) else "wrong"


def count(results: dict[str, list[str]], queries: list[Query]) -> tuple[int, int]:
    """How many answerable and how many no-answer queries were handled correctly."""
    right = [q for q in queries if outcome(q, results[q.id]) == "found"]
    return sum(q.answerable for q in right), sum(not q.answerable for q in right)


def choose(scores: dict[tuple[int, int], tuple[int, int]]) -> tuple[int, int]:
    """The pair with the most queries handled correctly. On a tie, prefer finding files, then
    fewer candidates because that is faster, then the stricter cutoff."""
    return max(scores, key=lambda pair: (sum(scores[pair]), scores[pair][0], -pair[0], pair[1]))


def main() -> None:
    use_eval_database()
    with tempfile.TemporaryDirectory(prefix="sift-tune-") as folder:
        corpus_dir = Path(folder).resolve()
        files = build_corpus(corpus_dir)
        print(f"Indexing {len(files)} files...")
        index_corpus(corpus_dir, len(files), embed=True)

        from app.services import search
        from app.services.registry import canonical_path

        original_name = {canonical_path(str(corpus_dir / file)): file for file in files}
        reranker = CachedReranker(search.get_reranker())
        results = {}
        with (
            patch.object(search, "get_reranker", return_value=reranker),
            patch.object(search, "attach_summaries", side_effect=lambda user_id, found: found),
            patch.object(search, "mark_private", side_effect=lambda user_id, found: found),
        ):
            for candidates in CANDIDATES:
                print(f"Trying {len(CUTOFFS)} cutoffs with {candidates} candidates...", flush=True)
                for cutoff in CUTOFFS:
                    with (
                        patch.object(search, "SEARCH_CANDIDATES_K", candidates),
                        patch.object(search, "SEARCH_MIN_SCORE", cutoff),
                        contextlib.redirect_stdout(io.StringIO()),
                    ):
                        results[candidates, cutoff] = {
                            q.id: [original_name[r["path"]]
                                   for r in search.search(EVAL_USER, q.text, include_drive=False)[:5]]
                            for q in QUERIES
                        }

    development = [q for q in QUERIES if q.id not in HOLDOUT]
    held_out = [q for q in QUERIES if q.id in HOLDOUT]
    scores = {pair: count(found, development) for pair, found in results.items()}

    answerable = sum(q.answerable for q in development)
    print(f"\nDevelopment queries: files found (of {answerable}) + missing files rejected "
          f"(of {len(development) - answerable})\n")
    print("| Cutoff | " + " | ".join(f"{n} candidates" for n in CANDIDATES) + " |")
    print("| --- |" + " --- |" * len(CANDIDATES))
    for cutoff in CUTOFFS:
        cells = " | ".join("{} + {}".format(*scores[n, cutoff]) for n in CANDIDATES)
        print(f"| {cutoff} | {cells} |")

    best = choose(scores)
    found, rejected = count(results[best], held_out)
    held_out_answerable = sum(q.answerable for q in held_out)
    print(f"\nBest: SEARCH_CANDIDATES_K={best[0]}, SEARCH_MIN_SCORE={best[1]}")
    print(f"Held-out queries with it: {found} of {held_out_answerable} files found, "
          f"{rejected} of {len(held_out) - held_out_answerable} missing files rejected")
    wrong = [q for q in development if outcome(q, results[best][q.id]) == "wrong"]
    print("Development queries still wrong: " + (", ".join(q.id for q in wrong) or "none"))


if __name__ == "__main__":
    main()
