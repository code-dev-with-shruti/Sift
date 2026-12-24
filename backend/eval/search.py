"""Measures how well Sift finds files.

    cd backend
    python -m eval.search --update-readme

Indexes eval/corpus into a separate database and runs every query in eval/queries.py through
each search mode. Your own index is never touched. See eval/README.md.
"""

import argparse
import contextlib
import io
import json
import os
import platform
import tempfile
import time
from datetime import date
from pathlib import Path
from unittest.mock import patch

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from eval.corpus import build_corpus
from eval.metrics import ndcg_at_k, percentile, recall_at_k, reciprocal_rank
from eval.queries import HOLDOUT, QUERIES, Query

RESULTS_FILE = Path(__file__).parent / "results.json"
README_FILE = Path(__file__).parent / "README.md"
README_START = "<!-- eval-results:start -->"
README_END = "<!-- eval-results:end -->"

MODES = {
    "vector": "Vector only",
    "keyword": "Keyword only",
    "hybrid": "Hybrid (vector + keyword)",
    "rerank": "Hybrid + file names + reranking",
    "sift": "Sift as shipped (adds the score cutoff)",
}
EVAL_USER = "00000000-0000-0000-0000-000000000000"  # owns the evaluation files


def use_eval_database() -> str:
    """Point Sift at a fresh <your database>_eval database. Call before importing app."""
    load_dotenv()
    configured = os.getenv("DATABASE_URL")
    if not configured:
        raise SystemExit("Set DATABASE_URL in backend/.env first.")
    main_url = make_url(configured)
    eval_url = main_url.set(database=f"{main_url.database}_eval")

    admin = create_engine(main_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        name = admin.dialect.identifier_preparer.quote(eval_url.database)
        connection.execute(text(f"DROP DATABASE IF EXISTS {name}"))
        connection.execute(text(f"CREATE DATABASE {name}"))
    admin.dispose()

    os.environ["DATABASE_URL"] = eval_url.render_as_string(hide_password=False)
    return eval_url.database


def index_corpus(corpus_dir: Path, file_count: int, embed: bool) -> float:
    """Index the corpus with Sift's own pipeline. Returns the seconds it took."""
    from app.db.schemas import FileRecord, SessionLocal, engine, init_db
    from app.services.crawler import crawl_paths
    from app.services.embed_runner import embed_pending_chunks
    from app.services.indexer import process_pending_files

    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    init_db()

    if embed:
        from app.services.embedder import get_embedding_provider

        get_embedding_provider().embed_batch(["warm up"])  # don't time the model loading

    log = io.StringIO()
    start = time.perf_counter()
    with contextlib.redirect_stdout(log):
        crawl_paths(EVAL_USER, [str(corpus_dir)])
        process_pending_files(EVAL_USER)
        if embed:
            embed_pending_chunks(EVAL_USER)
    seconds = time.perf_counter() - start

    wanted = "embedded" if embed else "extracted"
    with SessionLocal() as session:
        ready = session.query(FileRecord).filter_by(status=wanted).count()
    if ready != file_count:
        raise RuntimeError(f"Only {ready} of {file_count} files were indexed.\n{log.getvalue()}")
    return seconds


def run_mode(mode: str, query: str) -> list[dict]:
    """The files found for a query, best first, each with its score. Uses the same functions as the app."""
    from app.core.config import SEARCH_CANDIDATES_K
    from app.services import search
    from app.services.embedder import get_embedding_provider
    from app.services.query_scope import extract_folder_scope

    if mode in ("rerank", "sift"):
        # The app's whole search, minus the LLM summaries, which don't affect ranking.
        with contextlib.ExitStack() as patches:
            patches.enter_context(patch.object(
                search, "attach_summaries", side_effect=lambda user_id, results: results))
            if mode == "rerank":
                patches.enter_context(patch.object(
                    search, "select_relevant_candidates", side_effect=lambda ranked, min_score: ranked))
            return search.search(EVAL_USER, query, include_drive=False)

    folder = extract_folder_scope(query)
    lists = []
    if mode != "keyword":
        vector = get_embedding_provider().embed_batch([query])[0]
        lists.append(search.dense_search(EVAL_USER, vector, SEARCH_CANDIDATES_K, folder))
    if mode != "vector":
        lists.append(search.keyword_search(EVAL_USER, query, SEARCH_CANDIDATES_K, folder))
    chunks = lists[0] if len(lists) == 1 else search.reciprocal_rank_fusion(lists)
    best_chunks = {}
    for chunk in chunks:
        best_chunks.setdefault(chunk["file_id"], chunk)
    return list(best_chunks.values())


def run_queries(mode: str, corpus_dir: Path, files: list[str]) -> dict[str, dict]:
    from app.db.schemas import FileRecord, SessionLocal
    from app.services.registry import canonical_path

    # Sift stores Windows paths in lower case, so look the original names up again.
    original_name = {canonical_path(str(corpus_dir / file)): file for file in files}
    with SessionLocal() as session:
        relative_path = {row.id: original_name[row.path] for row in session.query(FileRecord)}

    run_mode(mode, "warm up")  # the first call loads the models
    outcomes = {}
    for query in QUERIES:
        start = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):  # the app prints a line per search
            found = run_mode(mode, query.text)[:10]
        elapsed_ms = (time.perf_counter() - start) * 1000
        outcomes[query.id] = {
            "ms": round(elapsed_ms, 1),
            "top10": [relative_path[item["file_id"]] for item in found],
            "scores": [round(float(item["score"]), 3) for item in found],
        }
    return outcomes


