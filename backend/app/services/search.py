import re
import time
from datetime import datetime

from sqlalchemy import text
from app.db.schemas import FileChunk, FileRecord, SessionLocal
from app.services.embedder import get_embedding_provider
from app.core.config import (
    SEARCH_CANDIDATES_K, SEARCH_TOP_K, RERANK_MODEL_NAME, SEARCH_MIN_SCORE, DRIVE_ENABLED,
)
from app.services.confidential import must_stay_private
from app.services.guardrails import excerpt, trim_cut_end, trim_cut_start
from app.services.llm import summarize_file
from app.services.query_scope import extract_folder_scope, is_name_match, search_terms

_CODE_INTENT = re.compile(
    r"\b(?:code|source|program|class|method|function|implementation|"
    r"calculat(?:e|es|ed|ing|ion))\b",
    re.IGNORECASE,
)
_JAVA_SOURCE_BOOST = 2.5
_NAME_MATCH_BOOST = 3.0  # on top of at least 0, so a named file beats a weak match on content
SNIPPET_CHARS = 300


def _folder_path_parameters(folder_name: str | None) -> dict:
    if not folder_name:
        return {"windows_folder_segment": None, "posix_folder_segment": None}
    name = folder_name.strip().lower().replace("/", "").replace("\\", "")
    return {
        "windows_folder_segment": f"\\{name}\\",
        "posix_folder_segment": f"/{name}/",
    }


def dense_search(
    user_id: str, query_vector: list[float], limit: int, folder_name: str | None = None
) -> list[dict]:
    session = SessionLocal()
    result = session.execute(
        text("""
            SELECT fc.id AS chunk_id, fc.file_id, fc.content, f.extension,
                   1 - (fc.embedding <=> CAST(:qvec AS vector)) AS score
            FROM file_chunks fc
            JOIN files f ON f.id = fc.file_id
            WHERE f.user_id = :user_id
              AND fc.embedding IS NOT NULL
              AND (
                    :windows_folder_segment IS NULL
                    OR POSITION(:windows_folder_segment IN LOWER(f.path)) > 0
                    OR POSITION(:posix_folder_segment IN LOWER(f.path)) > 0
              )
            ORDER BY fc.embedding <=> CAST(:qvec AS vector)
            LIMIT :limit
        """),
        {
            "user_id": user_id,
            "qvec": str(query_vector),
            "limit": limit,
            **_folder_path_parameters(folder_name),
        }
    )
    rows = [dict(row._mapping) for row in result]
    session.close()
    return rows


# plainto_tsquery joins words with AND, so a chunk would need every word of a sentence such
# as "find the file that shows average marks". OR keeps partial matches; ts_rank puts chunks
# that contain more of the words first.
_KEYWORD_QUERY_SQL = "replace(plainto_tsquery('english', :query)::text, ' & ', ' | ')::tsquery"


def keyword_search(
    user_id: str, query: str, limit: int, folder_name: str | None = None
) -> list[dict]:
    session = SessionLocal()
    result = session.execute(
        text(f"""
            SELECT fc.id AS chunk_id, fc.file_id, fc.content, f.extension,
                   ts_rank(fc.search_vector, {_KEYWORD_QUERY_SQL}) AS score
            FROM file_chunks fc
            JOIN files f ON f.id = fc.file_id
            WHERE f.user_id = :user_id
              AND fc.search_vector @@ {_KEYWORD_QUERY_SQL}
              AND (
                    :windows_folder_segment IS NULL
                    OR POSITION(:windows_folder_segment IN LOWER(f.path)) > 0
                    OR POSITION(:posix_folder_segment IN LOWER(f.path)) > 0
              )
            ORDER BY score DESC, f.path, fc.chunk_index
            LIMIT :limit
        """),
        {
            "user_id": user_id,
            "query": query,
            "limit": limit,
            **_folder_path_parameters(folder_name),
        }
    )
    rows = [dict(row._mapping) for row in result]
    session.close()
    return rows


def name_search(
    user_id: str, terms: list[str], limit: int, folder_name: str | None = None
) -> list[dict]:
    """Files the query names (see is_name_match), including files without any readable text."""
    if not terms:
        return []
    session = SessionLocal()
    result = session.execute(
        text("""
            SELECT fc.id AS chunk_id, f.id AS file_id, COALESCE(fc.content, '') AS content,
                   f.extension, f.filename
            FROM files f
            LEFT JOIN file_chunks fc ON fc.file_id = f.id AND fc.chunk_index = 0
            WHERE f.user_id = :user_id
              AND LOWER(f.filename) LIKE ANY(:patterns)
              AND (
                    :windows_folder_segment IS NULL
                    OR POSITION(:windows_folder_segment IN LOWER(f.path)) > 0
                    OR POSITION(:posix_folder_segment IN LOWER(f.path)) > 0
              )
            ORDER BY f.mtime DESC
        """),
        {
            "user_id": user_id,
            "patterns": [f"%{term[:4]}%" for term in terms],  # a rough filter; is_name_match decides
            **_folder_path_parameters(folder_name),
        }
    )
    rows = [dict(row._mapping) for row in result if is_name_match(terms, row.filename)]
    session.close()
    return rows[:limit]


