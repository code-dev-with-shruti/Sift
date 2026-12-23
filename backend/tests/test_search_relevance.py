import unittest
from unittest.mock import Mock, patch

from app.services import search
from app.services.query_scope import search_terms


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

    def test_a_file_name_that_matches_the_query_passes_the_cutoff(self):
        candidates = [
            {"filename": "HIV_AIDS.pptx", "extension": ".pptx", "content": "Slide 1"},
            {"filename": "Health.pdf", "extension": ".pdf", "content": "Slide 2"},
        ]
        reranker = Mock()
        reranker.predict.return_value = [-6.0, -5.0]

        with patch.object(search, "get_reranker", return_value=reranker):
            results = search.rerank("give me the HIV_AIDS ppt", candidates)

        relevant = search.select_relevant_candidates(results, search.SEARCH_MIN_SCORE)
        self.assertEqual([result["filename"] for result in relevant], ["HIV_AIDS.pptx"])

    def test_search_terms_describe_the_file(self):
        for query, terms in {
            "give me ankit's resume": ["ankit", "resume"],
            "Give me Ankit\u2019s resume": ["ankit", "resume"],
            "can you find HIV_AIDS pptx": ["hiv", "aids"],
            "GradeCalculator": ["grade", "calculator"],
            "the c++ notes": ["c++", "notes"],
            "छात्र सूची": ["छात्र", "सूची"],
            "google doc": ["google", "doc"],
            "": [],
        }.items():
            with self.subTest(query):
                self.assertEqual(search_terms(query), terms)


if __name__ == "__main__":
    unittest.main()
