"""User A must not be able to reach user B's data. Runs against a real PostgreSQL.

Set TEST_DATABASE_URL to a server where the login may create databases. Each run creates its
own empty database there and drops it afterwards, so existing data is never touched.
"""

import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text

from app import claim_data, main
from app.core.auth import InvalidToken
from app.db import schemas
from app.db.schemas import ChatSession, ConversationMessage, FileChunk, FileRecord, IndexJob, SourceFolder
from app.services import action, chat, drive_source, local_sources, registry, search

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
ALICE = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
BOB = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
VECTOR = [1.0] + [0.0] * 383


def fake_verify(token):
    users = {"alice-token": ALICE, "bob-token": BOB}
    if token not in users:
        raise InvalidToken("unknown")
    return users[token]


@unittest.skipUnless(TEST_DATABASE_URL, "TEST_DATABASE_URL is not set")
class DatabaseTestCase(unittest.TestCase):
    """Gives each test its own database, with the app pointed at it."""

    def setUp(self):
        server = create_engine(TEST_DATABASE_URL, isolation_level="AUTOCOMMIT")
        name = f"sift_test_{uuid.uuid4().hex}"
        with server.connect() as connection:
            connection.execute(text(f"CREATE DATABASE {name}"))
        self.engine = create_engine(make_url(TEST_DATABASE_URL).set(database=name))
        with self.engine.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

        def drop():
            self.engine.dispose()
            with server.connect() as connection:
                connection.execute(text(f"DROP DATABASE {name}"))
            server.dispose()

        self.addCleanup(drop)
        original = schemas.engine
        schemas.SessionLocal.configure(bind=self.engine)
        self.addCleanup(lambda: schemas.SessionLocal.configure(bind=original))
        self.patch(schemas, "engine", self.engine)

    def patch(self, target, name, *args, **kwargs):
        patcher = patch.object(target, name, *args, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()


class IsolationTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        schemas.init_db()
        self.patch(main, "init_db")
        self.patch(search, "get_embedding_provider", return_value=Mock(embed_batch=lambda texts: [VECTOR]))
        self.patch(search, "get_reranker", return_value=Mock(predict=lambda pairs: [1.0] * len(pairs)))
        self.patch(search, "summarize_file", return_value="summary")
        verify = patch("app.core.auth.verify_token", side_effect=fake_verify)
        verify.start()
        self.addCleanup(verify.stop)

        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        # Both users indexed the same path, which is the easiest place to mix them up.
        self.path = os.path.join(os.path.normcase(str(Path(self.folder.name).resolve())), "diary.txt")
        Path(self.path).write_text("diary", encoding="utf-8")
        self.alice_ids = self.add_data(ALICE, "alice secret")
        self.bob_ids = self.add_data(BOB, "bob secret")
        self.client = TestClient(main.app, client=("127.0.0.1", 50000))

    def add_data(self, user_id, content):
        with schemas.SessionLocal.begin() as db:
            file = FileRecord(user_id=user_id, path=self.path, filename="diary.txt",
                              extension=".txt", status="embedded")
            file.chunks = [FileChunk(chunk_index=0, content=content, embedding=VECTOR)]
            folder = SourceFolder(user_id=user_id, path=os.path.dirname(self.path))
            job = IndexJob(user_id=user_id, status="completed", files_processed=1)
            db.add_all([file, folder, job])
            db.flush()
            return {"file": file.id, "folder": folder.id, "job": job.id}

    def call(self, who, method, path, **kwargs):
        return self.client.request(method, path, headers={"Authorization": f"Bearer {who}-token"}, **kwargs)

    def test_search_returns_only_the_callers_files(self):
        for who, ids in (("alice", self.alice_ids), ("bob", self.bob_ids)):
            results = self.call(who, "POST", "/search", json={"query": "secret"}).json()["results"]
            self.assertEqual([r["file_id"] for r in results], [ids["file"]])
            self.assertEqual(results[0]["snippet"], f"{who} secret")

    def test_each_search_query_is_filtered_by_user(self):
        both = [{"file_id": self.alice_ids["file"], "content": ""}, {"file_id": self.bob_ids["file"], "content": ""}]
        self.assertEqual([r["content"] for r in search.dense_search(ALICE, VECTOR, 10)], ["alice secret"])
        self.assertEqual([r["content"] for r in search.keyword_search(ALICE, "secret", 10)], ["alice secret"])
        self.assertEqual([r["filename"] for r in search.enrich_with_filenames(ALICE, both)], ["diary.txt", ""])
        self.assertEqual([r["file_id"] for r in search.group_by_file(ALICE, both)], [self.alice_ids["file"]])
        self.assertEqual(search.get_full_file_content(ALICE, self.bob_ids["file"]), "")
        self.assertEqual(search.get_full_file_content(BOB, self.bob_ids["file"]), "bob secret")

    def test_opening_another_users_file_is_not_found(self):
        with patch.object(main.os, "startfile", create=True) as startfile:
            denied = self.call("alice", "POST", "/open", json={"file_id": self.bob_ids["file"]})
            self.assertEqual(denied.status_code, 404)
            startfile.assert_not_called()
            allowed = self.call("bob", "POST", "/open", json={"file_id": self.bob_ids["file"]})
            self.assertEqual(allowed.status_code, 200)

    def test_chat_with_another_users_session_id_does_not_continue_it(self):
        seen = []

        def fake_agent(state):
            seen.append(state)
            return {**state, "intent": "general", "final_answer": f"answer for {state['user_id']}"}

        body = {"session_id": "shared-id", "message": "bob's private question"}
        with patch.object(chat, "agent", Mock(invoke=fake_agent)):
            self.call("bob", "POST", "/chat", json=body)
            self.call("alice", "POST", "/chat", json={**body, "message": "what did I ask?"})
            self.call("bob", "POST", "/chat", json={**body, "message": "again"})

        self.assertEqual(seen[1]["conversation_history"], [])
        self.assertIsNone(seen[1]["search_results"])
        self.assertEqual(
            [m["content"] for m in seen[2]["conversation_history"]],
            ["bob's private question", f"answer for {BOB}"],
        )

    def test_full_summary_cannot_read_another_users_file(self):
        state = {
            "user_id": ALICE,
            "user_message": "summarise the first one",
            "search_results": [{"file_id": self.bob_ids["file"], "filename": "diary.txt", "path": self.path}],
        }
        llm = Mock(generate=Mock(side_effect=["1", "full_summary"]))
        with patch.object(action, "get_llm_provider", return_value=llm), \
                patch.object(action, "summarize_file_full") as summarize:
            action.action_node(state)
        summarize.assert_not_called()

    def test_local_status_shows_only_the_callers_folders_and_job(self):
        status = self.call("alice", "GET", "/local/status").json()
        self.assertEqual([s["id"] for s in status["sources"]], [self.alice_ids["folder"]])
        self.assertEqual(status["total_files"], 1)
        self.assertEqual(status["job"]["id"], self.alice_ids["job"])

    def test_removing_folders_leaves_the_other_users_data_alone(self):
        denied = self.call("alice", "DELETE", f"/local/sources/{self.bob_ids['folder']}")
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(self.call("alice", "DELETE", f"/local/sources/{self.alice_ids['folder']}").status_code, 200)
        with schemas.SessionLocal() as db:
            self.assertEqual([f.user_id for f in db.query(FileRecord)], [BOB])
            self.assertEqual([f.user_id for f in db.query(SourceFolder)], [BOB])

    def test_indexing_only_touches_the_callers_files(self):
        with schemas.SessionLocal.begin() as db:
            db.query(FileRecord).update({"status": "pending"})
        with patch("app.services.indexer.chunk_text", side_effect=lambda content: [content]), \
                patch("app.services.embed_runner.get_embedding_provider",
                      return_value=Mock(embed_batch=lambda texts: [VECTOR] * len(texts))):
            response = self.call("alice", "POST", "/local/index")
            self.assertEqual(response.status_code, 200)
            local_sources._index_threads[ALICE].join(timeout=30)

        self.assertEqual(self.call("alice", "GET", "/local/status").json()["job"]["status"], "completed")
        self.assertEqual(self.call("bob", "GET", "/local/status").json()["job"]["id"], self.bob_ids["job"])
        self.assertEqual(search.get_full_file_content(ALICE, self.alice_ids["file"]), "diary")
        self.assertEqual(search.get_full_file_content(BOB, self.bob_ids["file"]), "bob secret")
        with schemas.SessionLocal() as db:
            self.assertEqual(db.get(FileRecord, self.bob_ids["file"]).status, "pending")

    def test_forgetting_deleted_files_leaves_the_other_users_index_alone(self):
        os.remove(self.path)
        self.assertEqual(registry.remove_missing_files(ALICE, [os.path.dirname(self.path)]), 1)
        with schemas.SessionLocal() as db:
            self.assertEqual([f.user_id for f in db.query(FileRecord)], [BOB])

    def test_drive_connection_belongs_to_one_user(self):
        with tempfile.TemporaryDirectory() as folder:
            secrets = Path(folder) / "client_secret.json"
            secrets.write_text("{}", encoding="utf-8")
            self.patch(drive_source, "DRIVE_ENABLED", True)
            self.patch(drive_source, "SECRETS_FILE", secrets)
            self.patch(drive_source, "TOKEN_DIR", Path(folder))
            self.patch(drive_source, "_auth_states", {})
            token = {"token": "bob-drive", "refresh_token": "r", "client_id": "c", "client_secret": "s"}
            (Path(folder) / f"{BOB}.json").write_text(json.dumps(token), encoding="utf-8")

            self.assertEqual(self.call("alice", "GET", "/drive/status").json()["state"], "disconnected")
            self.assertTrue(drive_source.has_drive_authorization(BOB))
            self.assertFalse(drive_source.has_drive_authorization(ALICE))
            with self.assertRaisesRegex(RuntimeError, "disconnected"):
                drive_source._token(ALICE)

            with patch.object(drive_source.requests, "post") as revoke:
                self.call("alice", "POST", "/drive/disconnect")
                revoke.assert_not_called()
            self.assertTrue((Path(folder) / f"{BOB}.json").exists())


class MigrationTests(DatabaseTestCase):
    # What create_all() built before this migration existed.
    OLD_SCHEMA = """
        CREATE TABLE files (id SERIAL PRIMARY KEY, path VARCHAR NOT NULL UNIQUE, filename VARCHAR,
            extension VARCHAR, size_bytes INTEGER, mtime FLOAT, status VARCHAR, indexed_at TIMESTAMP,
            summary TEXT, summary_generated TIMESTAMP);
        CREATE TABLE file_chunks (id SERIAL PRIMARY KEY, file_id INTEGER REFERENCES files (id),
            chunk_index INTEGER, content TEXT, search_vector TSVECTOR, embedding VECTOR(384));
        CREATE TABLE index_jobs (id SERIAL PRIMARY KEY, started_at TIMESTAMP, finished_at TIMESTAMP,
            status VARCHAR, files_processed INTEGER, error_log TEXT);
        CREATE TABLE source_folders (id SERIAL PRIMARY KEY, path VARCHAR NOT NULL UNIQUE, added_at TIMESTAMP);
        CREATE TABLE chat_sessions (id SERIAL PRIMARY KEY, session_id VARCHAR, created_at TIMESTAMP,
            last_interaction_at TIMESTAMP);
        CREATE UNIQUE INDEX ix_chat_sessions_session_id ON chat_sessions (session_id);
        CREATE TABLE conversation_messages (id SERIAL PRIMARY KEY, session_id INTEGER REFERENCES chat_sessions (id),
            role VARCHAR, content TEXT, created_at TIMESTAMP, results_json TEXT);
        INSERT INTO files (path, filename) VALUES ('/old/a.txt', 'a.txt'), ('/old/b.txt', 'b.txt');
        INSERT INTO file_chunks (file_id, content) VALUES (1, 'old text');
        INSERT INTO source_folders (path) VALUES ('/old');
        INSERT INTO chat_sessions (session_id) VALUES ('old-chat');
        INSERT INTO conversation_messages (session_id, content) VALUES (1, 'old message');
    """

    def test_old_data_is_kept_hidden_until_claimed(self):
        with self.engine.begin() as connection:
            connection.execute(text(self.OLD_SCHEMA))
        schemas.init_db()
        schemas.init_db()  # every startup runs it again

        self.assertEqual(search.get_full_file_content(ALICE, 1), "")
        self.assertEqual(local_sources.get_local_status(ALICE)["sources"], [])
        with schemas.SessionLocal.begin() as db:
            db.add(FileRecord(user_id=ALICE, path="/old/b.txt"))  # re-indexed before claiming

        claimed = claim_data.claim_data(ALICE)

        self.assertEqual(claimed, {"files": 1, "source_folders": 1, "chat_sessions": 1, "index_jobs": 0})
        self.assertEqual(search.get_full_file_content(ALICE, 1), "old text")
        self.assertEqual(search.get_full_file_content(BOB, 1), "")
        with schemas.SessionLocal() as db:
            self.assertEqual(db.query(ChatSession).one().user_id, ALICE)
            self.assertEqual(db.query(ConversationMessage).count(), 1)

    def test_migrations_and_models_agree(self):
        from alembic.autogenerate import compare_metadata
        from alembic.migration import MigrationContext

        schemas.init_db()
        with self.engine.connect() as connection:
            differences = compare_metadata(MigrationContext.configure(connection), schemas.Base.metadata)
        self.assertEqual(differences, [])


if __name__ == "__main__":
    unittest.main()