def reciprocal_rank_fusion(result_lists: list[list[dict]], k: int = 60) -> list[dict]:
    scores = {}
    chunk_data = {}

    for results in result_lists:
        for rank, item in enumerate(results):
            chunk_id = item["chunk_id"]
            scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (k + rank + 1)
            chunk_data[chunk_id] = item

    merged = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [chunk_data[chunk_id] for chunk_id, _ in merged]


_reranker = None

def get_reranker():
    global _reranker
    if _reranker is None:
        from sentence_transformers import CrossEncoder
        print(f"Loading reranker model: {RERANK_MODEL_NAME} ...")
        _reranker = CrossEncoder(RERANK_MODEL_NAME)
    return _reranker


def enrich_with_filenames(user_id: str, candidates: list[dict]) -> list[dict]:
    if not candidates:
        return candidates

    session = SessionLocal()
    file_ids = list({c["file_id"] for c in candidates})

    rows = session.execute(
        text("SELECT id, filename FROM files WHERE user_id = :user_id AND id = ANY(:ids)"),
        {"user_id": user_id, "ids": file_ids}
    )
    filename_map = {row.id: row.filename for row in rows}
    session.close()

    for c in candidates:
        c["filename"] = filename_map.get(c["file_id"], "")

    return candidates


def rerank(query: str, candidates: list[dict], top_k: int | None = None) -> list[dict]:
    if not candidates:
        return []

    reranker = get_reranker()
    pairs = [[query, f"{c['filename']} {c['content']}"] for c in candidates]
    scores = reranker.predict(pairs)
    code_intent = bool(_CODE_INTENT.search(query))
    terms = search_terms(query)

    for candidate, score in zip(candidates, scores):
        adjusted_score = float(score)
        if code_intent and (candidate.get("extension") or "").casefold() == ".java":
            adjusted_score += _JAVA_SOURCE_BOOST
        # The reranker judges text, so it scores a file low when only the name matches.
        if is_name_match(terms, candidate["filename"]):
            adjusted_score = max(adjusted_score, 0.0) + _NAME_MATCH_BOOST
        candidate["rerank_score"] = adjusted_score

    reranked = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)
    return reranked[:top_k]


def select_relevant_candidates(reranked: list[dict], min_score: float) -> list[dict]:
    return [candidate for candidate in reranked if candidate["rerank_score"] >= min_score]


def group_by_file(user_id: str, chunks: list[dict]) -> list[dict]:
    session = SessionLocal()
    seen_files = {}
    ordered_file_ids = []

    for chunk in chunks:
        file_id = chunk["file_id"]
        if file_id not in seen_files:
            seen_files[file_id] = chunk
            ordered_file_ids.append(file_id)

    results = []
    for file_id in ordered_file_ids:
        file_row = session.execute(
            text("SELECT filename, path, extension FROM files WHERE user_id = :user_id AND id = :id"),
            {"user_id": user_id, "id": file_id}
        ).first()
        if file_row:
            results.append({
                "file_id": file_id,
                "filename": file_row.filename,
                "path": file_row.path,
                "extension": file_row.extension,
                "snippet": excerpt(seen_files[file_id]["content"], SNIPPET_CHARS),
                "score": seen_files[file_id].get("rerank_score", seen_files[file_id].get("score")),
                "source": "local",
            })
    session.close()
    return results


def is_kept_private(user_id: str, file_id: int) -> bool:
    """Whether a file must never be sent to the AI model. Checked once, until the file changes."""
    session = SessionLocal()
    try:
        file_row = session.query(FileRecord).filter_by(id=file_id, user_id=user_id).first()
        if file_row is None:
            return True
        if file_row.kept_private is None:
            try:
                private = must_stay_private(file_row.filename or "", get_full_file_content(user_id, file_id))
            except Exception as e:
                print(f"[guardrails] could not check {file_row.filename}, so it is kept private: {e}")
                return True
            if file_row.status == "pending":
                return private  # its text is about to be replaced, so check again after that
            file_row.kept_private = private
            if private:
                file_row.summary = None
                file_row.summary_generated = None
            session.commit()
        return file_row.kept_private
    finally:
        session.close()


def mark_private(user_id: str, results: list[dict]) -> list[dict]:
    for item in results:
        if item.get("source") != "drive":
            item["kept_private"] = is_kept_private(user_id, item["file_id"])
    return results


