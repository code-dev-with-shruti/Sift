import re


_FOLDER_SCOPE = re.compile(
    r"\b(?:in|inside|within|under|from)\s+(?:the\s+)?"
    r"(?P<folder>[A-Za-z0-9][A-Za-z0-9._ -]{0,48}?)\s+folder\b",
    re.IGNORECASE,
)
_FILE_DISCOVERY = re.compile(
    r"\b(?:file|document)\s+(?:where|that|which)\b",
    re.IGNORECASE,
)


def extract_folder_scope(query: str) -> str | None:
    match = _FOLDER_SCOPE.search(query)
    if not match:
        return None
    folder_name = " ".join(match.group("folder").split()).strip(" .")
    return folder_name or None


def is_file_discovery_query(query: str) -> bool:
    return bool(_FILE_DISCOVERY.search(query))
