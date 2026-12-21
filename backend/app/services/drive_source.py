import asyncio
import json
import re
import httpx2
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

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


# --------------------------------------------------
# OAuth Authentication
# --------------------------------------------------

def _token() -> str:

    if not SECRETS_FILE.exists():
        raise FileNotFoundError(
            f"OAuth credentials not found: {SECRETS_FILE}"
        )

    creds = (
        Credentials.from_authorized_user_file(
            str(TOKEN_FILE), SCOPES
        )
        if TOKEN_FILE.exists()
        else None
    )

    if not creds or not creds.valid:

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(SECRETS_FILE),
                SCOPES
            )

            creds = flow.run_local_server(port=0)

        TOKEN_FILE.write_text(
            creds.to_json(),
            encoding="utf-8"
        )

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
            ),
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
