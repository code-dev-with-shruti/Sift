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

Files must be 50 MB or smaller. Java bytecode (`.class`) is not indexed. Text that appears only inside images in PowerPoint slides is not extracted. OCR availability depends on the OCR provider and its system requirements.

Sift returns relevant files and excerpts; it does not currently perform a complete codebase audit or determine whether a programming problem has been solved.

## Your sources, your choice

### Folders on this computer

Sift does not automatically scan the whole computer. You choose the folders, start indexing, and can remove a folder from Sift later. Removing a folder from Sift does not delete it from disk.

### Google Drive

Google Drive is optional. Connect the Google account you want Sift to search; it is separate from your Sift sign-in. Sources shows the connected Google email and whether it matches the email used for Sift.

Sift requests read-only Drive access—it does not access your Gmail inbox. Drive search sends the search query to Google's Drive MCP service and does not download Drive files into the local index. Disconnecting revokes Sift's Drive authorization and removes its local token.

## Privacy and current limitations

- Local files are extracted and indexed in the PostgreSQL database configured by `DATABASE_URL`. Use a database running on your own computer if you want indexed content to remain there.
- Matching excerpts may be sent to the configured LLM provider to generate summaries or answers. A request for a detailed file summary can send more of that file. Review your provider and configuration before indexing sensitive material.
- Supabase email/password sign-in currently protects the frontend only. The backend does not yet verify Supabase tokens or isolate data by user. **This build is a local development preview, not ready for public or multi-user hosting.**
- Sift currently requires the local backend and database; a Windows installer is not included yet.

## Run the local preview

### Requirements

- Windows, Python, Node.js/npm, and PostgreSQL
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

- React and Vite frontend (`frontend/`)
- FastAPI and LangGraph backend (`backend/`)
- PostgreSQL with `pgvector`
- Sentence Transformers for local embeddings and reranking by default
- Groq for LLM-generated summaries by default; providers are configurable
- Google Drive MCP for optional Drive search

## Checks

Run backend tests from the `backend` directory:

```powershell
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Build the frontend from the `frontend` directory:

```powershell
npm run build
```
