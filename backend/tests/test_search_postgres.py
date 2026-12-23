"""End-to-end indexing and search checks against a real PostgreSQL with pgvector.

Set TEST_DATABASE_URL to run them. In PowerShell, from the backend directory:

    $env:TEST_DATABASE_URL = "postgresql://postgres:yourpassword@localhost:5432/sift"
    ..\\.venv\\Scripts\\python.exe -m unittest tests.test_search_postgres -v

Each test works in its own temporary schema, so
existing tables in that database are not touched. The embedding and reranker models
are replaced with small fakes; everything between them and the database is real.
"""

import os
import re
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, text

from app.db import schemas
from app.db.schemas import FileChunk, FileRecord, SessionLocal
from app.services import chunker, embed_runner, local_sources, search
from app.services.embedder import EmbeddingProvider

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
FAR_MARKER = "zebrafish"
USER = "11111111-1111-4111-8111-111111111111"


def words(value: str) -> set[str]:
    return set(re.findall(r"[a-z]{4,}", value.lower()))


class FakeEmbedder(EmbeddingProvider):
    """Places text containing FAR_MARKER as far as possible from every query."""

    def embed_batch(self, texts):
        return [[-1.0 if FAR_MARKER in t else 1.0] + [0.01] * 383 for t in texts]


class SmallChunks(FakeEmbedder):
    def max_chunk_tokens(self):
        return 2000


class FakeReranker:
    """Scores like the real cross-encoder: high for a match, very low otherwise."""

    def predict(self, pairs):
        return [5.0 if words(query) & words(document) else -11.0 for query, document in pairs]


