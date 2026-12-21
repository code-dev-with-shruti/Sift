from datetime import time

from sqlalchemy import text
from app.db.schemas import FileChunk, FileRecord, SessionLocal
from app.services.embedder import get_embedding_provider
from app.core.config import SEARCH_CANDIDATES_K, SEARCH_TOP_K, RERANK_MODEL_NAME, SEARCH_MIN_SCORE
from app.services.llm import summarize_file
from datetime import datetime
import time # to see how the caching functionality is working, we can add a timestamp to the summary_generated field in the database. This will allow us to track when the summary was last generated and determine if it needs to be updated or not.

def dense_search(query_vector: list[float], limit: int) -> list[dict]:
    session = SessionLocal()
    result = session.execute(
        text("""
            SELECT fc.id AS chunk_id, fc.file_id, fc.content,
                   1 - (fc.embedding <=> CAST(:qvec AS vector)) AS score
            FROM file_chunks fc
            WHERE fc.embedding IS NOT NULL
            ORDER BY fc.embedding <=> CAST(:qvec AS vector)
            LIMIT :limit
        """),
        {"qvec": str(query_vector), "limit": limit}
    )
    rows = [dict(row._mapping) for row in result]
    session.close()
    return rows


def keyword_search(query: str, limit: int) -> list[dict]:
    session = SessionLocal()
    result = session.execute(
        text("""
            SELECT fc.id AS chunk_id, fc.file_id, fc.content,
                   ts_rank(fc.search_vector, plainto_tsquery('english', :query)) AS score
            FROM file_chunks fc
            WHERE fc.search_vector @@ plainto_tsquery('english', :query)
            ORDER BY score DESC
            LIMIT :limit
        """),
        {"query": query, "limit": limit}
    )
    rows = [dict(row._mapping) for row in result]
    session.close()
    return rows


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


def enrich_with_filenames(candidates: list[dict]) -> list[dict]:
    if not candidates:
        return candidates

    session = SessionLocal()
    file_ids = list({c["file_id"] for c in candidates})

    rows = session.execute(
        text("SELECT id, filename FROM files WHERE id = ANY(:ids)"),
        {"ids": file_ids}
    )
    filename_map = {row.id: row.filename for row in rows}
    session.close()

    for c in candidates:
        c["filename"] = filename_map.get(c["file_id"], "")

    return candidates

def rerank(query: str, candidates: list[dict], top_k: int) -> list[dict]:
    if not candidates:
        return []

    reranker = get_reranker()
    pairs = [[query, f"{c['filename']} {c['content']}"] for c in candidates]
    scores = reranker.predict(pairs)

    for candidate, score in zip(candidates, scores):
        candidate["rerank_score"] = float(score)

    reranked = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)
    return reranked[:top_k]


def select_relevant_candidates(reranked: list[dict], min_score: float) -> list[dict]:
    relevant = [candidate for candidate in reranked if candidate["rerank_score"] >= min_score]
    if not relevant and reranked:
        return reranked[:1]
    return relevant


def group_by_file(chunks: list[dict]) -> list[dict]:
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
            text("SELECT filename, path, extension FROM files WHERE id = :id"),
            {"id": file_id}
        ).first()
        if file_row:
            results.append({
                "file_id": file_id,
                "filename": file_row.filename,
                "path": file_row.path,
                "extension": file_row.extension,
                "snippet": seen_files[file_id]["content"][:300],
                "score": seen_files[file_id].get("rerank_score", seen_files[file_id].get("score")),
            })
    session.close()
    return results

def attach_summaries(results: list[dict]) -> list[dict]:
    session = SessionLocal()
    try:
        for item in results:
            file_row = session.query(FileRecord).filter_by(id=item["file_id"]).first()
            if file_row is None:
                continue  # file was removed from the index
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

def get_full_file_content(file_id: int) -> str:
    session = SessionLocal()
    chunks = session.query(FileChunk).filter_by(file_id = file_id).order_by(FileChunk.chunk_index).all()
    joined_content = " ".join(chunk.content for chunk in chunks)

    session.close()
    return joined_content


def search(query: str) -> list[dict]:
    embedder = get_embedding_provider()
    query_vector = embedder.embed_batch([query])[0]

    dense_results = dense_search(query_vector, SEARCH_CANDIDATES_K)
    keyword_results = keyword_search(query, SEARCH_CANDIDATES_K)

    fused = reciprocal_rank_fusion([dense_results, keyword_results])
    top_candidates = fused[:SEARCH_CANDIDATES_K]

    top_candidates = enrich_with_filenames(top_candidates)
    reranked = rerank(query, top_candidates, SEARCH_TOP_K)
    relevant = select_relevant_candidates(reranked, SEARCH_MIN_SCORE)

    results = group_by_file(relevant)
    if len(results)>1:
    #     for item in results:
    #         item["summary"] = summarize_file(item["filename"], item["snippet"])
        start = time.time()
        results = attach_summaries(results)
        elapsed = time.time() - start
        print(f"Summarization took {elapsed:.2f}seconds for {len(results)} results")
    return results


if __name__ == "__main__":
    import sys
    q = sys.argv[1] if len(sys.argv) > 1 else "test query"
    results = search(q)
    for r in results:
        print(f"[{r['score']:.3f}] {r['filename']} — {r['snippet'][:100]}...")
        if "summary" in r:
            print(f"Summary:{r['summary']}")
        print(f"Snippet:{r['snippet'][:100]}...")
        