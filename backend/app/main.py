# FastAPI app, calls init_db() on startup

from fastapi import FastAPI
from pydantic import BaseModel
from app.db.schemas import init_db
from app.services.search import search
from app.services.chat import run_chat
import os, subprocess
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.db.schemas import SessionLocal, FileRecord

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class OpenRequest(BaseModel):
    file_id: int
    reveal: bool = False

@app.post("/open")
def open_file(req: OpenRequest):
    db = SessionLocal()
    try:
        row = db.query(FileRecord).filter_by(id=req.file_id).first()
    finally:
        db.close()
    if not row or not os.path.exists(row.path):
        raise HTTPException(status_code=404, detail="File not found on disk")
    path = os.path.normpath(row.path)
    if req.reveal:
        subprocess.Popen(["explorer", "/select,", path])
    else:
        os.startfile(path)  # Windows only
    return {"ok": True}

@app.on_event("startup")
def startup():
    init_db()

@app.get("/health")
def health():
    return {"status": "ok"}

class SearchRequest(BaseModel):
    query: str

class ChatRequest(BaseModel):
    session_id: str
    message: str

@app.post("/search")
def search_endpoint(request: SearchRequest):
    results = search(request.query)
    if not results:
        return {"query": request.query, "results": [], "message": "No relevant files found."}
    return {"query": request.query, "results": results}

@app.post("/chat")
def chat_endpoint(request: ChatRequest):
    return run_chat(request.session_id, request.message)