@unittest.skipUnless(TEST_DATABASE_URL, "set TEST_DATABASE_URL to run PostgreSQL tests")
class PostgresSearchTests(unittest.TestCase):
    def setUp(self):
        schema = f"sift_test_{uuid.uuid4().hex}"
        admin = create_engine(TEST_DATABASE_URL, isolation_level="AUTOCOMMIT")
        self.addCleanup(admin.dispose)
        with admin.connect() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            connection.execute(text(f"CREATE SCHEMA {schema}"))
        self.addCleanup(self._drop_schema, admin, schema)

        self.engine = create_engine(
            TEST_DATABASE_URL, connect_args={"options": f"-csearch_path={schema},public"}
        )
        self.addCleanup(self.engine.dispose)
        self.addCleanup(SessionLocal.configure, bind=schemas.engine)
        SessionLocal.configure(bind=self.engine)

        for target, name, value in (
            (schemas, "engine", self.engine),
            (chunker, "get_embedding_provider", FakeEmbedder),
            (embed_runner, "get_embedding_provider", FakeEmbedder),
            (search, "get_embedding_provider", FakeEmbedder),
            (search, "get_reranker", FakeReranker),
            (search, "attach_summaries", lambda user_id, results: results),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

        schemas.init_db()

        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name) / "notes"
        self.root.mkdir()

    @staticmethod
    def _drop_schema(admin, schema):
        with admin.connect() as connection:
            connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))

    def write(self, name: str, content: str) -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def index(self, *roots) -> None:
        """Run the same job that the "Index folders" button starts."""
        session = SessionLocal()
        try:
            job = schemas.IndexJob(user_id=USER, status="scanning")
            session.add(job)
            session.commit()
            job_id = job.id
        finally:
            session.close()
        local_sources._run_index_job(USER, job_id, [str(root) for root in roots or (self.root,)])
        session = SessionLocal()
        try:
            job = session.get(schemas.IndexJob, job_id)
            self.assertEqual(job.status, "completed", job.error_log)
        finally:
            session.close()

    def indexed_names(self) -> list[str]:
        session = SessionLocal()
        try:
            return sorted(name for (name,) in session.query(FileRecord.filename))
        finally:
            session.close()

    @staticmethod
    def found(query: str) -> list[str]:
        return [result["filename"] for result in search.search(USER, query, include_drive=False)]

    # --- keyword search -------------------------------------------------------

    def test_keyword_search_matches_indexed_content(self):
        self.write("exam.txt", "The registration deadline is Friday.")
        self.write("lunch.txt", "Bring sandwiches.")
        self.index()

        rows = search.keyword_search(USER, "registration deadlines", 10)

        self.assertEqual([row["content"] for row in rows], ["The registration deadline is Friday."])

    def test_keyword_search_does_not_need_every_word_of_a_sentence(self):
        self.write("marks.txt", "average marks for each student")
        self.write("one.txt", "a student list")
        self.write("lunch.txt", "Bring sandwiches.")
        self.index()

        rows = search.keyword_search(USER, "Find the file that shows a student's average marks", 10)

        self.assertEqual(
            [row["content"] for row in rows],
            ["average marks for each student", "a student list"],
        )

    def test_keyword_search_accepts_punctuation_and_stop_words(self):
        self.write("exam.txt", "The registration deadline is Friday.")
        self.index()

        for query in ("", "the of and", "it's a 'test' & | ! ( :* \\ <->", "http://a.b/c?d=1&e=2"):
            with self.subTest(query=query):
                self.assertEqual(search.keyword_search(USER, query, 10), [])

    def test_hybrid_search_finds_a_file_that_vector_search_misses(self):
        for number in range(search.SEARCH_CANDIDATES_K + 5):
            self.write(f"filler{number}.txt", f"unrelated text {number}")
        self.write("target.txt", f"{FAR_MARKER} migration checklist")
        self.index()

        dense = search.dense_search(
            USER, FakeEmbedder().embed_batch(["checklist"])[0], search.SEARCH_CANDIDATES_K
        )
        self.assertFalse(any(FAR_MARKER in row["content"] for row in dense))
        self.assertEqual(self.found("checklist"), ["target.txt"])

    def test_keyword_search_follows_edited_content(self):
        path = self.write("exam.txt", "registration deadline")
        self.index()
        path.write_text("cafeteria menu", encoding="utf-8")
        os.utime(path, (1, 1))
        self.index()

        self.assertEqual(search.keyword_search(USER, "registration", 10), [])
        self.assertEqual(len(search.keyword_search(USER, "cafeteria", 10)), 1)

    def test_init_db_upgrades_a_database_with_an_unfilled_search_column(self):
        with self.engine.begin() as connection:
            connection.execute(text("UPDATE alembic_version SET version_num = '0002'"))
            connection.execute(text("ALTER TABLE files DROP COLUMN kept_private"))
            connection.execute(text("ALTER TABLE file_chunks DROP COLUMN search_vector"))
            connection.execute(text("ALTER TABLE file_chunks ADD COLUMN search_vector tsvector"))
            connection.execute(text(
                "INSERT INTO files (id, user_id, path, filename)"
                f" VALUES (1, '{USER}', '/old.txt', 'old.txt')"
            ))
            connection.execute(text(
                "INSERT INTO file_chunks (file_id, chunk_index, content)"
                " VALUES (1, 0, 'registration deadline')"
            ))
        self.assertEqual(search.keyword_search(USER, "registration", 10), [])

        schemas.init_db()
        schemas.init_db()  # running it again changes nothing

        self.assertEqual(len(search.keyword_search(USER, "registration", 10)), 1)
        with self.engine.connect() as connection:
            indexes = connection.execute(text(
                "SELECT indexdef FROM pg_indexes"
                " WHERE schemaname = current_schema() AND tablename = 'file_chunks'"
            )).scalars().all()
        self.assertTrue(any("USING gin (search_vector)" in index for index in indexes), indexes)

    def test_a_long_matching_file_does_not_crowd_out_other_files(self):
        self.write("long.txt", "zumba class " * 20000)
        self.write("short.txt", "zumba poster")
        with patch.object(chunker, "get_embedding_provider", SmallChunks):
            self.index()

        self.assertEqual(sorted(self.found("zumba")), ["long.txt", "short.txt"])

    # --- file names -----------------------------------------------------------

    def test_a_file_is_found_by_its_name_alone(self):
        self.write("Ankit_Resume_2026.txt", "Python and SQL")
        self.write("HIV_AIDS.txt", "")
        self.write("Shruti_Resume.txt", "Java and React")
        self.index()

        # Shruti's resume matches one word in its name, so it may follow but not come first.
        self.assertEqual(self.found("give me ankit's resume")[0], "Ankit_Resume_2026.txt")
        self.assertEqual(self.found("send ankits resume")[0], "Ankit_Resume_2026.txt")
        self.assertEqual(self.found("HIV_AIDS"), ["HIV_AIDS.txt"])
        self.assertEqual(self.found("give me rahul's marksheet"), [])

    def test_name_search_only_returns_the_users_files(self):
        self.write("Ankit_Resume.txt", "Python")
        self.index()

        self.assertEqual(len(search.name_search(USER, ["ankit"], 10)), 1)
        self.assertEqual(search.name_search("22222222-2222-4222-8222-222222222222", ["ankit"], 10), [])

    # --- no good match --------------------------------------------------------

    def test_search_without_a_good_match_returns_nothing(self):
        self.write("exam.txt", "registration deadline")
        self.write("lunch.txt", "cafeteria menu")
        self.index()

        self.assertEqual(self.found("submarine engine manual"), [])
        self.assertEqual(self.found("cafeteria"), ["lunch.txt"])

    # --- files deleted from disk ----------------------------------------------

    def test_reindexing_forgets_files_deleted_from_disk(self):
        self.write("keep.txt", "registration deadline")
        gone = self.write("sub/gone.txt", "cafeteria menu")
        self.index()
        self.assertEqual(self.found("cafeteria"), ["gone.txt"])

        gone.unlink()
        gone.parent.rmdir()
        self.index()

        self.assertEqual(self.indexed_names(), ["keep.txt"])
        self.assertEqual(self.found("cafeteria"), [])
        self.assertEqual(self.found("registration"), ["keep.txt"])
        session = SessionLocal()
        try:
            self.assertEqual(session.query(FileChunk).count(), 1)
        finally:
            session.close()

    def test_reindexing_keeps_files_of_an_unavailable_folder(self):
        self.write("usb.txt", "registration deadline")
        self.index()

        self.root.rename(self.root.with_name("unplugged"))
        self.index()

        self.assertEqual(self.indexed_names(), ["usb.txt"])

    def test_reindexing_one_folder_leaves_other_folders_alone(self):
        self.write("a/one.txt", "registration deadline")
        other = self.write("ab/two.txt", "cafeteria menu")
        self.index()

        other.unlink()
        self.index(self.root / "a")

        self.assertEqual(self.indexed_names(), ["one.txt", "two.txt"])


if __name__ == "__main__":
    unittest.main()
