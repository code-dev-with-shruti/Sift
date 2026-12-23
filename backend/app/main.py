# FastAPI app, calls init_db() on startup

from ipaddress import ip_address
from typing import Annotated
from fastapi import APIRouter, Depends, FastAPI
from pydantic import BaseModel
from app.db.schemas import init_db
from app.services.search import search
from app.services.chat import run_chat
import os, subprocess
from fastapi import HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from app.db.schemas import SessionLocal, FileRecord
from app.core.auth import get_current_user_id

app = FastAPI()

ALLOWED_FRONTEND_ORIGINS = {
    "http://localhost:5173",
    "http://127.0.0.1:5173",
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(ALLOWED_FRONTEND_ORIGINS),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Every route on this router needs a valid token. Only /health sits outside it.
api = APIRouter(dependencies=[Depends(get_current_user_id)])
CurrentUser = Annotated[str, Depends(get_current_user_id)]

class OpenRequest(BaseModel):
    file_id: int
    reveal: bool = False

@api.post("/open")
def open_file(req: OpenRequest, user_id: CurrentUser):
    db = SessionLocal()
    try:
        row = db.query(FileRecord).filter_by(id=req.file_id, user_id=user_id).first()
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

@api.get("/drive/status")
def drive_status_endpoint(user_id: CurrentUser):
    from app.services.drive_source import drive_status

    return drive_status(user_id)

@api.post("/drive/connect")
def drive_connect_endpoint(user_id: CurrentUser):
    from app.services.drive_source import connect_drive

    return connect_drive(user_id)

@api.post("/drive/disconnect")
def drive_disconnect_endpoint(request: Request, user_id: CurrentUser):
    from app.services.drive_source import disconnect_drive

    require_local_client(request)
    try:
        return disconnect_drive(user_id)
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

def require_local_client(request: Request) -> None:
    try:
        client_is_local = request.client is not None and ip_address(request.client.host).is_loopback
    except ValueError:
        client_is_local = False
    origin = request.headers.get("origin")
    origin_is_allowed = origin is None or origin in ALLOWED_FRONTEND_ORIGINS
    if not client_is_local or not origin_is_allowed:
        raise HTTPException(status_code=403, detail="This action is only available to the local Sift app.")

@api.get("/local/status")
def local_status_endpoint(request: Request, user_id: CurrentUser):
    require_local_client(request)
    from app.services.local_sources import get_local_status

    return get_local_status(user_id)

@api.post("/local/sources/select")
def select_local_source_endpoint(request: Request, user_id: CurrentUser):
    require_local_client(request)
    from app.services.local_sources import FolderPickerError, select_source_folder

    try:
        source = select_source_folder(user_id)
    except FolderPickerError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"selected": source is not None, "source": source}

@api.delete("/local/sources/{source_id}")
def remove_local_source_endpoint(source_id: int, request: Request, user_id: CurrentUser):
    require_local_client(request)
    from app.services.local_sources import LocalSourceError, remove_source_folder

    try:
        remove_source_folder(user_id, source_id)
    except LocalSourceError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"ok": True}

@api.post("/local/index")
def start_local_index_endpoint(request: Request, user_id: CurrentUser):
    require_local_client(request)
    from app.services.local_sources import LocalSourceError, start_indexing

    try:
        return start_indexing(user_id)
    except LocalSourceError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

class SearchRequest(BaseModel):
    query: str

class ChatRequest(BaseModel):
    session_id: str
    message: str

@api.post("/search")
def search_endpoint(request: SearchRequest, user_id: CurrentUser):
    results = search(user_id, request.query)
    if not results:
        return {"query": request.query, "results": [], "message": "No relevant files found."}
    return {"query": request.query, "results": results}

@api.post("/chat")
def chat_endpoint(request: ChatRequest, user_id: CurrentUser):
    return run_chat(user_id, request.session_id, request.message)

app.include_router(api)
