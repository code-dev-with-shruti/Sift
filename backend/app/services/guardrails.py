"""Finds private details in text and masks them before the text is sent to an AI model.

Microsoft Presidio does the matching. It has rules for Indian IDs but none for Nepali ones, so those
are added here. Its name detection is left out: it needs a language model, and it often takes ordinary
words for names.
"""

import re
from collections import Counter
from functools import lru_cache

MIN_SCORE = 0.4

# Every replacement is one character for one, so positions stay the same as in the original text.
_SAME_LENGTH = str.maketrans({
    **{chr(0x0966 + digit): str(digit) for digit in range(10)},  # Devanagari digits
    "\u00a0": " ", "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
})

_DATE = (
    r"\b(?:\d{1,4}[-/. ]\d{1,2}[-/. ]\d{1,4}"
    r"|\d{1,2}(?:st|nd|rd|th)?[ -][A-Za-z]{3,9}[ ,-]{1,2}\d{4}"
    r"|[A-Za-z]{3,9} \d{1,2}(?:st|nd|rd|th)?,? \d{4})\b"
)

# Label, pattern, and the words that must stand near a match. No words: the pattern is enough.
_RULES = [
    # A scan with one misread digit fails Presidio's check-digit test, so nearby words count too.
    ("AADHAAR", r"\b\d{4}[- :]?\d{4}[- :]?\d{4}\b",
     ["aadhaar", "aadhar", "adhaar", "adhar", "uidai", "uid", "आधार"]),
    ("DRIVING_LICENCE", r"\b[A-Z]{2}[- ]?\d{2}[- ]?(?:19|20)\d{2}[- ]?\d{7}\b", []),
    ("DRIVING_LICENCE", r"\b\d{1,2}[- ]\d{1,3}[- ]\d{6,8}\b",
     ["license", "licence", "driving", "dl", "लाइसेन्स", "सवारी"]),
    ("PASSPORT", r"\b[A-Z]{0,2} ?\d{6,8}\b", ["passport", "राहदानी"]),
    ("VOTER_ID", r"\b(?:[A-Z]{3})?\d{6,10}\b", ["voter", "election", "elector", "epic", "मतदाता"]),
    ("CITIZENSHIP", r"\b\d{2}[-/]\d{2}[-/]\d{2}[-/]\d{4,6}\b", []),
    ("CITIZENSHIP", r"\b\d{1,7}(?:[-/ ]\d{1,8}){1,3}\b|\b\d{5,12}\b",
     ["citizenship", "citizen", "nagarikta", "नागरिकता"]),
    ("NATIONAL_ID", r"\b\d{3}[- ]?\d{3}[- ]?\d{3}[- ]?\d\b", ["national", "nid", "nin", "identity", "राष्ट्रिय"]),
    ("PAN", r"\b\d{9}\b", ["pan", "vat", "स्थायी", "प्यान"]),
    ("PHONE", r"(?<![\w+])(?:\+?(?:91|977)[- ]?|0)?[6-9]\d{4}[- ]?\d{5}\b", []),
    ("PHONE", r"(?<![\w+])(?:\+?977[- ]?)?9[678]\d[- ]?\d{3}[- ]?\d{4}\b", []),
    ("PHONE", r"(?<![\w+])\+\d{1,3}(?:[- ]?\(?\d{1,4}\)?){2,5}\b", []),
    ("PHONE", r"\b0\d{1,4}[- ]?\d{5,8}\b", ["phone", "tel", "telephone", "contact", "landline", "फोन"]),
    ("EMAIL", r"[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", []),
    ("BANK_ACCOUNT", r"\b\d{9,20}\b|\b\d{2,6}(?:[- ]\d{2,8}){2,4}\b", ["account", "acct", "ac", "bank", "ifsc", "transfer", "deposit", "खाता"]),
    ("BANK_ACCOUNT", r"(?<=\b[Aa]/[Cc]\D{0,12})\d{9,20}\b", []),
    ("BANK_ACCOUNT", r"\b[A-Z]{4}0[A-Z0-9]{6}\b", []),  # IFSC
    ("UPI_ID", r"[\w.-]{2,}@(?:upi|ybl|ibl|axl|paytm|apl|ok(?:axis|hdfcbank|icici|sbi))\b", []),
    ("DATE_OF_BIRTH", _DATE, ["birth", "dob", "born", "birthday", "जन्म"]),
    ("DATE_OF_BIRTH", rf"(?i)(?<=\bd\.\s?o\.\s?b\b\D{{0,8}}){_DATE}", []),
    ("SECRET", r"\b(?:gsk_|sk-|sk_live_|ghp_|gho_|github_pat_|hf_|xox[abp]-|AKIA|AIza)[\w-]{12,}", []),
    ("SECRET", r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*", []),  # sign-in token (JWT)
    ("SECRET", r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", []),
    ("SECRET", r"(?<=://)[^\s:/@]+:[^\s/@]+(?=@)", []),  # user:password in a connection address
    ("SECRET", r"(?i:\b\w*(?:password|passwd|pwd|secret|token|api[ _-]?key))[\"']?\s*[:=]\s*(?![\w.]+\()\S{4,}", []),
    # Without a "=" or ":", only a value with both letters and digits looks like a password.
    ("SECRET", r"(?<=(?i:password|passwd|pwd|secret|token|key)\b[^\n.:=]{0,30}\s)"
     r"(?=[^\s\d]*\d)(?=[^\sA-Za-z]*[A-Za-z])[^\s,;]{8,}", []),
]
_PRESIDIO_LABELS = {
    "IN_AADHAAR": "AADHAAR", "IN_PAN": "PAN", "IN_GSTIN": "GSTIN", "IN_VOTER": "VOTER_ID", "CREDIT_CARD": "CARD",
}


# Splits at punctuation, underscores and capitals, so "-MyPassport_K12" has the word "passport" in it.
_TOKEN = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|(?:[^\W\d_a-zA-Z]|[\u0900-\u0963])+|\d+|\s+|.", re.DOTALL)


@lru_cache(maxsize=1)
def _get_analyzer():
    import spacy
    from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
    from presidio_analyzer import predefined_recognizers as presidio
    from presidio_analyzer.context_aware_enhancers import LemmaContextAwareEnhancer
    from presidio_analyzer.nlp_engine import SpacyNlpEngine
    from spacy.tokens import Doc

    def tokenize(text):
        words, spaces = [], []
        for token in _TOKEN.findall(text):
            if token == " " and words and not spaces[-1]:
                spaces[-1] = True
            else:
                words.append(token)
                spaces.append(False)
        return Doc(nlp.vocab, words=words, spaces=spaces, lemmas=[word.lower() for word in words])

    # Presidio compares nearby words by their lemmas. Lowercase words do that job without a model to download.
    nlp = spacy.blank("en")
    nlp.max_length = 10_000_000
    nlp.tokenizer = tokenize
    nlp_engine = SpacyNlpEngine()
    nlp_engine.nlp = {"en": nlp}

    recognizers = [
        presidio.InAadhaarRecognizer(), presidio.InPanRecognizer(), presidio.InGstinRecognizer(),
        presidio.InVoterRecognizer(), presidio.CreditCardRecognizer(),
    ]
    for number, (label, pattern, nearby_words) in enumerate(_RULES):
        recognizers.append(PatternRecognizer(
            supported_entity=label,
            name=f"{label}_{number}",
            patterns=[Pattern(label, pattern, 0.1 if nearby_words else 0.6)],
            context=nearby_words or None,
            global_regex_flags=re.MULTILINE,
        ))
    return AnalyzerEngine(
        registry=RecognizerRegistry(recognizers=recognizers),
        nlp_engine=nlp_engine,
        context_aware_enhancer=LemmaContextAwareEnhancer(
            context_prefix_count=8, context_suffix_count=2, context_matching_mode="whole_word",
        ),
    )


def find_private(text: str) -> list[tuple[int, int, str]]:
    """Where private details are in text, as (start, end, label), in order and without overlaps."""
    if not text.strip():
        return []
    readable = text.translate(_SAME_LENGTH)
    versions = {readable, readable.replace("_", " ")}  # file names join words with underscores
    found = [
        result
        for version in versions
        for result in _get_analyzer().analyze(version, language="en", score_threshold=MIN_SCORE)
    ]
    # The citizenship pattern is loose, so on a tie another label is more likely to be right.
    found.sort(key=lambda result: (result.start, -result.score, result.entity_type == "CITIZENSHIP"))

    spans = []
    for result in found:
        label = _PRESIDIO_LABELS.get(result.entity_type, result.entity_type)
        if spans and result.start < spans[-1][1]:
            start, end, first_label = spans[-1]
            spans[-1] = (start, max(end, result.end), first_label)
        else:
            spans.append((result.start, result.end, label))
    return spans


def mask(text: str) -> tuple[str, Counter]:
    """Text with private details replaced by labels such as [PAN], and how many of each there were."""
    spans = find_private(text)
    for start, end, label in reversed(spans):
        text = f"{text[:start]}[{label}]{text[end:]}"
    return text, Counter(label for _, _, label in spans)


_DIGITS = r"\d[\d\-/: ]*"


def trim_cut_start(text: str) -> str:
    """Drop digits at the start of text that was cut out of a longer one: they may be half an ID number."""
    return re.sub(rf"^\s*{_DIGITS}", "", text)


def trim_cut_end(text: str) -> str:
    """Drop digits at the end of text that was cut out of a longer one: they may be half an ID number."""
    return re.sub(rf"{_DIGITS}$", "", text)


def shorten(text: str, limit: int) -> str:
    """At most limit characters, without half a number, key or address at the end."""
    if len(text) <= limit:
        return text
    return trim_cut_end(re.sub(r"\S+$", "", text[:limit]))


def excerpt(chunk: str, limit: int) -> str:
    """The first characters of a piece of a file, without half an ID number at either end."""
    text = shorten(trim_cut_start(chunk), limit)
    # A short piece may be a whole file, so a year or an amount at its end is kept.
    if sum(character.isdigit() for character in text[len(trim_cut_end(text)):]) > 4:
        text = trim_cut_end(text)
    return text.strip() or chunk[:limit]
