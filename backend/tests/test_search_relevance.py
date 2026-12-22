import unittest
from unittest.mock import Mock, patch

from app.services import search


class SearchRelevanceTests(unittest.TestCase):
    def test_code_intent_prefers_java_source_over_markdown_code_example(self):
        query = "There was a file where we calculate the student's average of their marks"
        candidates = [
            {
                "filename": "YOUR_CLASS_INTEGRATION.md",
                "extension": ".md",
                "content": "Student class example with get_average_marks",
            },
            {
                "filename": "StudentMarks.java",
                "extension": ".java",
                "content": "Student marks average implementation",
            },
        ]
        reranker = Mock()
        reranker.predict.return_value = [0.6454, -1.2549]

        with patch.object(search, "get_reranker", return_value=reranker):
            results = search.rerank(query, candidates, top_k=2)

        self.assertEqual(
            [result["filename"] for result in results],
            ["StudentMarks.java", "YOUR_CLASS_INTEGRATION.md"],
        )

    def test_non_code_query_keeps_reranker_order(self):
        query = "Where are the student enrollment instructions?"
        candidates = [
            {"filename": "StudentMarks.java", "extension": ".java", "content": "marks"},
            {"filename": "Enrollment.md", "extension": ".md", "content": "instructions"},
        ]
        reranker = Mock()
        reranker.predict.return_value = [-0.5, 0.8]

        with patch.object(search, "get_reranker", return_value=reranker):
            results = search.rerank(query, candidates, top_k=2)

        self.assertEqual(
            [result["filename"] for result in results],
            ["Enrollment.md", "StudentMarks.java"],
        )


if __name__ == "__main__":
    unittest.main()
