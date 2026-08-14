# FastAPI app, calls init_db() on startup

from fastapi import FastAPI
from app.db.schemas import init_db

app = FastAPI()

@app.on_event("startup")
def startup():
    init_db()

@app.get("/health")
def health():
    return {"status": "ok"}