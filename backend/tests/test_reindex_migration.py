"""Files indexed with the old, too long chunks must be indexed again after the upgrade."""

import unittest
from pathlib import Path

from alembic import command
from alembic.config import Config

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
        with schemas.SessionLocal.begin() as db:
            for status in ("embedded", "extracted", "ocr_low_confidence", "error", "pending"):
                file = FileRecord(user_id=ALICE, path=f"/{status}", status=status)
                file.chunks = [FileChunk(chunk_index=0, content="zumba")]
                db.add(file)

        schemas.init_db()

        with schemas.SessionLocal() as db:
            statuses = {row.path: row.status for row in db.query(FileRecord)}
            self.assertEqual(db.query(FileChunk).count(), 5)
        self.assertEqual(statuses.pop("/error"), "error")
        self.assertEqual(set(statuses.values()), {"pending"})


if __name__ == "__main__":
    unittest.main()
