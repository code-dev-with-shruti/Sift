"""Private details must never reach the AI model."""

import contextlib
import io
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import schemas
from app.db.schemas import FileChunk, FileRecord
from app.services import chat, llm, registry, retriever, search
from app.services.confidential import NOTICE
from app.services.guardrails import excerpt, mask, shorten
from eval.confidential import load_files, score as score_files
from eval.masking import load_texts, score
from tests.test_isolation import ALICE, DatabaseTestCase

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
AADHAAR = "2345 6789 0124"


class MaskingTests(unittest.TestCase):
    def test_labelled_texts_are_masked(self):
        for part, texts in load_texts().items():
            with self.subTest(part):
                result = score(texts)
                self.assertGreaterEqual(result["recall"], 0.98, result["missed"])
                self.assertGreaterEqual(result["precision"], 0.95, result["extra"])

    def test_value_is_replaced_and_the_rest_is_kept(self):
        self.assertEqual(
            mask(f"Asha Rao, Aadhaar {AADHAAR}, resume")[0], "Asha Rao, Aadhaar [AADHAAR], resume"
        )

    def test_shortened_text_does_not_end_in_half_a_value(self):
        text = f"Aadhaar {AADHAAR}"
        for limit in range(8, len(text)):
            self.assertNotRegex(shorten(text, limit), r"\d", f"cut at {limit}")
        self.assertEqual(shorten(text, len(text)), text)

    def test_excerpt_does_not_start_in_the_middle_of_a_number(self):
        self.assertEqual(excerpt("6789 0124 belongs to Asha", 300), "belongs to Asha")
        self.assertEqual(excerpt("Aadhaar 2345 6789", 300), "Aadhaar")
        self.assertEqual(excerpt("Total: 500", 300), "Total: 500")
        self.assertEqual(excerpt("2025", 300), "2025")


class GuardedModelTests(unittest.TestCase):
    def guarded(self, answer="ok"):
        model = Mock(generate=Mock(return_value=answer))
        return model, llm.GuardedLLM(model)

    def test_every_provider_is_guarded(self):
        with patch.object(llm, "LLM_PROVIDER", "groq"):
            self.assertIsInstance(llm.get_llm_provider(), llm.GuardedLLM)

    def test_prompt_and_answer_are_masked_and_the_log_has_only_counts(self):
        model, guarded = self.guarded(answer="The PAN is ABCPE1234F")
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            answer = guarded.generate(f"Aadhaar {AADHAAR}")
        model.generate.assert_called_once_with("Aadhaar [AADHAAR]")
        self.assertEqual(answer, "The PAN is [PAN]")
        self.assertIn("1 AADHAAR", log.getvalue())
        self.assertNotIn("0124", log.getvalue())

    def test_nothing_is_sent_when_masking_fails(self):
        model, guarded = self.guarded()
        with patch.object(llm, "mask", side_effect=RuntimeError("broken")), self.assertRaises(RuntimeError):
            guarded.generate("hello")
        model.generate.assert_not_called()


