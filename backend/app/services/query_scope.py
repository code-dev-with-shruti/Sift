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


# Words people use to ask for a file, which say nothing about the file itself.
_REQUEST_WORDS = set(
    "a about am an and any are asking at by can could do find for from get give have i im in is it "
    "locate look looking me my need of on open or our please search show tell that the this to want "
    "was were what where which with would you".split()
)
_FILE_WORDS = set(
    "doc docs document documents docx drive file files google image jpg pdf photo picture png ppt "
    "pptx presentation txt".split()
)


# \w leaves out combining marks, which would cut Hindi and other Indian words apart.
_WORD = re.compile(r"(?:[^\W_]|[\u0300-\u036f\u0900-\u0dff])+[+#]*")


def _words(text: str) -> list[str]:
    text = re.sub(r"['\u2019]s\b", "", text)  # ankit's -> ankit
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)  # GradeCalculator -> Grade Calculator
    return _WORD.findall(text.replace("'", "").lower())  # HIV_AIDS -> hiv, aids


def search_terms(query: str) -> list[str]:
    """The words of a query that describe the file: "give me ankit's resume" -> ankit, resume."""
    words = [word for word in dict.fromkeys(_words(query)) if word not in _REQUEST_WORDS]
    return [word for word in words if word not in _FILE_WORDS] or words


def is_name_match(terms: list[str], filename: str) -> bool:
    """Whether every term starts a word of the file name."""
    name_words = _words(filename)
    return bool(terms) and all(any(word.startswith(term) for word in name_words) for term in terms)
