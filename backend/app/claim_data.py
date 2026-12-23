# One-off: gives data saved before accounts existed to one user.
# Usage, from backend/: python -m app.claim_data SUPABASE_USER_ID

import argparse
from uuid import UUID

from sqlalchemy import text

from app.db.schemas import SessionLocal, init_db
from app.services import drive_source

# A row is skipped when the user already has their own copy of it.
_CLAIMS = {
    "files": "path",
    "source_folders": "path",
    "chat_sessions": "session_id",
    "index_jobs": None,
}


def claim_data(user_id: str) -> dict[str, int]:
    """Assign every row without an owner to user_id. Returns how many rows moved per table."""
    user_id = str(UUID(user_id))
    claimed = {}
    with SessionLocal.begin() as session:
        for table, key in _CLAIMS.items():
            skip = (
                f" AND {key} NOT IN (SELECT {key} FROM {table} WHERE user_id = :user_id)" if key else ""
            )
            result = session.execute(
                text(f"UPDATE {table} SET user_id = :user_id WHERE user_id IS NULL{skip}"),
                {"user_id": user_id},
            )
            claimed[table] = result.rowcount
    return claimed


def claim_drive_token(user_id: str) -> bool:
    """Move the old shared Drive token to user_id, unless they already connected their own."""
    old = drive_source.PROJECT_ROOT / "drive_token.json"
    new = drive_source._token_file(user_id)
    if not old.exists() or new.exists():
        return False
    new.parent.mkdir(mode=0o700, exist_ok=True)
    old.rename(new)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Give data saved before accounts existed to one user.")
    parser.add_argument("user_id", type=UUID, help="User UID from Supabase > Authentication > Users")
    owner = str(parser.parse_args().user_id)
    init_db()
    for table, count in claim_data(owner).items():
        print(f"{table}: {count} rows assigned")
    print("Drive token moved" if claim_drive_token(owner) else "No Drive token to move")
