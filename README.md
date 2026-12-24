# Sift

**Find the file you remember—not the filename you forgot.**

Forgot what a file is called or where you saved it? Tell Sift what the file is about, such as a topic, a piece of code or a detail you remember reading. Sift looks inside your files and shows you the ones that match.

[![CI](https://github.com/code-dev-with-shruti/Sift/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/code-dev-with-shruti/Sift/actions/workflows/ci.yml)

[![Watch the Sift product video](docs/video/cover.png)](docs/video/sift-product-video.mp4)

**[Watch the product video](docs/video/sift-product-video.mp4)** (62 seconds, with sound). The files and results in it are samples.

![Sift's search page, asking "What are you looking for?"](docs/screenshots/workspace.png)

## The problem Sift solves

You remember *what the file was about*, but not its name. It might be a Java assignment buried several folders below Desktop, a presentation from last semester, or a PDF with the information you need. Opening folders and guessing filenames takes time.

Sift searches inside supported files in the folders you choose and brings the most relevant matches to the top.

> **For example:** Select your `Desktop` folder, then ask, “Find the Java file that calculates a student's average marks.” Sift can search Java source files inside `Desktop\Java\Assignments\...` and show a useful match—even if you never knew the file was called `GradeCalculator.java`.

## What Sift does

- **Finds files three ways at once:** by meaning, by keyword and by file name. A reranking model then puts the best match first.
- **Searches local folders and Google Drive together.** Drive connects through the Model Context Protocol and is optional.
- **Summarizes what it finds.** You can follow up with "give me a detailed summary of the second one".
- **Protects private information** before anything reaches the AI model.
- **Keeps accounts separate.** Each person sees only their own files, chats and Drive.

## Architecture

![How Sift works. Your folders are indexed into PostgreSQL first, and again when files change. Each time you ask, the question goes to the agent, then search, reranking and the guardrails. The AI model receives only masked text, its summary is checked again, and you get your answer.](docs/sift-architecture.png)

**Why it is built this way:** one database holds everything, so there is no separate vector store to run. The search models are small enough for a laptop, so searching your folders happens on your computer. Only masked text goes to the AI model, for summaries. A single checkpoint for the AI model means a new feature can't skip the guardrails by accident.

## From the first version to now

| Area | First version | Now |
| --- | --- | --- |
| Search | By meaning, then reranked | By meaning, keyword and file name, then reranked |
| Long files | Only the start of each large piece was searchable by meaning | Pieces sized to the model, so all of the text is searchable |
| No match | Always showed a file | Can answer "nothing found" |
| Deleted files | Stayed in the results | Removed at the next indexing |
| Search quality | Not measured | Right file in the top five for 38 of 40 test questions |
| Private details | Sent to the AI model as they were | Masked, and files Sift recognises as confidential are never sent |
| Accounts | Sign-in checked only in the browser | Checked by the backend on every request, with separate data per user |
| Google Drive | One connection shared by everyone | One connection per account |
| Database updates | Tables created once, with no upgrade path | Versioned migrations that run on startup |
| Installation | Unpinned packages | Pinned packages that install the same way every time |
| Automated tests | 18, run by hand | 94, run automatically on every pull request |
| Interface | First design | Redesigned, with password reset |

## How to use it

1. **Choose your folders.** Add a folder such as Desktop, Documents, or a project directory. Sift searches only the folders you select.
2. **Index the folder, and again when your files change.** Sift goes through the folder and its subfolders and prepares the supported files for search. Later runs process only new and changed files, and files you have deleted stop appearing in results.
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
- “Find the bank account program in the Java folder.”

Folder-specific wording, such as “in the Java folder,” narrows the search to that folder. Sift searches content as well as filenames, so a remembered detail can lead to a file even when its name is unfamiliar.

## What Sift can search

Supported local formats:

| File type | Search support |
|---|---|
| PDF, DOCX | Extracted text |
| PPTX | Slide text and tables |
| Java (`.java`) | Source code as searchable text |
| TXT, Markdown (`.md`) | Plain text |
| PNG, JPG/JPEG, WEBP | Text read from the image (optical character recognition) |

Files can be up to 50 MB each.

## Your sources, your choice

### Folders on this computer

Sift does not automatically scan the whole computer. You choose the folders, start indexing, and can remove a folder from Sift later. Removing a folder from Sift does not delete it from disk.

![The Sources page, with one folder indexed and Google Drive not connected](docs/screenshots/sources.png)

### Google Drive

Google Drive is optional: local-folder search works without it. When enabled, Sift connects to Google's Drive search through the **Model Context Protocol**, so local and Drive sources can participate in the same search experience.

For a Drive query, Sift uses the protocol's `search_files` tool. It starts with a focused all-terms search and broadens to an any-term search if needed. Returned Drive metadata and snippets are normalized and ranked alongside local matches, and the original file opens in Drive. This is a live search connection—not a second local copy of your Drive.

Connect the Google account you want Sift to search. Google authorization is separate from Sift sign-in; Sources shows the connected Google email and whether it matches the email used for Sift. Sift requests read-only Drive access, not Gmail inbox access. Disconnecting revokes Sift's Drive authorization and removes its local token.

## Search quality

Sift is tested with 50 questions over 59 sample files, including 10 questions about files that don't exist.

![Horizontal bar charts. Right file in the first five results: 21 of 40 before tuning, 38 of 40 now. Typical search time: 2.5 seconds before tuning, 1.6 seconds now. Right file shown first: 26 of 40 with keyword search alone, 36 of 40 with Sift.](docs/search-improvement.png)

"Before tuning" does not mean the first version of Sift. It is the same search as now, before two of its settings were changed because this test showed they hid correct files and slowed the search down. Sift now returns about two files per search on average, and correctly answers "nothing found" for 7 of the 10 files that don't exist.

Measured on 24 December 2026 on a Windows computer with 8 processor threads, before AI summaries are added. [Search evaluation](backend/eval/README.md) compares five search methods, explains the data, and shows how to run it yourself with one command.

## Privacy

- **Local by design.** The backend, the database and the search models run on your own computer. Sift indexes only the folders you select.
- **One guarded path to the AI model.** Masked excerpts may be sent to the AI provider you configure, Groq by default, to write summaries. A detailed file summary can send more of that file. See [Guardrails](#guardrails-for-private-information).
- **Each account sees only its own data.** The backend verifies the Supabase access token on every route except `/health`, and stores files, folders, chats and Drive access per user.
- **Drive stays in Drive.** Sift sends your search to Google's Drive search service and receives matching details and snippets. It never downloads your Drive documents into the local index.

## Guardrails for private information

Every call to the AI model goes through one checkpoint. It replaces private details with labels before any text leaves the computer, and checks the answer the same way:

```
Asha Rao, Aadhaar 0000 1111 2222, PAN ABCPE1234F
Asha Rao, Aadhaar [AADHAAR], PAN [PAN]
```

- **Masked:** Indian and Nepali ID numbers, phone numbers, emails, dates of birth, bank and card details, passwords and API keys. Matching uses [Microsoft Presidio](https://github.com/microsoft/presidio) plus Sift's own rules.
- **Never sent:** the text of files Sift recognises as confidential or as identity documents. You can still find and open them, and Sift shows "Kept private: not sent to AI".
- **Safe by default:** if a check fails, nothing is sent.

| Test on invented documents | Result |
| --- | --- |
| Private details masked, in 50 texts not used to write the rules | 45 of 45 details |
| Private files kept back | 41 of 41 files |
| Ordinary files wrongly kept back | 0 of 39 files |

[Guardrails in detail](docs/guardrails.md) lists exactly what is and isn't covered, and how it is tested.

## Run Sift

### Requirements

- Windows, Python 3.11 or newer, and PostgreSQL for the FastAPI backend; Node.js/npm for the React frontend's Vite tooling
- The PostgreSQL `vector` extension
- A Supabase project with Email authentication
- A Groq API key for the default AI model configuration
- To search text in images: [Tesseract](https://github.com/tesseract-ocr/tesseract#installing-tesseract), installed in its default folder, `C:\Program Files\Tesseract-OCR`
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
- Groq for AI-generated summaries by default; providers are configurable
- Google Drive integration, through the Model Context Protocol, to search Drive alongside local results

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
