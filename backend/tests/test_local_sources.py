import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from pptx import Presentation
from pptx.util import Inches

from app.db.schemas import FileRecord, IndexJob, SourceFolder
from app.main import require_local_client
from app.services import crawler, extractor, local_sources, planner, retriever
from app.services.query_scope import extract_folder_scope


USER = "11111111-1111-4111-8111-111111111111"


class FakeSourceSession:
    def __init__(self, existing=None):
        self.existing = existing
        self.added = None
        self.closed = False

    def query(self, model):
        return self

    def filter_by(self, **filters):
        self.filters = filters
        return self

    def first(self):
        if self.existing and self.existing.path == self.filters.get("path"):
            return self.existing
        return None

    def add(self, source):
        self.added = source

    def commit(self):
        if self.added is not None:
            self.added.id = 1
            self.added.added_at = datetime(2026, 1, 1)

    def refresh(self, source):
        return None

    def close(self):
        self.closed = True


class FakeStatusQuery:
    def __init__(self, rows):
        self.rows = rows

    def filter_by(self, **filters):
        return self

    def order_by(self, value):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class FakeStatusSession:
    def __init__(self, sources, files):
        self.sources = sources
        self.files = files

    def query(self, model):
        if model is IndexJob:
            return FakeStatusQuery([])
        if model is SourceFolder:
            return FakeStatusQuery(self.sources)
        if model is FileRecord:
            return FakeStatusQuery(self.files)
        raise AssertionError(f"Unexpected model: {model}")

    def close(self):
        return None


