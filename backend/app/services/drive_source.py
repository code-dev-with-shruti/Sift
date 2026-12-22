import asyncio
import json
import logging
import re
import threading
import httpx2
import requests
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from app.core.config import DRIVE_ENABLED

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

TOKEN_FILE = PROJECT_ROOT / "drive_token.json"
SECRETS_FILE = PROJECT_ROOT / "drive_client_secret.json"

STOP = {
    "the", "a", "an", "my", "of", "for", "to",
    "in", "on", "and", "is", "where", "find",
    "show", "me", "file"
}

logger = logging.getLogger(__name__)
_auth_lock = threading.Lock()
_auth_state = "disconnected"


def drive_status() -> dict:
    if not DRIVE_ENABLED:
        return {
            "state": "disabled",
            "message": "Google Drive search is disabled. Set DRIVE_ENABLED=true in the backend environment.",
        }

    with _auth_lock:
        if _auth_state == "connecting":
            return {
                "state": "connecting",
                "message": "Google sign-in is opening in your browser.",
            }
        if _auth_state == "error":
            return {
                "state": "error",
                "message": "Google Drive could not be connected. Check the backend logs and try again.",
            }

    if not SECRETS_FILE.exists():
        return {
            "state": "setup_required",
            "message": "Add the Google OAuth client file as drive_client_secret.json in the project root.",
        }
    if not TOKEN_FILE.exists():
        return {
            "state": "disconnected",
            "message": "Connect a Google account to search its Drive files.",
        }

    try:
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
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


def _run_oauth_flow() -> None:
    global _auth_state
    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(SECRETS_FILE),
            SCOPES,
        )
        creds = flow.run_local_server(host="127.0.0.1", port=0, open_browser=True)
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    except Exception:
        logger.exception("Google Drive OAuth flow failed")
        with _auth_lock:
            _auth_state = "error"
        return

    with _auth_lock:
        _auth_state = "connected"


def connect_drive() -> dict:
    global _auth_state
    if not DRIVE_ENABLED:
        return drive_status()
    if not SECRETS_FILE.exists():
        return drive_status()

    with _auth_lock:
        if _auth_state == "connecting":
            return {
                "state": "connecting",
                "message": "Google sign-in is opening in your browser.",
            }
        _auth_state = "connecting"

    try:
        creds = (
            Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
            if TOKEN_FILE.exists()
            else None
        )
        if creds and creds.valid:
            with _auth_lock:
                _auth_state = "connected"
            return drive_status()

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
                with _auth_lock:
                    _auth_state = "connected"
                return drive_status()
            except Exception:
                logger.exception("Could not refresh Google Drive authorization; starting sign-in")

        auth_thread = threading.Thread(target=_run_oauth_flow, daemon=True)
        auth_thread.start()
    except Exception:
        logger.exception("Could not start Google Drive connection")
        with _auth_lock:
            _auth_state = "error"
        return drive_status()

    return drive_status()


def disconnect_drive() -> dict:
    global _auth_state
    if not DRIVE_ENABLED:
        return drive_status()

    with _auth_lock:
        if _auth_state == "connecting":
            raise RuntimeError("Wait for Google sign-in to finish before disconnecting.")

    if TOKEN_FILE.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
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
            TOKEN_FILE.unlink()
        except OSError as error:
            logger.exception("Could not remove the saved Google Drive authorization")
            raise RuntimeError(
                "Drive access was revoked, but Sift could not remove its local authorization file."
            ) from error

    with _auth_lock:
        _auth_state = "disconnected"
    return drive_status()


def has_drive_authorization() -> bool:
    if not DRIVE_ENABLED or not TOKEN_FILE.exists():
        return False
    try:
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    except Exception:
        logger.exception("Could not read the saved Google Drive authorization")
        return False
    return creds.valid or bool(creds.refresh_token)


# --------------------------------------------------
# OAuth Authentication
# --------------------------------------------------

def _token() -> str:

    if not SECRETS_FILE.exists():
        raise FileNotFoundError(
            f"OAuth credentials not found: {SECRETS_FILE}"
        )

    if not TOKEN_FILE.exists():
        raise RuntimeError("Google Drive is disconnected. Connect it from Sources.")

    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            raise RuntimeError("Google Drive authorization expired. Reconnect from Sources.")
        if not creds.valid:
            raise RuntimeError("Google Drive authorization is no longer valid. Reconnect from Sources.")
        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    return creds.token


# --------------------------------------------------
# Query Processing
# --------------------------------------------------

def _terms(query: str) -> list[str]:

    words = re.findall(
        r"[A-Za-z0-9&+#.-]+",
        query.lower()
    )

    return [
        word for word in words
        if word not in STOP and len(word) > 1
    ][:4]


def _build_query(terms: list[str], operator: str) -> str:

    clauses = [
        f"fullText contains '{term.replace(chr(39), '')}'"
        for term in terms
    ]

    return f" {operator} ".join(clauses)


# --------------------------------------------------
# Google Drive MCP Communication
# --------------------------------------------------

async def _call(query: str, limit: int) -> list[dict]:

    headers = {
        "Authorization": f"Bearer {_token()}"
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
    query: str,
    limit: int = 20
) -> list[dict]:

    terms = _terms(query)

    if not terms:
        return []

    try:

        # First attempt: AND search
        files = await _call(
            _build_query(terms, "and"),
            limit
        )

        # Second attempt: OR search
        if not files and len(terms) > 1:

            files = await _call(
                _build_query(terms, "or"),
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
    query: str,
    limit: int = 20
) -> list[dict]:

    try:
        asyncio.get_running_loop()

    except RuntimeError:
        return asyncio.run(
            drive_candidates(query, limit)
        )

    raise RuntimeError(
        "An event loop is already running. "
        "Use 'await drive_candidates(query)' instead."
    )
