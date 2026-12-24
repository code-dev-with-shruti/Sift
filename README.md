# Sift

**Find the file you remember—not the filename you forgot.**

Sift helps students and professionals find files by describing what they remember inside them. Search for an idea, a piece of code, or a detail from a document—without knowing its exact name or where it was saved.

[![CI](https://github.com/code-dev-with-shruti/Sift/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/code-dev-with-shruti/Sift/actions/workflows/ci.yml)

![Sift's search page, asking "What are you looking for?"](docs/screenshots/workspace.png)

## The problem Sift solves

You remember *what the file was about*, but not its name. It might be a Java assignment buried several folders below Desktop, a presentation from last semester, or a PDF with the information you need. Opening folders and guessing filenames takes time.

Sift searches inside supported files in the folders you choose and brings the most relevant matches to the top.

> **For example:** Select your `Desktop` folder, then ask, “Find the Java file that calculates a student's average marks.” Sift can search Java source files inside `Desktop\Java\Assignments\...` and show a useful match—even if you never knew the file was called `GradeCalculator.java`.

## What's built

- **Search by meaning, by keyword and by file name.** The three are combined, then a reranking model puts the best matches first. Weak matches are dropped, so Sift can say it found nothing.
- **Local folders and Google Drive in one search.** Drive is connected through MCP and is optional.
- **Short summaries and follow-ups.** When several files match, each local one gets a short AI summary. You can also ask for "a detailed summary of the second one".
- **Guardrails around the AI model.** Private details are masked, and confidential files are never sent. Both are [tested on invented documents](#guardrails-for-private-information).
- **Separate accounts.** The backend checks every request, and each account sees only its own files, chats and Drive.
- **An index that stays current.** Indexing again picks up changed files and forgets deleted ones.
- **Automated checks.** Every pull request runs the backend tests on Windows, the database tests on real PostgreSQL, and the frontend lint and build.

**Not built yet:** Sift finds and summarizes files, but it doesn't answer questions about what a file says. That is planned.

## Architecture

![Sift's architecture. Files are extracted, split, embedded and stored in PostgreSQL on your computer. A LangGraph planner sends each message to search or to a follow-up, and every AI call passes through the guardrails before it reaches Groq.](docs/architecture.png)

- **Indexing** (top row) runs when you choose **Index folders**.
- **Searching** (second row) runs for each message. The planner is one LangGraph workflow that sends the message down a single path.
- **The guardrails** (yellow) are the only way to reach the AI model.

The diagram is also available as [an editable SVG](docs/architecture.svg).

## How it works

1. **Choose a search space.** Add a folder such as Desktop, Documents, or a project directory. Sift searches only the folders you select.
2. **Index once.** Sift walks through the selected folder and its subfolders, extracts searchable content from supported files, and prepares them for search.
3. **Describe what you remember.** Search in everyday language, by topic, phrase, or code behavior. You do not need to provide a filename.
4. **Open the result.** Review the best match and its excerpt, then open a local file or reveal it in Explorer.

### Subfolders are included

If you select `Desktop`, Sift searches supported files below that folder recursively. You do **not** need to add every subfolder separately:

```text
Desktop/
└── Java/
    └── Assignments/
        └── SemesterProject/
            └── GradeCalculator.java
```

The same applies to other selected folders and their nested directories. Sift skips hidden and excluded directories such as `.git`, `node_modules`, and virtual environments. If you select only one project folder, Sift stays within that selected folder.

## Search examples

- “Find the Java source that calculates a student's average marks.”
- “Look for the presentation that mentions a venue and schedule.”
- “Find the PDF with the registration deadline.”
- “Search for the notes where I wrote about the project requirements.”
- “Find that file in the Java folder.”

Folder-specific wording, such as “in the Java folder,” narrows the search to that folder. Sift searches content as well as filenames, so a remembered detail can lead to a file even when its name is unfamiliar.

## What Sift can search

Supported local formats:

| File type | Search support |
|---|---|
| PDF, DOCX | Extracted text |
| PPTX | Slide text and tables |
| Java (`.java`) | Source code as searchable text |
| TXT, Markdown (`.md`) | Plain text |
| PNG, JPG/JPEG, WEBP | OCR text, depending on the configured OCR provider |

Sift prepares files it can reliably extract and search, up to 50 MB each. Java source (`.java`) is searchable; compiled bytecode (`.class`) is outside the text-search workflow. For PowerPoint, Sift reads slide text and tables, while image-only slide text remains part of the original deck. OCR for supported image files uses the configured OCR provider and its system requirements.

Sift is designed to retrieve the right file and show the relevant excerpt—not to make unverified claims about project health or task completion. It does not run a full codebase audit or infer whether a programming problem is solved.

## Your sources, your choice

### Folders on this computer

Sift does not automatically scan the whole computer. You choose the folders, start indexing, and can remove a folder from Sift later. Removing a folder from Sift does not delete it from disk.

![The Sources page, with one folder indexed and Google Drive not connected](docs/screenshots/sources.png)

### Google Drive

Google Drive is optional: local-folder search works without it. When enabled, Sift connects to Google's Drive search through **MCP (Model Context Protocol)**, so local and Drive sources can participate in the same search experience.

For a Drive query, Sift uses MCP's `search_files` tool. It starts with a focused all-terms search and broadens to an any-term search if needed. Returned Drive metadata and snippets are normalized and ranked alongside local matches, and the original file opens in Drive. This is a live search connection—not a second local copy of your Drive.

Connect the Google account you want Sift to search. Google authorization is separate from Sift sign-in; Sources shows the connected Google email and whether it matches the email used for Sift. Sift requests read-only Drive access, not Gmail inbox access. Disconnecting revokes Sift's Drive authorization and removes its local token.

## Search quality

Sift is measured on 50 labelled queries over 59 made-up student files: 40 that have a correct file, and 10 for files that don't exist. The same queries run through each search mode, so the table shows what each stage adds.

<!-- eval-results:start -->
All 40 queries with an answer, plus 10 with none:

| Search mode | Recall@1 | Recall@5 | MRR@10 | nDCG@10 | No-answer queries rejected | Files returned | p50 / p95 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Vector only | 87.5% | 95.0% | 0.921 | 0.940 | 0 of 10 | 9.7 | 11 / 14 ms |
| Keyword only | 65.0% | 82.5% | 0.726 | 0.762 | 2 of 10 | 5.8 | 1 / 1 ms |
| Hybrid (vector + keyword) | 85.0% | 95.0% | 0.899 | 0.923 | 0 of 10 | 9.7 | 13 / 15 ms |
| Hybrid + file names + reranking | 92.5% | 97.5% | 0.942 | 0.950 | 0 of 10 | 9.7 | 1622 / 2336 ms |
| Sift as shipped (adds the score cutoff) | 90.0% | 95.0% | 0.917 | 0.925 | 7 of 10 | 2.1 | 1630 / 1944 ms |

Only the 15 held-out queries, which are not used for tuning:

| Search mode | Recall@1 | Recall@5 | MRR@10 | nDCG@10 | No-answer queries rejected | Files returned | p50 / p95 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Vector only | 100.0% | 100.0% | 1.000 | 1.000 | 0 of 3 | 9.7 | 11 / 12 ms |
| Keyword only | 75.0% | 91.7% | 0.833 | 0.855 | 0 of 3 | 5.7 | 1 / 1 ms |
| Hybrid (vector + keyword) | 91.7% | 91.7% | 0.927 | 0.943 | 0 of 3 | 9.7 | 13 / 22 ms |
| Hybrid + file names + reranking | 91.7% | 91.7% | 0.917 | 0.917 | 0 of 3 | 9.7 | 1678 / 2022 ms |
| Sift as shipped (adds the score cutoff) | 91.7% | 91.7% | 0.917 | 0.917 | 1 of 3 | 1.8 | 1615 / 1757 ms |

"Files returned" is the average number of files a query brings back, 10 at most.

Measured on 2026-12-24 with 59 files on Windows, 8 CPU threads. Indexing took 3.4 s.
<!-- eval-results:end -->

Recall@5 is the share of queries whose correct file is in the first five results. MRR@10 and nDCG@10 also reward putting it nearer the top. "Rejected" counts queries for files that don't exist where Sift correctly returned nothing.

**What the numbers show**

- **Search by meaning does most of the finding.** On its own it already puts the right file in the top five for 38 of 40 queries, far ahead of keyword search. On this small set, the full pipeline finds no more files than that.
- **Reranking and the cutoff make the list trustworthy.** Without them, every search returns about ten files, even when the right answer is "nothing". With them, Sift returns two on average, and nothing for 7 of the 10 files that don't exist.
- **That costs time.** Reranking takes about 1.6 seconds of each search on this computer. The other steps take about 15 ms.
- **Measuring found a real bug.** The first cutoff (0) hid correct answers: only 21 of 40 right files reached the top five. A sweep of cutoffs on the 35 development queries (`eval.tune`) led to -10, which brought that to 38 of 40. Reranking 30 chunks instead of 60 cut a typical search from 2.5 to 1.6 seconds.

With only 40 answerable queries, a difference of one or two files between modes may be chance.

To reproduce this, set up the backend as described below, then run this from the `backend` directory:

```powershell
..\.venv\Scripts\python.exe -m eval.search --update-readme
```

It uses its own database and needs no API key. How the queries were chosen, and what this test can't tell you, is in [`backend/eval/README.md`](backend/eval/README.md).

## Privacy and deployment model

- **You choose the local search space.** Sift indexes only folders you select. Extracted content is stored in the PostgreSQL database configured by `DATABASE_URL`; use a database on your computer to keep that index local.
- **You choose the answer provider.** Matching excerpts may be sent to the configured LLM provider for summaries or answers. A detailed file summary can send more of the selected file. Review your provider and configuration before indexing sensitive material.
- **Private details are masked before anything is sent to the LLM.** See [Guardrails for private information](#guardrails-for-private-information) for what is covered and what is not.
- **Drive stays a separate source.** MCP sends search queries to Google's Drive search service and returns matching metadata/snippets; Sift does not download Drive documents into the local index.
- **The current delivery is a local preview.** The app runs with a local backend and database. It opens files, folder pickers and Google sign-in on the computer the backend runs on, so it is not ready to be hosted for remote users.
- **Each account sees only its own data.** The backend verifies the Supabase access token on every route except `/health`, and stores files, folders, chats and Drive access per user. This separates Sift accounts from each other; it does not hide data from someone who can already read the database or this computer's disk.
- **Designed for a developer-run setup today.** Start the API, database, and Vite frontend locally. A packaged Windows installer is not included in this preview.

## Guardrails for private information

Every call to the LLM goes through one checkpoint, `GuardedLLM` in `backend/app/services/llm.py`. It replaces private details with labels before the text leaves the computer, and checks the answer the same way before it is saved or shown:

```
Asha Rao, Aadhaar 0000 1111 2222, PAN ABCPE1234F
Asha Rao, Aadhaar [AADHAAR], PAN [PAN]
```

If masking fails, nothing is sent. The backend prints how many details it masked, never the details themselves. Your files, the index and search are not changed.

**What is masked:** Aadhaar, Indian and Nepali PAN, passport and driving licence numbers, GSTIN, voter ID, Nepali citizenship and national ID numbers (also in Devanagari digits), phone numbers, email addresses, dates of birth, bank accounts, IFSC, cards, UPI IDs, passwords and API keys. [Microsoft Presidio](https://github.com/microsoft/presidio) does the matching, with extra rules for what it does not cover in `backend/app/services/guardrails.py`.

**What is never sent:** the text of files that are private as a whole. These are files marked confidential, identity documents such as an Aadhaar card, passport or citizenship certificate, short files with a person's ID number such as an enrolment receipt, and longer ones that also have a date of birth or a second kind of ID number. Search still finds them and they still open, but in place of a summary Sift shows "Kept private: not sent to AI". The rules are in `backend/app/services/confidential.py`. If a file cannot be checked, it is kept private.

**What is not masked:** names and postal addresses in other files, all file names, and confidential text that is not marked as such. Badly scanned or unlabelled numbers can be missed. `OCR_PROVIDER=huggingface` and `EMBEDDING_PROVIDER=openai` send file content to those services without passing this checkpoint; both are off by default.

**How it is measured.** `backend/eval/masking_texts.txt` holds 225 short invented texts with every private value marked. The rules were improved on the development part only.

| Part | Texts | Private values caught (recall) | Masked parts that were private (precision) |
| --- | --- | --- | --- |
| Development | 175 | 152 of 152 | 152 of 152 |
| Held-out | 50 | 45 of 45 | 45 of 45 |

The first held-out part scored 33 of 38. Its misses led to better rules, so it moved to the development part and new held-out texts were written. The texts are short and clean, so expect lower numbers on real documents. To score again, run this from `backend`:

```powershell
..\.venv\Scripts\python.exe -m eval.masking --details
```

The files that stay private are tested on 80 invented files, such as badly scanned ID cards and a guide to getting a passport. None of the 41 private files would be sent, and none of the 39 ordinary files are kept back. The files and the rules have the same author, so real files will be harder. To check again, run `python -m eval.confidential` the same way.

A separate test runs whole chats over files with private details and checks everything the LLM would receive.

## Run the local preview

### Requirements

- Windows, Python 3.11 or newer, and PostgreSQL for the FastAPI backend; Node.js/npm for the React frontend's Vite tooling
- The PostgreSQL `vector` extension
- A Supabase project with Email authentication
- A Groq API key for the default LLM configuration
- Optional: a Google OAuth Desktop client to enable Google Drive search

### 1. Create the database

Create a PostgreSQL database (the example uses `sift`):

```sql
CREATE DATABASE sift;
```

Connect to that database and enable `pgvector`:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 2. Install and configure the backend

From the repository root, create a Python environment, install dependencies, and copy the example configuration:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env`. Set `DATABASE_URL` to your PostgreSQL connection, set `SUPABASE_URL` and `SUPABASE_ANON_KEY` to the same two values the frontend uses, and set `GROQ_API_KEY` if you use the default `LLM_PROVIDER=groq`. Keep real keys and passwords in local `.env` files; never commit them.

Start the API in a second terminal:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API runs at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`. Database tables are created and upgraded on startup by the Alembic migrations in `backend/migrations`.

#### Upgrading a database from before accounts

Files, folders and chats saved before Sift had accounts belong to nobody after the upgrade, so no one can see them. To assign them to yourself, copy your User UID from **Authentication > Users** in the Supabase dashboard, then run this from `backend` before you add folders again:

```powershell
..\.venv\Scripts\python.exe -m app.claim_data YOUR_USER_UID
```

This also moves an existing `drive_token.json` to your account.

### 3. Install and configure the frontend

In another terminal, copy the frontend environment template:

```powershell
Copy-Item frontend\.env.example frontend\.env.local
```

Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` from your Supabase project's API settings. Allow `http://localhost:5173` in Supabase Auth's site and redirect URL settings. Use only the publishable/anon key in the frontend—never a Supabase `service_role` key.

**Forgot password?** emails a link back to that same address, so it needs no extra redirect URL. Supabase's built-in email service is meant for testing: it delivers only to members of your Supabase project's team and is limited to 2 emails an hour. To send confirmation and reset emails to anyone else, set up [custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp) in the Supabase dashboard.

Start the frontend:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open the URL Vite prints, usually `http://localhost:5173`. The frontend uses `http://127.0.0.1:8000` by default; set `VITE_API_URL` in `frontend\.env.local` to use another backend URL.

### 4. Sign in and index folders

Create an account or sign in. Open **Sources**, choose **Add folder**, select a folder, then choose **Index folders**. Indexing the first time may take several minutes while files are scanned and prepared.

### 5. Optionally connect Google Drive

Set `DRIVE_ENABLED=true` in `backend\.env` and place your Google OAuth Desktop client file at the repository root as `drive_client_secret.json`. In **Sources**, choose **Connect Google Drive** and select the Google account you want to search. The OAuth client file and generated `drive_tokens` folder, which holds one token file per Sift account, are ignored by Git.

## Technology

- React frontend (`frontend/`), developed and served locally with Vite (Node.js/npm provide frontend tooling; the backend is Python/FastAPI)
- FastAPI and LangGraph backend (`backend/`)
- PostgreSQL with `pgvector`
- Sentence Transformers for local embeddings (`all-MiniLM-L6-v2`) and reranking (`ms-marco-MiniLM-L-6-v2`) by default
- Microsoft Presidio, plus Sift's own rules, for masking private details
- Supabase for email and password sign-in
- Groq for LLM-generated summaries by default; providers are configurable
- Google Drive MCP integration to search Drive alongside local results

## Checks

Run backend tests from the `backend` directory:

```powershell
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Lint and build the frontend from the `frontend` directory:

```powershell
npm run lint
npm run build
```

The tests that show one user cannot reach another user's data, and the search tests, need a real PostgreSQL with `pgvector`. They are skipped unless you set `TEST_DATABASE_URL`. They work in temporary databases and schemas, so your data is not touched:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg2://postgres:yourpassword@localhost:5432/sift"
```

GitHub Actions runs these checks on every pull request and on every push to `main` (`.github/workflows/ci.yml`).

## Update backend dependencies

`backend/requirements.txt` pins exact versions and is generated from `backend/requirements.in`. To add or upgrade a package, edit `requirements.in`, then run this from the `backend` directory with [uv](https://docs.astral.sh/uv/) installed:

```powershell
uv pip compile requirements.in -o requirements.txt --universal --python-version 3.11 --upgrade
```
