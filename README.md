# Sift

**Describe a file. Sift finds it.**

Sift is a local-first file search app. Choose folders on your computer, let Sift index supported files, and search by describing what you remember about their contents. An optional Google Drive connection can search Drive alongside local results.

## What it does

- Searches selected folders recursively; Sift does not scan your computer unless you choose folders.
- Extracts text and combines semantic and full-text search to find relevant files without requiring exact filenames.
- Shows matching files and excerpts, with summaries when configured, and can open local results or reveal them in Explorer.
- Supports folder-scoped searches, including Java source-file discovery and counts.
- Optionally searches Google Drive with read-only Drive access.
- Provides Supabase email/password sign-in, a light/dark theme, and a workspace for search conversations.

## Technology

- **Frontend:** React, Vite, and Supabase Auth (`frontend/`)
- **Backend:** FastAPI and LangGraph (`backend/`)
- **Database:** PostgreSQL with `pgvector`
- **Embeddings and reranking:** Sentence Transformers by default
- **Summaries:** Groq by default; providers are configured in the backend
- **Optional Drive search:** Google Drive MCP with Google OAuth

## Requirements

- Windows (the local folder picker and Explorer integration are Windows-specific)
- Python, Node.js/npm, and PostgreSQL
- The PostgreSQL `vector` extension
- A Groq API key for the default LLM configuration
- A Supabase project for sign-in
- A Google OAuth Desktop client only if you want Google Drive search

## Run locally

### 1. Create the database

Create a PostgreSQL database (the example below uses `sift`) and enable `pgvector` in it:

```sql
CREATE DATABASE sift;
```

Connect to that database, then run:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 2. Configure and run the backend

From the repository root, create an environment and install the backend dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env`. Set `DATABASE_URL` for your PostgreSQL database and provide a Groq API key when using the default `LLM_PROVIDER=groq`. Keep real keys and passwords in `.env` files; do not commit them.

Start the API in a second terminal:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API is at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`. Database tables are initialized on startup.

### 3. Configure and run the frontend

Create `frontend\.env.local` from the safe template:

```powershell
Copy-Item frontend\.env.example frontend\.env.local
```

Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` using your Supabase project's API settings. Enable Email authentication in Supabase and allow `http://localhost:5173` as a site and redirect URL. Use only the publishable/anon key in the frontend; never put a Supabase `service_role` key there.

Start Vite in another terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open the URL Vite prints (usually `http://localhost:5173`). The frontend calls `http://127.0.0.1:8000` by default; set `VITE_API_URL` in `frontend\.env.local` to use another backend URL.

### 4. Sign in and choose sources

Create an account or sign in. In **Sources**, choose **Add folder**, select the folders Sift may search, then choose **Index folders**. Indexing walks selected folders and may take a few minutes the first time. You can add or remove folders later.

### 5. Optionally connect Google Drive

Set `DRIVE_ENABLED=true` in `backend\.env` and place a Google OAuth Desktop client file named `drive_client_secret.json` in the repository root. In **Sources**, choose **Connect Google Drive** and select the Google account you want Sift to search.

Google Drive authorization is separate from Sift sign-in. Sources shows the connected Google email and whether it matches the email used for Sift. Sift requests `drive.readonly` access; it does not access your Gmail inbox. **Disconnect Google Drive** revokes the authorization and removes Sift's local token. The OAuth client and token files are ignored by Git.

## Supported files and limits

Sift currently indexes PDF, DOCX, PPTX, Java source (`.java`), TXT, Markdown, PNG, JPG/JPEG, and WEBP files up to 50 MB each. Image indexing depends on the configured OCR provider and its local/system requirements.

PPTX indexing extracts slide text and tables; text present only inside slide images is not extracted. Java bytecode (`.class`) is not indexed. Sift searches files and excerpts; it does not currently determine whether a task or problem in source code is “solved.”

## Privacy and deployment limits

- Local file text is extracted and indexed in the PostgreSQL database configured by `DATABASE_URL`. Use a local database if you want that data to remain on this computer.
- Search snippets may be sent to the configured LLM provider for summaries or answers. A request for a detailed file summary can send a larger portion of that file. Check your provider and configuration before indexing sensitive material.
- With Drive connected, search queries are sent to Google's Drive MCP service. Drive files are not downloaded into the local index.
- Supabase currently gates the frontend, but the backend does not yet verify Supabase tokens or isolate data by user. This is a local development setup, **not ready for public or multi-user hosting**.
- Sift currently requires the local backend and database; it does not include a Windows installer.

## Checks

Run backend tests from the `backend` directory:

```powershell
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Build the frontend from the `frontend` directory:

```powershell
npm run build
```