def attach_summaries(user_id: str, results: list[dict]) -> list[dict]:
    session = SessionLocal()
    try:
        for item in results:
            if item.get("source") == "drive":
                continue  # Drive ids are strings, and Drive snippets are not sent to the LLM
            if is_kept_private(user_id, item["file_id"]):
                continue
            file_row = session.query(FileRecord).filter_by(id=item["file_id"], user_id=user_id).first()
            if file_row is None:
                continue  # file was removed from the index
            if not item["snippet"]:
                continue  # found by name only, so there is no text to summarize
            if file_row.summary:
                item["summary"] = file_row.summary  # cached, no API call
                continue
            try:
                summary = summarize_file(item["filename"], item["snippet"])
            except Exception as e:
                print(f"[summarize] failed for {item['filename']}: {e}")
                continue  # skip this file; nothing bad gets cached
            item["summary"] = summary
            file_row.summary = summary
            file_row.summary_generated = datetime.utcnow()
            session.commit()  # saved immediately, so a later failure can't lose it
    finally:
        session.close()
    return results


def get_full_file_content(user_id: str, file_id: int) -> str:
    session = SessionLocal()
    chunks = (
        session.query(FileChunk)
        .join(FileRecord)
        .filter(FileRecord.user_id == user_id, FileChunk.file_id == file_id)
        .order_by(FileChunk.chunk_index)
        .all()
    )
    # A chunk can end or start in the middle of an ID number. Its neighbour repeats those words in full.
    pieces = []
    for index, chunk in enumerate(chunks):
        piece = chunk.content
        if index > 0:
            piece = trim_cut_start(piece)
        if index < len(chunks) - 1:
            piece = trim_cut_end(piece)
        pieces.append(piece)
    joined_content = " ".join(pieces)
    session.close()
    return joined_content


def count_java_files_in_folder(user_id: str, folder_name: str) -> dict[str, int]:
    path_parameters = _folder_path_parameters(folder_name)
    session = SessionLocal()
    try:
        row = session.execute(
            text("""
                SELECT COUNT(*) AS total,
                       COUNT(*) FILTER (WHERE status = 'embedded') AS indexed
                FROM files
                WHERE user_id = :user_id
                  AND extension = '.java'
                  AND (
                        POSITION(:windows_folder_segment IN LOWER(path)) > 0
                        OR POSITION(:posix_folder_segment IN LOWER(path)) > 0
                  )
            """),
            {"user_id": user_id, **path_parameters},
        ).one()
        return {"total": row.total, "indexed": row.indexed}
    finally:
        session.close()


def search(
    user_id: str,
    query: str,
    include_drive: bool = DRIVE_ENABLED,
    folder_name: str | None = None,
) -> list[dict]:
    folder_name = folder_name or extract_folder_scope(query)
    embedder = get_embedding_provider()
    query_vector = embedder.embed_batch([query])[0]

    dense_results = dense_search(user_id, query_vector, SEARCH_CANDIDATES_K, folder_name)
    keyword_results = keyword_search(user_id, query, SEARCH_CANDIDATES_K, folder_name)

    fused = reciprocal_rank_fusion([dense_results, keyword_results])
    named = name_search(user_id, search_terms(query), SEARCH_TOP_K, folder_name)
    candidates = enrich_with_filenames(user_id, fused[:SEARCH_CANDIDATES_K] + named)

    if include_drive and not folder_name:
        from app.services.drive_source import drive_candidates_sync, has_drive_authorization

        if has_drive_authorization(user_id):
            candidates += drive_candidates_sync(user_id, query)

    # local and Drive candidates are scored together by the same reranker
    reranked = rerank(query, candidates)
    relevant = select_relevant_candidates(reranked, SEARCH_MIN_SCORE)
    if reranked and not relevant:
        best = reranked[0]
        print(f"No result reached SEARCH_MIN_SCORE={SEARCH_MIN_SCORE}. "
              f"Closest: {best['filename']} ({best['rerank_score']:.2f})")

    local = [c for c in relevant if c.get("source") != "drive"]
    drive = [c for c in relevant if c.get("source") == "drive"]

    results = group_by_file(user_id, local)
    results += [{
        "file_id": c["file_id"],
        "filename": c["filename"],
        "path": c["path"],
        "extension": c["extension"],
        "snippet": excerpt(c["content"], SNIPPET_CHARS),
        "score": c["rerank_score"],
        "source": "drive",
    } for c in drive]
    results.sort(key=lambda r: r["score"], reverse=True)
    results = results[:SEARCH_TOP_K]  # counted in files: one long file can have many matching chunks

    results = mark_private(user_id, results)
    if len(results) > 1:
        start = time.time()
        results = attach_summaries(user_id, results)
        elapsed = time.time() - start
        print(f"Summarization took {elapsed:.2f} seconds for {len(results)} results")
    return results


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        sys.exit("usage: python -m app.services.search SUPABASE_USER_ID [QUERY]")
    q = sys.argv[2] if len(sys.argv) > 2 else "test query"
    results = search(sys.argv[1], q)
    for r in results:
        print(f"[{r['score']:.3f}] ({r['source']}) {r['filename']}")
        if "summary" in r:
            print(f"  Summary: {r['summary']}")
        print(f"  Snippet: {r['snippet'][:100]}...")