class LeakTests(DatabaseTestCase):
    """Runs real chats over files with private details and records everything sent to the model."""

    VALUES = (AADHAAR, "ABCPE1234F", "27-01-70-12345", "9841234567", "asha@example.com", "K1234567", "Mango7788!")

    def setUp(self):
        super().setUp()
        schemas.init_db()
        self.sent = []
        details = (
            f"Aadhaar {AADHAAR}. PAN ABCPE1234F. Citizenship no 27-01-70-12345. Mobile 9841234567. "
            "Email asha@example.com. password: Mango7788! "
        )
        results = []
        with schemas.SessionLocal() as db:
            for name in ("Passport_K1234567.pdf", "kyc.txt"):
                file = FileRecord(user_id=ALICE, path=f"/{name}", filename=name, status="embedded")
                # The second chunk repeats the end of the first, and both are cut inside the Aadhaar number.
                file.chunks = [
                    FileChunk(chunk_index=0, content=details + "Again, Aadhaar 2345 6789"),
                    FileChunk(chunk_index=1, content="6789 0124 is on the card. " + details),
                ]
                db.add(file)
                db.commit()
                for chunk in file.chunks:
                    results.append({"file_id": file.id, "content": chunk.content, "rerank_score": 1.0})
        self.chunks = results

    def model(self, prompt):
        self.sent.append(prompt)
        if "You classify the user's latest message" in prompt:
            latest = prompt.split("Latest user message:")[1]
            return next(label for word, label in (
                ("find", "new_search"), ("first", "follow_up"), ("hi", "general")) if word in latest)
        if "Which file number" in prompt:
            return "1"
        if "What do they want done" in prompt:
            return "full_summary" if "detailed" in prompt.split("What do they")[0] else "show"
        return f"A document of Asha with Aadhaar {AADHAAR}"

    def fake_search(self, user_id, query, folder_name=None):
        results = search.group_by_file(user_id, self.chunks[self.first_chunk::2])
        return search.attach_summaries(user_id, results) if self.summarize else results

    def test_no_private_detail_reaches_the_model(self):
        for self.first_chunk in (0, 1):
            for self.summarize in (True, False):  # a search with one result has no summary, only a snippet
                with patch.object(llm, "LLM_PROVIDER", "groq"), \
                        patch.object(llm.GroqLLM, "generate", side_effect=self.model), \
                        patch.object(retriever, "search", side_effect=self.fake_search), \
                        patch.object(search, "must_stay_private", return_value=False), \
                        contextlib.redirect_stdout(io.StringIO()):
                    for message in (
                        f"find the card with Aadhaar {AADHAAR}", "show me the first one",
                        "detailed summary of the first one", "hi",
                    ):
                        chat.run_chat(ALICE, f"{self.first_chunk}{self.summarize}", message)

        everything = "\n".join(self.sent)
        for call in ("search results", "4-6 sentences", "Conversation so far", "Which file number",
                     "What do they want done", "You are Sift"):
            self.assertIn(call, everything)  # all six kinds of call were made
        for value in (*self.VALUES, "2345 6789", "6789 0124"):
            self.assertNotIn(value, everything)
        with schemas.SessionLocal() as db:
            for file in db.query(FileRecord):
                self.assertEqual(file.summary, "A document of Asha with Aadhaar [AADHAAR]")


class ConfidentialFileTests(unittest.TestCase):
    def test_private_files_are_recognised_and_ordinary_ones_are_not(self):
        for part, files in load_files().items():
            with self.subTest(part):
                result = score_files(files)
                self.assertEqual(result["sent"], [])
                self.assertLessEqual(len(result["blocked"]), 1, result["blocked"])


