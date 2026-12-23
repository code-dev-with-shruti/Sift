"""One file on disk must be one row, however its path is written."""

import importlib.util
import ntpath
import posixpath
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.db import schemas
from app.db.schemas import FileChunk, FileRecord
from app.services import registry
from tests.test_isolation import ALICE, BOB, DatabaseTestCase

# As saved by `python -m app.services.crawler` and by the "Index folders" button.
FROM_COMMAND = r"C:\Users\Me/Pictures\Screenshots\Zumba Fiesta.png"
FROM_BUTTON = r"c:\users\me\pictures\screenshots\Zumba Fiesta.png"
CANONICAL = r"c:\users\me\pictures\screenshots\zumba fiesta.png"

WINDOWS = SimpleNamespace(path=ntpath)
MIGRATION = Path(__file__).resolve().parents[1] / "migrations/versions/0004_one_path_per_file.py"


def load_migration():
    spec = importlib.util.spec_from_file_location("migration_0004", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CanonicalPathTests(unittest.TestCase):
    def test_windows_spellings_of_one_file_are_equal(self):
        with patch.object(registry, "os", WINDOWS):
            self.assertEqual(registry.canonical_path(FROM_COMMAND), CANONICAL)
            self.assertEqual(registry.canonical_path(FROM_BUTTON), CANONICAL)


class DuplicateFileTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        schemas.init_db()

    def add(self, user_id, path, status="embedded", mtime=1.0):
        with schemas.SessionLocal.begin() as db:
            file = FileRecord(user_id=user_id, path=path, status=status, mtime=mtime)
            file.chunks = [FileChunk(chunk_index=0, content="zumba")]
            db.add(file)
            db.flush()
            return file.id

    def files(self):
        with schemas.SessionLocal() as db:
            return {row.id: (row.user_id, row.path) for row in db.query(FileRecord)}

    def merge(self, path_module=ntpath):
        with self.engine.begin() as connection:
            load_migration().merge_duplicate_files(connection, path_module)

    def test_indexing_both_ways_saves_one_file(self):
        with patch.object(registry, "os", WINDOWS):
            for path in (FROM_COMMAND, FROM_BUTTON, FROM_COMMAND):
                registry.upsert_file(ALICE, path, "Zumba Fiesta.png", ".png", 1, 1.0)
        self.assertEqual(list(self.files().values()), [(ALICE, CANONICAL)])

    def test_migration_keeps_one_searchable_copy_and_its_chunks(self):
        self.add(ALICE, FROM_COMMAND, status="error", mtime=9.0)
        kept = self.add(ALICE, FROM_BUTTON)
        self.merge()
        self.merge()  # running it again changes nothing
        self.assertEqual(self.files(), {kept: (ALICE, CANONICAL)})
        with schemas.SessionLocal() as db:
            self.assertEqual([chunk.file_id for chunk in db.query(FileChunk)], [kept])

    def test_migration_can_reuse_the_path_of_a_deleted_copy(self):
        self.add(ALICE, CANONICAL, mtime=1.0)
        newer = self.add(ALICE, FROM_COMMAND, mtime=2.0)
        self.merge()
        self.assertEqual(self.files(), {newer: (ALICE, CANONICAL)})

    def test_migration_merges_files_that_are_not_claimed_yet(self):
        first = self.add(None, FROM_COMMAND)
        self.add(None, FROM_BUTTON)
        self.merge()
        self.assertEqual(self.files(), {first: (None, CANONICAL)})

    def test_migration_keeps_other_users_and_other_folders(self):
        alice = self.add(ALICE, FROM_COMMAND)
        bob = self.add(BOB, FROM_BUTTON)
        copy = self.add(ALICE, r"C:\Users\Me\Desktop\Zumba Fiesta.png")
        self.merge()
        self.assertEqual(self.files(), {
            alice: (ALICE, CANONICAL),
            bob: (BOB, CANONICAL),
            copy: (ALICE, r"c:\users\me\desktop\zumba fiesta.png"),
        })

    def test_migration_leaves_paths_from_another_system_alone(self):
        first, second = self.add(ALICE, FROM_COMMAND), self.add(ALICE, FROM_BUTTON)
        self.merge(posixpath)
        self.assertEqual(self.files(), {first: (ALICE, FROM_COMMAND), second: (ALICE, FROM_BUTTON)})


if __name__ == "__main__":
    unittest.main()
