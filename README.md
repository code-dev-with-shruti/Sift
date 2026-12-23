# Sift

**Find the file you remember—not the filename you forgot.**

Sift helps students and professionals find files by describing what they remember inside them. Search for an idea, a piece of code, or a detail from a document—without knowing its exact name or where it was saved.

## The problem Sift solves

You remember *what the file was about*, but not its name. It might be a Java assignment buried several folders below Desktop, a presentation from last semester, or a PDF with the information you need. Opening folders and guessing filenames takes time.

Sift searches inside supported files in the folders you choose and brings the most relevant matches to the top.

> **For example:** Select your `Desktop` folder, then ask, “Find the Java file that calculates a student's average marks.” Sift can search Java source files inside `Desktop\Java\Assignments\...` and show a useful match—even if you never knew the file was called `GradeCalculator.java`.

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

### Google Drive

Google Drive is optional: local-folder search works without it. When enabled, Sift connects to Google's Drive search through **MCP (Model Context Protocol)**, so local and Drive sources can participate in the same search experience.

For a Drive query, Sift uses MCP's `search_files` tool. It starts with a focused all-terms search and broadens to an any-term search if needed. Returned Drive metadata and snippets are normalized and ranked alongside local matches, and the original file opens in Drive. This is a live search connection—not a second local copy of your Drive.

Connect the Google account you want Sift to search. Google authorization is separate from Sift sign-in; Sources shows the connected Google email and whether it matches the email used for Sift. Sift requests read-only Drive access, not Gmail inbox access. Disconnecting revokes Sift's Drive authorization and removes its local token.

## Privacy and deployment model

- **You choose the local search space.** Sift indexes only folders you select. Extracted content is stored in the PostgreSQL database configured by `DATABASE_URL`; use a database on your computer to keep that index local.
- **You choose the answer provider.** Matching excerpts may be sent to the configured LLM provider for summaries or answers. A detailed file summary can send more of the selected file. Review your provider and configuration before indexing sensitive material.
- **Drive stays a separate source.** MCP sends search queries to Google's Drive search service and returns matching metadata/snippets; Sift does not download Drive documents into the local index.
- **The current delivery is a local preview.** The app runs with a local backend and database. Supabase email/password sign-in is implemented in the frontend; before a hosted multi-user release, the backend needs Supabase token verification and account-level data isolation.
- **Designed for a developer-run setup today.** Start the API, database, and Vite frontend locally. A packaged Windows installer is not included in this preview.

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

Edit `backend\.env`. Set `DATABASE_URL` to your PostgreSQL connection and set `GROQ_API_KEY` if you use the default `LLM_PROVIDER=groq`. Keep real keys and passwords in local `.env` files; never commit them.

Start the API in a second terminal:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API runs at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`. Database tables are initialized on startup.

### 3. Install and configure the frontend

In another terminal, copy the frontend environment template:

```powershell
Copy-Item frontend\.env.example frontend\.env.local
```

Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` from your Supabase project's API settings. Allow `http://localhost:5173` in Supabase Auth's site and redirect URL settings. Use only the publishable/anon key in the frontend—never a Supabase `service_role` key.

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

Set `DRIVE_ENABLED=true` in `backend\.env` and place your Google OAuth Desktop client file at the repository root as `drive_client_secret.json`. In **Sources**, choose **Connect Google Drive** and select the Google account you want to search. The OAuth client file and generated `drive_token.json` are ignored by Git.

## Technology

- React frontend (`frontend/`), developed and served locally with Vite (Node.js/npm provide frontend tooling; the backend is Python/FastAPI)
- FastAPI and LangGraph backend (`backend/`)
- PostgreSQL with `pgvector`
- Sentence Transformers for local embeddings and reranking by default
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

GitHub Actions runs these checks on every pull request and on every push to `main` (`.github/workflows/ci.yml`).

## Update backend dependencies

`backend/requirements.txt` pins exact versions and is generated from `backend/requirements.in`. To add or upgrade a package, edit `requirements.in`, then run this from the `backend` directory with [uv](https://docs.astral.sh/uv/) installed:

```powershell
uv pip compile requirements.in -o requirements.txt --universal --python-version 3.11 --upgrade
```
