# FastAPI app, calls init_db() on startup

from fastapi import FastAPI
from pydantic import BaseModel
from app.db.schemas import init_db
from app.services.search import search
from app.services.chat import run_chat

app = FastAPI()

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