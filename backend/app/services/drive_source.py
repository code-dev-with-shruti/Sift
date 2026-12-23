import asyncio
import json
import logging
import threading
import httpx2
import requests
from pathlib import Path
from uuid import UUID

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from app.core.config import DRIVE_ENABLED
from app.services.query_scope import search_terms

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


# --------------------------------------------------
# Configuration
# --------------------------------------------------

MCP_URL = "https://drivemcp.googleapis.com/mcp/v1"

SCOPES = [
    "https://www.googleapis.com/auth/drive.readonly"
]

# SIFT project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]

TOKEN_DIR = PROJECT_ROOT / "drive_tokens"  # one token file per Sift user
SECRETS_FILE = PROJECT_ROOT / "drive_client_secret.json"

logger = logging.getLogger(__name__)
_auth_lock = threading.Lock()
_auth_states: dict[str, str] = {}  # user ID -> state of that user's sign-in


def _token_file(user_id: str) -> Path:
    return TOKEN_DIR / f"{UUID(user_id)}.json"  # UUID() keeps anything path-like out of the name


def _save_token(user_id: str, creds: Credentials) -> None:
    TOKEN_DIR.mkdir(mode=0o700, exist_ok=True)
    _token_file(user_id).write_text(creds.to_json(), encoding="utf-8")


def _set_auth_state(user_id: str, state: str) -> None:
    with _auth_lock:
        _auth_states[user_id] = state


def drive_status(user_id: str) -> dict:
    token_file = _token_file(user_id)
    if not DRIVE_ENABLED:
        return {
            "state": "disabled",
            "message": "Google Drive search is disabled. Set DRIVE_ENABLED=true in the backend environment.",
        }

    with _auth_lock:
        if _auth_states.get(user_id) == "connecting":
            return {
                "state": "connecting",
                "message": "Google sign-in is opening in your browser.",
            }
        if _auth_states.get(user_id) == "error":
            return {
                "state": "error",
                "message": "Google Drive could not be connected. Check the backend logs and try again.",
            }

    if not SECRETS_FILE.exists():
        return {
            "state": "setup_required",
            "message": "Add the Google OAuth client file as drive_client_secret.json in the project root.",
        }
    if not token_file.exists():
        return {
            "state": "disconnected",
            "message": "Connect a Google account to search its Drive files.",
        }

    try:
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    except Exception:
        logger.exception("Could not read the saved Google Drive authorization")
        return {
            "state": "error",
            "message": "The saved Google Drive authorization could not be read. Try connecting again.",
        }

    if creds.valid:
        try:
            response = requests.get(
                "https://www.googleapis.com/drive/v3/about",
                headers={"Authorization": f"Bearer {creds.token}"},
                params={"fields": "user(emailAddress)"},
                timeout=10.0,
            )
            response.raise_for_status()
            account_email = response.json().get("user", {}).get("emailAddress")
        except Exception:
            logger.exception("Could not verify the connected Google Drive account")
            account_email = None
        return {
            "state": "connected",
            "message": (
                "Google Drive is connected."
                if account_email
                else "Google Drive is connected, but Sift couldn't verify which account is connected."
            ),
            "account_email": account_email,
        }
    return {
        "state": "needs_auth",
        "message": "Reconnect Google Drive to refresh its authorization.",
    }


def _run_oauth_flow(user_id: str) -> None:
    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(SECRETS_FILE),
            SCOPES,
        )
        creds = flow.run_local_server(host="127.0.0.1", port=0, open_browser=True)
        _save_token(user_id, creds)
    except Exception:
        logger.exception("Google Drive OAuth flow failed")
        _set_auth_state(user_id, "error")
        return

    _set_auth_state(user_id, "connected")


def connect_drive(user_id: str) -> dict:
    token_file = _token_file(user_id)
    if not DRIVE_ENABLED:
        return drive_status(user_id)
    if not SECRETS_FILE.exists():
        return drive_status(user_id)

    with _auth_lock:
        if _auth_states.get(user_id) == "connecting":
            return {
                "state": "connecting",
                "message": "Google sign-in is opening in your browser.",
            }
        _auth_states[user_id] = "connecting"

    try:
        creds = (
            Credentials.from_authorized_user_file(str(token_file), SCOPES)
            if token_file.exists()
            else None
        )
        if creds and creds.valid:
            _set_auth_state(user_id, "connected")
            return drive_status(user_id)

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                _save_token(user_id, creds)
                _set_auth_state(user_id, "connected")
                return drive_status(user_id)
            except Exception:
                logger.exception("Could not refresh Google Drive authorization; starting sign-in")

        auth_thread = threading.Thread(target=_run_oauth_flow, args=(user_id,), daemon=True)
        auth_thread.start()
    except Exception:
        logger.exception("Could not start Google Drive connection")
        _set_auth_state(user_id, "error")
        return drive_status(user_id)

    return drive_status(user_id)


