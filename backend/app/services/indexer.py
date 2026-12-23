import argparse
import time
from app.db.schemas import SessionLocal, FileRecord, FileChunk
from app.services.extractor import extract_file
from app.services.chunker import chunk_text


def process_pending_files(user_id: str):
    session = SessionLocal()
    try:
        pending_files = session.query(FileRecord).filter_by(user_id=user_id, status="pending").all()

        total = len(pending_files)
        processed = 0
        errored = 0
        start_time = time.time()

        print(f"Starting extraction for {total} pending files...\n")

        for i, file_record in enumerate(pending_files, start=1):
            elapsed = time.time() - start_time
            print(f"[{i}/{total}] ({elapsed:.0f}s elapsed) Processing: {file_record.filename}")

            result = extract_file(file_record.path, file_record.extension)

            if result.status == "error":
                file_record.status = "error"
                errored += 1
                print(f"    -> ERROR: {result.error}")
                session.commit()
                continue

            session.query(FileChunk).filter_by(file_id=file_record.id).delete()

            chunks = chunk_text(result.text)
            for idx, chunk_content in enumerate(chunks):
                session.add(FileChunk(
                    file_id=file_record.id,
                    chunk_index=idx,
                    content=chunk_content,
                ))

            file_record.status = result.status
            processed += 1

            status_note = ""
            if result.status == "ocr_low_confidence":
                if result.ocr_confidence is not None:
                    status_note = f" (low OCR confidence: {result.ocr_confidence:.2f})"
                else:
                    status_note = " (low OCR confidence)"
            print(f"    -> OK: {len(chunks)} chunks{status_note}")

            session.commit()

            if i % 50 == 0:
                elapsed = time.time() - start_time
                rate = i / elapsed if elapsed > 0 else 0
                remaining = (total - i) / rate if rate > 0 else 0
                print(f"\n--- Progress: {i}/{total} | {processed} ok, {errored} errors | "
                      f"~{remaining/60:.1f} min remaining ---\n")

        total_time = time.time() - start_time
        print(f"\nExtraction complete in {total_time/60:.1f} min. "
              f"{processed} files processed, {errored} errors.")
    finally:
        session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-id", required=True)
    process_pending_files(parser.parse_args().user_id)
