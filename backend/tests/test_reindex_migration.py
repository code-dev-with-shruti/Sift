"""Files indexed with the old, too long chunks must be indexed again after the upgrade."""

import unittest
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import schemas
from app.db.schemas import FileChunk, FileRecord
from tests.test_isolation import ALICE, DatabaseTestCase

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


class ReindexMigrationTests(DatabaseTestCase):
    def test_indexed_files_are_queued_and_stay_searchable(self):
        config = Config()
        config.set_main_option("script_location", MIGRATIONS.as_posix())
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "0004")
        # Plain SQL, because the model classes describe the newest tables.
        with self.engine.begin() as connection:
            for status in ("embedded", "extracted", "ocr_low_confidence", "error", "pending"):
                connection.execute(
                    text("WITH file AS (INSERT INTO files (user_id, path, status) VALUES (:user, :path, :status)"
                         " RETURNING id) INSERT INTO file_chunks (file_id, chunk_index, content)"
                         " SELECT id, 0, 'zumba' FROM file"),
                    {"user": ALICE, "path": f"/{status}", "status": status},
                )

        schemas.init_db()

        with schemas.SessionLocal() as db:
            statuses = {row.path: row.status for row in db.query(FileRecord)}
            self.assertEqual(db.query(FileChunk).count(), 5)
        self.assertEqual(statuses.pop("/error"), "error")
        self.assertEqual(set(statuses.values()), {"pending"})


if __name__ == "__main__":
    unittest.main()
