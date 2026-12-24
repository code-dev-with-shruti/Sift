# Search evaluation

The masking and confidential-file checks (`eval.masking`, `eval.confidential`) are described in the [guardrails guide](../../docs/guardrails.md). This page covers the search evaluation, `eval.search`.

It checks whether Sift puts the right file near the top, and whether it says "nothing found" when the file doesn't exist.

## Run it

You need the backend installed and `DATABASE_URL` set in `backend/.env`. From the `backend` directory:

```powershell
..\.venv\Scripts\python.exe -m eval.search --update-readme
```

This indexes the sample files, runs 50 queries through five search modes, writes every result to `eval/results.json` and updates the tables below. The first run downloads the two search models. No AI model provider or key is used.

It works in a separate database named after yours with `_eval` added, for example `sift_eval`, which is deleted and rebuilt on every run. Your own index is not touched. The database user needs permission to create databases.

To run only some modes: `--modes vector keyword`. The choices are `vector`, `keyword`, `hybrid`, `rerank` and `sift`.

## Results

![Horizontal bar charts. Right file in the first five results: 21 of 40 before tuning, 38 of 40 now. Typical search time: 2.5 seconds before tuning, 1.6 seconds now. Right file shown first: 26 of 40 with keyword search alone, 36 of 40 with Sift.](../../docs/search-improvement.png)

<!-- eval-results:start -->
All 40 queries with an answer, plus 10 with none:

| Search mode | Recall in the first result | Recall in the first five results | Mean reciprocal rank | Normalized discounted cumulative gain | No-answer queries rejected | Files returned | Median search time (milliseconds) | 95th percentile search time (milliseconds) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Vector only | 87.5% | 95.0% | 0.921 | 0.940 | 0 of 10 | 9.7 | 11 | 14 |
| Keyword only | 65.0% | 82.5% | 0.726 | 0.762 | 2 of 10 | 5.8 | 1 | 1 |
| Hybrid (vector + keyword) | 85.0% | 95.0% | 0.899 | 0.923 | 0 of 10 | 9.7 | 13 | 15 |
| Hybrid + file names + reranking | 92.5% | 97.5% | 0.942 | 0.950 | 0 of 10 | 9.7 | 1622 | 2336 |
| Sift as shipped (adds the score cutoff) | 90.0% | 95.0% | 0.917 | 0.925 | 7 of 10 | 2.1 | 1630 | 1944 |

Only the 15 held-out queries, which are not used for tuning:

| Search mode | Recall in the first result | Recall in the first five results | Mean reciprocal rank | Normalized discounted cumulative gain | No-answer queries rejected | Files returned | Median search time (milliseconds) | 95th percentile search time (milliseconds) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Vector only | 100.0% | 100.0% | 1.000 | 1.000 | 0 of 3 | 9.7 | 11 | 12 |
| Keyword only | 75.0% | 91.7% | 0.833 | 0.855 | 0 of 3 | 5.7 | 1 | 1 |
| Hybrid (vector + keyword) | 91.7% | 91.7% | 0.927 | 0.943 | 0 of 3 | 9.7 | 13 | 22 |
| Hybrid + file names + reranking | 91.7% | 91.7% | 0.917 | 0.917 | 0 of 3 | 9.7 | 1678 | 2022 |
| Sift as shipped (adds the score cutoff) | 91.7% | 91.7% | 0.917 | 0.917 | 1 of 3 | 1.8 | 1615 | 1757 |

"Files returned" is the average number of files a query brings back, 10 at most.

Measured on 2026-12-24 with 59 files on Windows, 8 processor threads. Indexing took 3.4 seconds.
<!-- eval-results:end -->

What each column means:

- **Recall in the first result, or first five results:** how often the correct file appears there.
- **Mean reciprocal rank:** 1 when the correct file is always first, and lower the further down it appears. It looks at the first ten results.
- **Normalized discounted cumulative gain:** a similar score from 0 to 1 that also rewards correct files near the top of the first ten results.
- **No-answer queries rejected:** searches for files that don't exist where Sift correctly returned nothing.
- **Median search time:** half of the searches were faster than this.
- **95th percentile search time:** 95 of every 100 searches were faster than this.

### What the numbers show

- **Search by meaning does most of the finding.** On its own it already puts the right file in the top five for 38 of 40 queries, far ahead of keyword search. On this small set, the full pipeline finds no more files than that.
- **Reranking and the cutoff make the list trustworthy.** Without them, every search returns about ten files, even when the right answer is "nothing". With them, Sift returns two on average, and nothing for 7 of the 10 files that don't exist.
- **That costs time.** Reranking takes about 1.6 seconds of each search on this computer. The other steps take about 15 milliseconds.
- **Measuring found a real bug.** The first cutoff (0) hid correct answers: only 21 of 40 right files reached the top five. A sweep of cutoffs on the 35 development queries (`eval.tune`) led to -10, which brought that to 38 of 40. Reranking 30 chunks instead of 60 cut a typical search from 2.5 to 1.6 seconds. The looser cutoff has a cost: Sift now rejects 7 of the 10 files that don't exist, where it rejected 9 before.

With only 40 answerable queries, a difference of one or two files between modes may be chance.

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
- It doesn't cover Google Drive, reading text from images, the planner's routing or the AI model's answers.
