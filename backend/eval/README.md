# Search evaluation

The masking and confidential-file checks (`eval.masking`, `eval.confidential`) are described in the [project README](../../README.md#guardrails-for-private-information). This page covers the search evaluation, `eval.search`.

It checks whether Sift puts the right file near the top, and whether it says "nothing found" when the file doesn't exist.

## Run it

You need the backend installed and `DATABASE_URL` set in `backend/.env`. From the `backend` directory:

```powershell
..\.venv\Scripts\python.exe -m eval.search --update-readme
```

This indexes the sample files, runs 50 queries through five search modes, writes every result to `eval/results.json` and updates the tables in the project README. The first run downloads the two search models. No LLM or API key is used.

It works in a separate database named after yours with `_eval` added, for example `sift_eval`, which is deleted and rebuilt on every run. Your own index is not touched. The database user needs permission to create databases.

To run only some modes: `--modes vector keyword`. The choices are `vector`, `keyword`, `hybrid`, `rerank` and `sift`.

## Tune the settings

```powershell
..\.venv\Scripts\python.exe -m eval.tune
```

This tries every combination of score cutoff (`SEARCH_MIN_SCORE`) and number of reranked candidates (`SEARCH_CANDIDATES_K`), and prints how many development queries each one gets right. The held-out queries only check the chosen pair. It changes no settings. The sample is small, about 60 files, so a real library needs more candidates than the lowest number that works here.

## What is compared

| Mode | What it does |
| --- | --- |
| `vector` | Finds chunks whose meaning is closest to the query |
| `keyword` | PostgreSQL full-text search |
| `hybrid` | Merges both lists with reciprocal rank fusion |
| `rerank` | The app's own `search()` without its score cutoff: hybrid plus files whose name matches, rescored by a cross-encoder |
| `sift` | The same, dropping results below `SEARCH_MIN_SCORE`. This is what you see in the app |

`rerank` and `sift` differ only in that cutoff. If `sift` finds fewer correct files, the cutoff is too strict. If it rejects few no-answer queries, the cutoff is too loose.

## The data

- `corpus/` holds 59 made-up files with no personal data. PDF, Word and PowerPoint files are stored as text and converted when the evaluation runs.
- `queries.py` holds the queries and their correct files. The kinds are descriptions, exact terms, folder searches, details deep inside long files, and files that don't exist.
- 15 queries are held out. Tune settings on the other 35 only, then check that the held-out score moves the same way.

## What it can't tell you

- The files and queries were written for this test, not collected from real users, so expect different scores on your own files.
- With 40 answerable queries, one query changes recall by 2.5 points. Small differences between modes may be chance.
- It doesn't cover Google Drive, OCR, the planner's routing or the LLM's answers.
