# Sift Frontend

The Sift frontend is a React application built with Vite. It provides a chat interface for finding files by describing their contents, viewing search results, and opening files or their containing folders.

## Requirements

- Node.js and npm
- The Sift backend running at `http://127.0.0.1:8000` (the default API URL)

## Run locally

From the `frontend` directory:

```powershell
npm install
npm run dev
```

Open the local URL printed by Vite, usually `http://localhost:5173`.

To use a backend at another URL, create `frontend/.env.local` and set:

```text
VITE_API_URL=http://localhost:8000
```

The frontend uses the backend's `GET /health`, `POST /chat`, and `POST /open` endpoints. Configure and start the backend separately; its setup and database requirements are defined by the backend project.

## Checks

```powershell
npm run lint
npm run build
```