def disconnect_drive(user_id: str) -> dict:
    token_file = _token_file(user_id)
    if not DRIVE_ENABLED:
        return drive_status(user_id)

    with _auth_lock:
        if _auth_states.get(user_id) == "connecting":
            raise RuntimeError("Wait for Google sign-in to finish before disconnecting.")

    if token_file.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
        except Exception as error:
            logger.exception("Could not read the saved Google Drive authorization")
            raise RuntimeError("Sift could not read the saved Drive authorization.") from error

        token_to_revoke = creds.refresh_token or creds.token
        if token_to_revoke:
            try:
                response = requests.post(
                    "https://oauth2.googleapis.com/revoke",
                    data={"token": token_to_revoke},
                    timeout=15.0,
                )
                response.raise_for_status()
            except Exception as error:
                logger.exception("Google Drive authorization revocation failed")
                raise RuntimeError(
                    "Google did not confirm Drive access was revoked. Try again."
                ) from error

        try:
            token_file.unlink()
        except OSError as error:
            logger.exception("Could not remove the saved Google Drive authorization")
            raise RuntimeError(
                "Drive access was revoked, but Sift could not remove its local authorization file."
            ) from error

    _set_auth_state(user_id, "disconnected")
    return drive_status(user_id)


def has_drive_authorization(user_id: str) -> bool:
    token_file = _token_file(user_id)
    if not DRIVE_ENABLED or not token_file.exists():
        return False
    try:
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    except Exception:
        logger.exception("Could not read the saved Google Drive authorization")
        return False
    return creds.valid or bool(creds.refresh_token)


# --------------------------------------------------
# OAuth Authentication
# --------------------------------------------------

def _token(user_id: str) -> str:
    token_file = _token_file(user_id)

    if not SECRETS_FILE.exists():
        raise FileNotFoundError(
            f"OAuth credentials not found: {SECRETS_FILE}"
        )

    if not token_file.exists():
        raise RuntimeError("Google Drive is disconnected. Connect it from Sources.")

    creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            raise RuntimeError("Google Drive authorization expired. Reconnect from Sources.")
        if not creds.valid:
            raise RuntimeError("Google Drive authorization is no longer valid. Reconnect from Sources.")
        _save_token(user_id, creds)

    return creds.token


# --------------------------------------------------
# Query Processing
# --------------------------------------------------

def _build_query(terms: list[str], operator: str, field: str = "fullText") -> str:

    clauses = [
        f"{field} contains '{term}'"
        for term in terms
    ]

    return f" {operator} ".join(clauses)


# --------------------------------------------------
# Google Drive MCP Communication
# --------------------------------------------------

async def _call(user_id: str, query: str, limit: int) -> list[dict]:

    headers = {
        "Authorization": f"Bearer {_token(user_id)}"
    }

    async with httpx2.AsyncClient(
        headers=headers,
        timeout=httpx2.Timeout(30.0, read=300.0)
    ) as http_client:

        async with streamable_http_client(
            MCP_URL,
            http_client=http_client
        ) as (reader, writer):

            async with ClientSession(reader, writer) as session:

                await session.initialize()

                result = await session.call_tool(
                    "search_files",
                    {
                        "query": query,
                        "pageSize": limit
                    }
                )

    # the SDK names these fields differently across versions, so accept both spellings
    is_error = getattr(result, "is_error", None)
    if is_error is None:
        is_error = getattr(result, "isError", False)
    if is_error:
        raise RuntimeError(
            f"Google Drive MCP search failed: {result.content}"
        )

    structured = getattr(result, "structured_content", None)
    if structured is None:
        structured = getattr(result, "structuredContent", None)

    if structured is not None:
        data = structured

    elif result.content and hasattr(result.content[0], "text"):
        data = json.loads(result.content[0].text)

    else:
        raise ValueError(
            "Unexpected Google Drive MCP response."
        )

    files = data.get("files", []) if isinstance(data, dict) else []

    return files if isinstance(files, list) else []



# --------------------------------------------------
# Result Normalization
# --------------------------------------------------

def _normalize_results(files: list[dict]) -> list[dict]:

    candidates = []

    for file in files:

        if not file.get("id"):
            continue

        candidates.append({
            "source": "drive",
            "file_id": file["id"],
            "filename": file.get("title", ""),
            "content": (
                file.get("contentSnippet")
                or file.get("title", "")
            )[:1500],
            "path": file.get("viewUrl", ""),
            "extension": file.get("fileExtension") or ""
        })

    return candidates

# --------------------------------------------------
# Public Search Function
# --------------------------------------------------

async def drive_candidates(
    user_id: str,
    query: str,
    limit: int = 20
) -> list[dict]:

    terms = search_terms(query)
    text_terms = terms[:4]

    if not terms:
        return []

    try:

        # First attempt: files with every term in the name, then in the text
        by_name, by_text = await asyncio.gather(
            _call(user_id, _build_query(terms, "and", "title"), limit),
            _call(user_id, _build_query(text_terms, "and"), limit),
        )
        # No name has every term, but one may have most of them
        if not by_name and len(terms) > 1:
            by_name = await _call(user_id, _build_query(terms, "or", "title"), limit)

        files = list({file.get("id"): file for file in by_name + by_text}.values())

        # Second attempt: OR search
        if not files and len(text_terms) > 1:

            files = await _call(
                user_id,
                _build_query(text_terms, "or"),
                limit
            )

        return _normalize_results(files)

    except Exception as error:

        print(f"[Drive MCP] Search failed: {error}")

        return []


# --------------------------------------------------
# Synchronous Wrapper
# Use only from synchronous application code.
# --------------------------------------------------

def drive_candidates_sync(
    user_id: str,
    query: str,
    limit: int = 20
) -> list[dict]:

    try:
        asyncio.get_running_loop()

    except RuntimeError:
        return asyncio.run(
            drive_candidates(user_id, query, limit)
        )

    raise RuntimeError(
        "An event loop is already running. "
        "Use 'await drive_candidates(user_id, query)' instead."
    )