class ConfidentialLeakTests(DatabaseTestCase):
    """The text of a confidential file must not reach the model on any path, also not from older chats."""

    SECRET = "We intend to buy the Pokhara unit"

    def setUp(self):
        super().setUp()
        schemas.init_db()
        self.sent = []
        self.ids = {}
        for name, content in (("plan.txt", f"CONFIDENTIAL\n{self.SECRET}."), ("menu.txt", "Momo and tea")):
            with schemas.SessionLocal.begin() as db:
                file = FileRecord(user_id=ALICE, path=f"/{name}", filename=name, status="embedded",
                                  summary=f"Old summary: {content}")
                file.chunks = [FileChunk(chunk_index=0, content=content)]
                db.add(file)
                db.flush()
                self.ids[name] = file.id

    def model(self, prompt):
        self.sent.append(prompt)
        if "You classify the user's latest message" in prompt:
            latest = prompt.split("Latest user message:")[1]
            return "new_search" if "find" in latest else "follow_up" if "first" in latest else "general"
        return "1" if "Which file number" in prompt else "full_summary"

    def fake_search(self, user_id, query, folder_name=None):
        with schemas.SessionLocal() as db:
            chunks = [{"file_id": c.file_id, "content": c.content, "rerank_score": 1.0}
                      for c in db.query(FileChunk).order_by(FileChunk.file_id)]
        results = search.mark_private(user_id, search.group_by_file(user_id, chunks))
        return search.attach_summaries(user_id, results)

    def ask(self, *messages):
        with patch.object(llm, "LLM_PROVIDER", "groq"), \
                patch.object(llm.GroqLLM, "generate", side_effect=self.model), \
                patch.object(retriever, "search", side_effect=self.fake_search), \
                contextlib.redirect_stdout(io.StringIO()):
            return [chat.run_chat(ALICE, "chat", message) for message in messages]

    def test_text_is_never_sent_and_the_user_is_told(self):
        found, answer, _ = self.ask("find the plan", "detailed summary of the first one", "hi")
        self.assertEqual([r["kept_private"] for r in found["results"]], [True, False])
        self.assertNotIn("summary", found["results"][0])
        self.assertIn(NOTICE, answer["answer"])
        self.assertNotIn(self.SECRET, "\n".join(self.sent))
        with schemas.SessionLocal() as db:
            self.assertIsNone(db.get(FileRecord, self.ids["plan.txt"]).summary)

    def test_answers_from_before_this_guardrail_are_not_sent_again(self):
        with schemas.SessionLocal() as db:
            session = chat.get_or_create_session(db, ALICE, "chat")
            chat.save_message(db, session, "assistant", f"plan.txt\nSummary: {self.SECRET}",
                              results=[{"file_id": self.ids["plan.txt"], "filename": "plan.txt"}])
        self.ask("hi")
        everything = "\n".join(self.sent)
        self.assertIn("Showed these files: plan.txt", everything)
        self.assertNotIn(self.SECRET, everything)

    def test_a_changed_file_is_checked_again(self):
        file_id = self.ids["menu.txt"]
        self.assertFalse(search.is_kept_private(ALICE, file_id))
        registry.upsert_file(ALICE, "/menu.txt", "menu.txt", ".txt", 1, 2.0)
        with schemas.SessionLocal.begin() as db:
            file = db.query(FileRecord).filter_by(filename="menu.txt").one()
            self.assertIsNone(file.kept_private)
            file.chunks[0].content = "STRICTLY CONFIDENTIAL menu"
        self.assertTrue(search.is_kept_private(ALICE, file_id))

    def test_files_passed_by_the_older_rules_are_checked_again(self):
        with self.engine.begin() as connection:
            connection.execute(text("UPDATE alembic_version SET version_num = '0007'"))
            connection.execute(text("UPDATE files SET kept_private = (filename = 'plan.txt')"))
        schemas.init_db()
        with schemas.SessionLocal() as db:
            checked = {file.filename: file.kept_private for file in db.query(FileRecord)}
        self.assertEqual(checked, {"plan.txt": True, "menu.txt": None})

    def test_a_file_that_cannot_be_checked_is_kept_private(self):
        with patch.object(search, "must_stay_private", side_effect=RuntimeError("broken")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(search.is_kept_private(ALICE, self.ids["menu.txt"]))
        self.assertFalse(search.is_kept_private(ALICE, self.ids["menu.txt"]))


class ClearSummariesMigrationTests(DatabaseTestCase):
    def test_summaries_made_without_masking_are_cleared(self):
        config = Config()
        config.set_main_option("script_location", MIGRATIONS.as_posix())
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0005")
        with schemas.SessionLocal.begin() as db:
            db.execute(
                text("INSERT INTO files (user_id, path, status, summary) VALUES (:user, '/a', 'embedded', :summary)"),
                {"user": ALICE, "summary": f"Aadhaar {AADHAAR}"},
            )
        schemas.init_db()
        with schemas.SessionLocal() as db:
            file = db.query(FileRecord).one()
            self.assertIsNone(file.summary)
            self.assertEqual(file.status, "embedded")


if __name__ == "__main__":
    unittest.main()