def score(outcomes: dict[str, dict], queries: list[Query]) -> dict:
    answerable = [q for q in queries if q.answerable]
    no_answer = [q for q in queries if not q.answerable]

    def mean(metric) -> float:
        return sum(metric(outcomes[q.id]["top10"], q.expected) for q in answerable) / len(answerable)

    times = [outcomes[q.id]["ms"] for q in queries]
    return {
        "recall@1": mean(lambda ranked, expected: recall_at_k(ranked, expected, 1)),
        "recall@5": mean(lambda ranked, expected: recall_at_k(ranked, expected, 5)),
        "mrr@10": mean(reciprocal_rank),
        "ndcg@10": mean(ndcg_at_k),
        "no_answer_rejected": sum(not outcomes[q.id]["top10"] for q in no_answer),
        "no_answer_total": len(no_answer),
        "answerable_total": len(answerable),
        "files_returned": sum(len(outcomes[q.id]["top10"]) for q in queries) / len(queries),
        "p50_ms": percentile(times, 50),
        "p95_ms": percentile(times, 95),
    }


def results_table(scores: dict[str, dict]) -> str:
    lines = [
        "| Search mode | Recall in the first result | Recall in the first five results | Mean reciprocal rank "
        "| Normalized discounted cumulative gain | No-answer queries rejected | Files returned "
        "| Median search time (milliseconds) | 95th percentile search time (milliseconds) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for mode, label in MODES.items():
        s = scores.get(mode)
        if s is None:
            lines.append(f"| {label} | not measured yet | | | | | | | |")
            continue
        lines.append(
            f"| {label} | {s['recall@1']:.1%} | {s['recall@5']:.1%} | {s['mrr@10']:.3f} "
            f"| {s['ndcg@10']:.3f} | {s['no_answer_rejected']} of {s['no_answer_total']} "
            f"| {s['files_returned']:.1f} "
            f"| {s['p50_ms']:.0f} | {s['p95_ms']:.0f} |"
        )
    return "\n".join(lines)


def readme_section(report: dict) -> str:
    setup = report["setup"]
    counts = next(iter(report["all"].values()))
    held_out = next(iter(report["holdout"].values()))
    return "\n\n".join([
        f"All {counts['answerable_total']} queries with an answer, plus "
        f"{counts['no_answer_total']} with none:",
        results_table(report["all"]),
        f"Only the {held_out['answerable_total'] + held_out['no_answer_total']} held-out queries, "
        "which are not used for tuning:",
        results_table(report["holdout"]),
        "\"Files returned\" is the average number of files a query brings back, 10 at most.",
        f"Measured on {report['date']} with {setup['files']} files on {setup['machine']}."
        f"{setup['indexing']}",
    ])


def update_readme(report: dict) -> None:
    readme = README_FILE.read_text(encoding="utf-8")
    before, start, rest = readme.partition(README_START)
    _, end, after = rest.partition(README_END)
    if not start or not end:
        raise SystemExit(f"eval/README.md needs {README_START} and {README_END} around the results.")
    README_FILE.write_text(
        f"{before}{start}\n{readme_section(report)}\n{end}{after}", encoding="utf-8", newline="\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure how well Sift finds files.")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES), metavar="MODE",
                        help=f"only run these: {', '.join(MODES)}")
    parser.add_argument("--update-readme", action="store_true",
                        help="also write the results tables into eval/README.md")
    args = parser.parse_args()

    database = use_eval_database()
    embed = set(args.modes) != {"keyword"}
    with tempfile.TemporaryDirectory(prefix="sift-eval-") as folder:
        corpus_dir = Path(folder).resolve()
        files = build_corpus(corpus_dir)
        missing = {path for q in QUERIES for path in q.expected} - set(files)
        if missing:
            raise SystemExit(f"queries.py expects files that are not in the corpus: {sorted(missing)}")

        print(f"Indexing {len(files)} files into the {database} database...")
        seconds = index_corpus(corpus_dir, len(files), embed)

        modes = [mode for mode in MODES if mode in args.modes]
        outcomes = {}
        for mode in modes:
            print(f"Running {len(QUERIES)} queries: {MODES[mode]}")
            outcomes[mode] = run_queries(mode, corpus_dir, files)

    from app.core.config import EMBEDDING_MODEL_NAME, RERANK_MODEL_NAME, SEARCH_MIN_SCORE

    held_out = [q for q in QUERIES if q.id in HOLDOUT]
    report = {
        "date": date.today().isoformat(),
        "setup": {
            "files": len(files),
            "machine": f"{platform.system()}, {os.cpu_count()} processor threads",
            "indexing": f" Indexing took {seconds:.1f} seconds." if embed else "",
            "embedding_model": EMBEDDING_MODEL_NAME if embed else None,
            "rerank_model": RERANK_MODEL_NAME if {"rerank", "sift"} & set(modes) else None,
            "min_score": SEARCH_MIN_SCORE,
        },
        "all": {mode: score(outcomes[mode], QUERIES) for mode in modes},
        "holdout": {mode: score(outcomes[mode], held_out) for mode in modes},
        "queries": [
            {"id": q.id, "text": q.text, "expected": sorted(q.expected),
             "results": {mode: outcomes[mode][q.id] for mode in modes}}
            for q in QUERIES
        ],
    }
    RESULTS_FILE.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"\n{results_table(report['all'])}\n\nEvery query and what came back: {RESULTS_FILE}")
    if args.update_readme:
        update_readme(report)
        print(f"Updated {README_FILE}")


if __name__ == "__main__":
    main()
