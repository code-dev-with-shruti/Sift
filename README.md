# Sift

Sift helps you find files by describing what is inside them instead of remembering their names. It indexes supported files on your computer, searches their contents, and provides a chat interface for finding and opening results.

## Features

- Crawls local folders and indexes supported documents and images.
- Extracts and chunks file contents, then uses semantic and full-text search.
- Uses a LangGraph agent and persistent chat sessions for follow-up questions.
- Shows matching files and summaries, and can open a file or reveal it in Explorer.

## Stack

- **Frontend:** React and Vite (`frontend/`)
- **Backend:** FastAPI and LangGraph (`backend/`)
- **Database:** PostgreSQL with the `pgvector` extension
- **Embeddings:** Sentence Transformers by default
- **LLM:** Groq by default; configure with environment variables

## Requirements

- Python and Node.js/npm
- PostgreSQL with `pgvector` enabled
- A Groq API key when using the default `LLM_PROVIDER=groq`

## Setup

### 1. Configure the backend

From the repository root, create a Python environment and install the backend dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

Create a root-level `.env` file with your database connection and LLM settings:

```text
DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/sift
LLM_PROVIDER=groq
GROQ_API_KEY=your-groq-api-key
```

Ensure the database has the `vector` extension available before starting the backend:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Start the API from the `backend` directory:

```powershell
Set-Location backend
..\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; its interactive docs are at `http://127.0.0.1:8000/docs`. The backend creates its tables on startup.

### 2. Start the frontend

In a second terminal, from the repository root:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open the Vite URL, usually `http://localhost:5173`. The frontend uses `http://127.0.0.1:8000` by default. To point it elsewhere, set `VITE_API_URL` in `frontend/.env.local`.

### 3. Index files

The crawler scans the current user's Documents, Downloads, Desktop, and Pictures folders by default. To index them, run this from the `backend` directory with the Python environment active:

```powershell
python -m app.services.crawler
```

The crawler supports PDF, DOCX, TXT, Markdown, PNG, JPG/JPEG, and WEBP files, with a 50 MB per-file limit.

## Frontend checks

Run from the `frontend` directory:

```powershell
npm run lint
npm run build
```

See [frontend/README.md](./frontend/README.md) for frontend-specific details.