class LocalSourceTests(unittest.TestCase):
    def test_add_source_folder_persists_canonical_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            session = FakeSourceSession()
            with patch.object(local_sources, "SessionLocal", return_value=session):
                result = local_sources.add_source_folder(USER, temp_dir)

        self.assertEqual(result["path"], os.path.normcase(str(Path(temp_dir).resolve())))
        self.assertEqual(result["id"], 1)
        self.assertTrue(session.closed)

    def test_add_source_folder_returns_existing_folder_without_duplicate(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            normalized = os.path.normcase(str(Path(temp_dir).resolve()))
            existing = SourceFolder(id=4, path=normalized, added_at=datetime(2026, 1, 1))
            session = FakeSourceSession(existing=existing)
            with patch.object(local_sources, "SessionLocal", return_value=session):
                result = local_sources.add_source_folder(USER, temp_dir)

        self.assertEqual(result["id"], 4)
        self.assertIsNone(session.added)

    def test_add_source_folder_rejects_missing_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_path = str(Path(temp_dir) / "missing")
            with self.assertRaises(local_sources.LocalSourceError):
                local_sources.add_source_folder(USER, missing_path)

    def test_add_source_folder_rejects_blank_path(self):
        with self.assertRaises(local_sources.LocalSourceError):
            local_sources.add_source_folder(USER, " ")

    def test_crawl_paths_registers_only_supported_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "notes.txt").write_text("local test", encoding="utf-8")
            (root / "deck.pptx").write_bytes(b"test presentation")
            java_folder = root / "Java"
            java_folder.mkdir()
            (java_folder / "EvenOdd.java").write_text(
                "class EvenOdd { int value; }", encoding="utf-8"
            )
            (root / "ignored.exe").write_text("not supported", encoding="utf-8")
            hidden = root / ".private"
            hidden.mkdir()
            (hidden / "hidden.txt").write_text("not scanned", encoding="utf-8")
            registered = []

            with patch.object(
                crawler, "upsert_file", side_effect=lambda *args: registered.append(args)
            ):
                count = crawler.crawl_paths(USER, [str(root)])

        self.assertEqual(count, 3)
        self.assertEqual(
            {entry[2] for entry in registered},
            {"notes.txt", "deck.pptx", "EvenOdd.java"},
        )

    def test_extract_pptx_reads_slide_text_and_tables(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "zumba.pptx"
            presentation = Presentation()
            slide = presentation.slides.add_slide(presentation.slide_layouts[6])
            textbox = slide.shapes.add_textbox(
                Inches(1), Inches(1), Inches(6), Inches(1)
            )
            textbox.text_frame.text = "Zumba Fun Fiesta 2026"
            table = slide.shapes.add_table(
                2, 2, Inches(1), Inches(3), Inches(6), Inches(1)
            ).table
            table.cell(0, 0).text = "Venue"
            table.cell(0, 1).text = "Main Hall"
            presentation.save(path)

            result = extractor.extract_file(str(path), ".pptx")

        self.assertEqual(result.status, "extracted")
        self.assertIn("Zumba Fun Fiesta 2026", result.text)
        self.assertIn("Venue | Main Hall", result.text)

    def test_extract_java_source_as_text(self):
        source = "public class Example { public static void main(String[] args) {} }"
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Example.java"
            path.write_text(source, encoding="utf-8")

            result = extractor.extract_file(str(path), ".java")

        self.assertEqual(result.status, "extracted")
        self.assertEqual(result.text, source)

    def test_folder_scoped_question_is_a_new_search_not_a_follow_up(self):
        query = "How many problems have we solved in the Java folder on Desktop?"
        state = {
            "user_id": USER,
            "session_id": "test",
            "user_message": query,
            "conversation_history": [{"role": "assistant", "content": "README.md"}],
            "intent": None,
            "search_results": [],
            "final_answer": None,
        }

        with patch.object(planner, "get_llm_provider", side_effect=AssertionError):
            result = planner.planner_node(state)

        self.assertEqual(extract_folder_scope(query), "Java")
        self.assertEqual(result["intent"], "new_search")

    def test_file_description_repeats_are_new_searches_not_follow_ups(self):
        query = (
            "There was a file where we do calculate the student's average of their marks"
        )
        state = {
            "user_id": USER,
            "session_id": "test",
            "user_message": query,
            "conversation_history": [
                {"role": "user", "content": query},
                {
                    "role": "assistant",
                    "content": "1 match for YOUR_CLASS_INTEGRATION.md",
                },
            ],
            "intent": None,
            "search_results": [{"filename": "YOUR_CLASS_INTEGRATION.md"}],
            "final_answer": None,
        }

        with patch.object(planner, "get_llm_provider", side_effect=AssertionError):
            result = planner.planner_node(state)

        self.assertEqual(result["intent"], "new_search")

    def test_java_folder_count_is_reported_as_file_count_not_solved_count(self):
        query = "Give me the number of problems solved in the Java folder"
        state = {
            "user_id": USER,
            "session_id": "test",
            "user_message": query,
            "conversation_history": [],
            "intent": "new_search",
            "search_results": None,
            "final_answer": None,
        }
        with patch.object(retriever, "search", return_value=[]), patch.object(
            retriever,
            "count_java_files_in_folder",
            return_value={"total": 7, "indexed": 7},
        ):
            result = retriever.retriever_node(state)

        self.assertIn("7 Java source files", result["final_answer"])
        self.assertIn("doesn't currently track whether each problem is solved", result["final_answer"])

    def test_local_status_counts_only_files_under_selected_folders(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            # Selected folders are stored resolved, so crawled paths are too. On Windows
            # the temp directory can be an 8.3 alias such as RUNNER~1.
            root = Path(temp_dir).resolve()
            selected = root / "selected"
            outside = root / "outside"
            selected.mkdir()
            outside.mkdir()
            sources = [SourceFolder(id=1, path=os.path.normcase(str(selected.resolve())))]
            files = [
                FileRecord(path=str(selected / "ready.txt"), status="embedded"),
                FileRecord(path=str(selected / "pending.txt"), status="pending"),
                FileRecord(path=str(outside / "unselected.txt"), status="embedded"),
            ]
            session = FakeStatusSession(sources, files)

            with patch.object(local_sources, "SessionLocal", return_value=session), patch.object(
                local_sources, "_index_threads", {}
            ):
                status = local_sources.get_local_status(USER)

        self.assertEqual(status["total_files"], 2)
        self.assertEqual(status["indexed_files"], 1)

    def test_local_routes_reject_untrusted_browser_origins(self):
        request = SimpleNamespace(
            client=SimpleNamespace(host="127.0.0.1"),
            headers={"origin": "http://untrusted.example"},
        )

        with self.assertRaises(HTTPException) as raised:
            require_local_client(request)

        self.assertEqual(raised.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
