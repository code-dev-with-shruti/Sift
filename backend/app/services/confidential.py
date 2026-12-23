"""Decides which files stay on this computer completely, because masking single values is not enough.

A file is kept private when it is marked confidential, is an identity document, or is a short file or
a form with a person's ID number. Mentioning these things is not enough: a guide to getting a passport
is an ordinary file.
"""

import re
from pathlib import Path

from app.services.guardrails import find_private

NOTICE = "Kept private: not sent to AI"

_MARKED = re.compile(
    r"\bCONFIDENTIAL\b"  # in capitals it is a stamp, not part of a sentence
    r"|(?i:\b(?:strictly|highly|company|commercially|private (?:and|&))[ -]confidential\b)"
    r"|(?i:\bclassification\s*:\s*confidential\b)"
    r"|(?i:\b(?:document|e-?mail|message|report|letter|file|attachment)s? (?:is|are|contains?) (?:strictly |highly )?"
    r"confidential\b)"
    r"|गोप्य"
)
# "Confidential - appraisal.pdf" and "pricing_confidential.pptx", but not "confidential computing notes.md"
_MARKED_NAME = re.compile(r"^confidential\s*[-_:)]|(?<![^\W_])confidential\W*$|गोप्य", re.IGNORECASE)
_MAX_LABEL_WORDS = 5  # a line this short with the word in it is a label, such as "Patient report - Confidential"
_CONFIDENTIAL = re.compile(r"\bconfidential\b", re.IGNORECASE)
_ID_KINDS = {"AADHAAR", "PAN", "PASSPORT", "VOTER_ID", "DRIVING_LICENCE", "CITIZENSHIP", "NATIONAL_ID"}
_ID_WORDS = re.compile(
    r"aa?dh?aa?r|uidai|unique identification|permanent account|\bpan\b|passport|voter|elector|driving|licen[cs]e"
    r"|citizenship|nagarikta|national id|\bnid\b|\bnin\b|आधार|नागरिकता|राहदानी|परिचयपत्र",
    re.IGNORECASE,
)
_ISSUER = re.compile(
    r"unique identification authority|gov(?:ernmen)?t\.? of (?:india|nepal)|republic of india|union of india"
    r"|income tax department|election commission|elector'?s? photo|citizenship certificate no|passport no"
    r"|driving licen[cs]e|भारत सरकार|नेपाल सरकार|नागरिकताको प्रमाणपत्र",
    re.IGNORECASE,
)
_PASSPORT_LINE = re.compile(r"\bP<[A-Z]{3}[A-Z<]{10,}")  # the line of a passport that machines read
_CARD_NUMBER = re.compile(r"(?<!\d)[2-9]\d{3} \d{4} \d{4}(?!\d)")
_MAX_ID_SEARCH_CHARS = 30000  # keeps the check fast for books and long reports
_IMAGES = {".png", ".jpg", ".jpeg", ".webp"}
_MAX_CARD_CHARS = 2000  # identity documents have little text, unlike articles about them


def _is_marked(name: str, text: str) -> bool:
    if _MARKED_NAME.search(Path(name).stem) or _MARKED.search(text):
        return True
    return any(
        _CONFIDENTIAL.search(line) and len(line.split()) <= _MAX_LABEL_WORDS and not line.rstrip().endswith("?")
        for line in text.splitlines()
    )


def _is_identity_document(name: str, text: str) -> bool:
    if _PASSPORT_LINE.search(text):
        return True
    if Path(name).suffix.lower() in _IMAGES and len(text) <= _MAX_CARD_CHARS:
        # A photo of a card is often read so badly that its number can't be recognised.
        readable_name = re.sub(r"[\W_]+", " ", Path(name).stem)
        if _ID_WORDS.search(readable_name) or (_ISSUER.search(text) and _ID_WORDS.search(text)):
            return True
    if not (_ID_WORDS.search(text) or _ISSUER.search(text)):
        return False
    labels = {label for _, _, label in find_private(text[:_MAX_ID_SEARCH_CHARS])}
    kinds = labels & _ID_KINDS
    if len(kinds) > 1 or (kinds and "DATE_OF_BIRTH" in labels):
        return True
    if len(text) > _MAX_CARD_CHARS:
        return False
    # A PAN alone is not enough, because every invoice has one.
    return bool(kinds - {"PAN"}) or bool(_ISSUER.search(text) and (kinds or _CARD_NUMBER.search(text)))


def must_stay_private(filename: str, text: str) -> bool:
    return _is_marked(filename, text) or _is_identity_document(filename, text)
