import tempfile
import unittest
from pathlib import Path

from app.services.extractor import extract_file
from eval.corpus import build_corpus
from eval.metrics import ndcg_at_k, percentile, recall_at_k, reciprocal_rank
from eval.queries import HOLDOUT, QUERIES
from eval.search import score
from eval.tune import CachedReranker, choose


class MetricTests(unittest.TestCase):
    def test_scores_follow_the_position_of_the_correct_file(self):
        ranked, expected = ["a", "b", "c"], frozenset({"b"})
        self.assertEqual(recall_at_k(ranked, expected, 1), 0)
        self.assertEqual(recall_at_k(ranked, expected, 5), 1)
        self.assertEqual(reciprocal_rank(ranked, expected), 0.5)
        self.assertAlmostEqual(ndcg_at_k(ranked, expected), 0.6309, places=4)

    def test_missing_file_scores_zero(self):
        for metric in (reciprocal_rank, ndcg_at_k):
            self.assertEqual(metric(["a"], frozenset({"z"})), 0)

    def test_two_correct_files_share_the_score(self):
        self.assertEqual(recall_at_k(["a", "x"], frozenset({"a", "b"}), 5), 0.5)
        self.assertEqual(ndcg_at_k(["b", "a"], frozenset({"a", "b"})), 1)

    def test_percentile_uses_a_measured_value(self):
        self.assertEqual(percentile([10, 20, 30, 40], 50), 20)
        self.assertEqual(percentile([10, 20, 30, 40], 95), 40)


class DatasetTests(unittest.TestCase):
    def test_labels_point_at_files_sift_can_read(self):
        with tempfile.TemporaryDirectory() as folder:
            files = build_corpus(Path(folder))
            for query in QUERIES:
                self.assertLessEqual(query.expected, set(files), query.id)
            for path in files:
                result = extract_file(str(Path(folder) / path), Path(path).suffix)
                self.assertEqual(result.status, "extracted", path)
                self.assertGreater(len(result.text), 50, path)

    def test_queries_are_unique_and_holdout_exists(self):
        ids = {query.id for query in QUERIES}
        self.assertEqual(len(ids), len(QUERIES))
        self.assertLessEqual(HOLDOUT, ids)

    def test_no_answer_queries_are_scored_separately(self):
        outcomes = {q.id: {"ms": 1.0, "top10": sorted(q.expected)} for q in QUERIES}
        result = score(outcomes, QUERIES)
        self.assertEqual(result["recall@1"], 1)
        self.assertEqual(result["no_answer_rejected"], result["no_answer_total"])


class TuneTests(unittest.TestCase):
    def test_the_most_correct_pair_wins_and_ties_go_to_the_faster_one(self):
        self.assertEqual(choose({(60, 0): (20, 7), (60, -5): (27, 5), (20, -5): (27, 5)}), (20, -5))

    def test_cached_reranker_scores_each_pair_once_and_in_order(self):
        seen = []

        class Model:
            def predict(self, pairs):
                seen.extend(pairs)
                return [len(text) for _, text in pairs]

        reranker = CachedReranker(Model())
        self.assertEqual(reranker.predict([["q", "aa"], ["q", "b"]]), [2, 1])
        self.assertEqual(reranker.predict([["q", "b"], ["q", "ccc"]]), [1, 3])
        self.assertEqual(len(seen), 3)


if __name__ == "__main__":
    unittest.main()
