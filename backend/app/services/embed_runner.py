import argparse
import time
from app.db.schemas import SessionLocal, FileRecord, FileChunk
from app.services.embedder import get_embedding_provider
from app.core.config import EMBEDDING_BATCH_SIZE


def embed_pending_chunks(user_id: str):
    session = SessionLocal()
    try:
        chunks_to_embed = (
            session.query(FileChunk)
            .join(FileRecord)
            .filter(FileRecord.user_id == user_id, FileChunk.embedding.is_(None))
            .all()
        )
        total = len(chunks_to_embed)

        if total == 0:
            print("No chunks pending embedding.")
            return

        provider = get_embedding_provider()
        print(f"Embedding {total} chunks in batches of {EMBEDDING_BATCH_SIZE}...\n")

        start_time = time.time()
        processed = 0

        for i in range(0, total, EMBEDDING_BATCH_SIZE):
            batch = chunks_to_embed[i:i + EMBEDDING_BATCH_SIZE]
            texts = [chunk.content for chunk in batch]

            vectors = provider.embed_batch(texts)

            for chunk, vector in zip(batch, vectors):
                chunk.embedding = vector

            session.commit()
            processed += len(batch)

            elapsed = time.time() - start_time
            rate = processed / elapsed if elapsed > 0 else 0
            remaining = (total - processed) / rate if rate > 0 else 0
            print(f"[{processed}/{total}] ({elapsed:.0f}s elapsed) "
                  f"~{remaining:.0f}s remaining")

        print("\nUpdating file statuses...")
        files_with_chunks = session.query(FileRecord).filter(
            FileRecord.user_id == user_id,
            FileRecord.status.in_(["extracted", "ocr_low_confidence"])
        ).all()

        updated = 0
        for file_record in files_with_chunks:
            chunks = session.query(FileChunk).filter_by(file_id=file_record.id).all()
            if chunks and all(c.embedding is not None for c in chunks):
                file_record.status = "embedded"
                updated += 1

        session.commit()

        total_time = time.time() - start_time
        print(f"\nEmbedding complete in {total_time/60:.1f} min. "
              f"{processed} chunks embedded, {updated} files marked as embedded.")
    finally:
        session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-id", required=True)
    embed_pending_chunks(parser.parse_args().user_id)
