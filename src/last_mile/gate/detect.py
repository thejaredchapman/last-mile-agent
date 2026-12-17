"""Find and replace personal data, then look for anything left that could be personal data."""

import re
import unicodedata
from collections.abc import Callable

from last_mile.gate.vocabulary import ALLOWED

PLACEHOLDER = re.compile(r"\[(?:EMAIL|PHONE|CARD|ADDRESS|NAME)_[0-9]+\]")

_EMAILS = [
    re.compile(r"[\w.+-]+\s?@\s?[\w-]+(?:\.[\w-]+)+"),
    # "jo dot lee at example dot com"
    re.compile(
        r"(?<![\w.+-])[\w.+-]+(?:\s+dot\s+[\w+-]+)*(?:\s*\(at\)\s*|\s*\[at\]\s*|\s+at\s+)"
        r"(?:[\w-]+(?:\s*\(dot\)\s*|\s*\[dot\]\s*|\s+dot\s+))+(?:com|org|net|edu|io|co)\b",
        re.IGNORECASE,
    ),
]
_CARD = re.compile(r"(?<![\w-])[0-9](?:[ -]?[0-9]){12,18}(?![\w-])")
_PHONES = [
    re.compile(
        r"(?<![\w-])(?:\+?1[\s.-]?)?(?:\([0-9]{3}\)|[0-9]{3})[\s.-]*[0-9]{3}[\s.-]*[0-9]{4}(?![\w-])"
    ),
    re.compile(r"(?<![\w-])[0-9]{3}[.-][0-9]{4}(?![\w-])"),
]
_NOT_STREET_WORD = r"(?!(?:a|and|day|days|in|is|item|items|my|no|of|on|the|to|week|weeks)\b)"
_ADDRESSES = [
    re.compile(
        rf"\b[0-9]{{1,5}}\s+(?:{_NOT_STREET_WORD}[A-Za-z0-9'.]+\s+){{1,3}}?"
        r"(?:street|st|road|rd|avenue|ave|lane|ln|way|court|ct|drive|dr|boulevard|blvd|place|"
        r"circle|terrace)\b\.?"
        r"(?:,?\s*(?:apt|apartment|unit|suite|#)\.?\s*\w+)?"
        r"(?:,\s*[A-Za-z .]+,\s*[A-Za-z]{2}\s+[0-9]{5}(?:-[0-9]{4})?)?",
        re.IGNORECASE,
    ),
    re.compile(r"\bP\.?\s?O\.?\s?Box\s+[0-9]+", re.IGNORECASE),
]

# Identifiers that are not personal data and must not trip the number checks.
_REFERENCES = re.compile(
    r"\b(?:QMX[0-9]{9}|QM[0-9]{6}|QO-[A-Z]{3}-[A-Z0-9]{2}|[0-9]{4}-[0-9]{2}-[0-9]{2}|"
    r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4}|[0-9]{1,3}[PL])\b"
)
_SENSITIVE = re.compile(
    r"\b[0-9]{3}-[0-9]{2}-[0-9]{4}\b|\b[A-Z]{2}[0-9]{2}(?:\s?[A-Z0-9]{4}){3,}|"
    r"(?i:\b(?:ssn|social security|passport|password|date of birth|dob|driver'?s licen[cs]e)\b)"
)
_LONG_NUMBER = re.compile(r"[0-9](?:[\s().+/-]*[0-9]){6,}")
_NUMBER_WORD = r"(?:zero|oh|one|two|three|four|five|six|seven|eight|nine)"
_SPELLED_NUMBER = re.compile(rf"\b{_NUMBER_WORD}(?:[\s,-]+{_NUMBER_WORD}){{3,}}\b", re.IGNORECASE)
_ADDRESS_HINT = re.compile(
    r"\b(?:street|road|avenue|lane|boulevard|court|drive|apartment|apt|suite|zip|postcode)\b|"
    r"\b[0-9]{5}\b",
    re.IGNORECASE,
)
_PERSON_CUE = re.compile(
    r"\b(?:sister|brother|wife|husband|partner|mom|mum|dad|mother|father|son|daughter|friend|"
    r"neighbou?r|roommate|boss|colleague|coworker|name is|named|ask for|care of|c/o|attention|attn)"
    r"\b(?![\s,:]*(?:is |named )?\[NAME_[0-9]+\])",
    re.IGNORECASE,
)
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_STOPWORDS = frozenset(
    """a an and are be been but can did do for from have hello help hi i i'm in is it me my not of
    on or order please refund return so still thank thanks that the there this to was were when
    where why will with would you your""".split()
)


class Placeholders:
    """Map real values to placeholders. Its repr never shows the values."""

    def __init__(self) -> None:
        self._by_value: dict[tuple[str, str], str] = {}
        self._values: dict[str, str] = {}

    def add(self, kind: str, value: str) -> str:
        key = (kind, value.casefold())
        if key not in self._by_value:
            number = sum(1 for k, _ in self._by_value if k == kind) + 1
            self._by_value[key] = f"[{kind}_{number}]"
            self._values[self._by_value[key]] = value
        return self._by_value[key]

    def resolve(self, placeholder: str) -> str:
        return self._values[placeholder]

    def __repr__(self) -> str:
        return f"Placeholders({len(self._values)} hidden)"


def normalise(text: str) -> str:
    """Fold look-alike characters and drop invisible ones that can split a value."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cf", "Cc"))


def luhn_ok(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        digit = int(char)
        if index % 2:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return total % 10 == 0


def _substitute(
    pattern: re.Pattern[str],
    text: str,
    kind: str,
    found: Placeholders,
    accept: Callable[[str], bool] = lambda _: True,
) -> str:
    return pattern.sub(
        lambda m: found.add(kind, m.group()) if accept(m.group()) else m.group(), text
    )


def replace(text: str, known_names: list[str], found: Placeholders) -> str:
    for pattern in _EMAILS:
        text = _substitute(pattern, text, "EMAIL", found)
    text = _substitute(
        _CARD, text, "CARD", found, lambda value: luhn_ok(re.sub(r"[^0-9]", "", value))
    )
    for pattern in _PHONES:
        text = _substitute(pattern, text, "PHONE", found)
    for pattern in _ADDRESSES:
        text = _substitute(pattern, text, "ADDRESS", found)
    # Longest first, so a full name becomes one placeholder.
    parts = {part for name in known_names for part in [name, *name.split()] if len(part) > 1}
    for part in sorted(parts, key=lambda p: (-len(p), p)):
        pattern = re.compile(rf"(?<![\w\[]){re.escape(part)}(?![\w\]])", re.IGNORECASE)
        text = _substitute(pattern, text, "NAME", found)
    return text


def unresolved(text: str) -> str | None:
    """Return a reason code if replaced text could still hold personal data."""
    if _SENSITIVE.search(text):
        return "sensitive_content"
    if any(c.isalpha() and not unicodedata.name(c, "").startswith("LATIN") for c in text):
        return "unsupported_script"
    bare = _REFERENCES.sub(" ", PLACEHOLDER.sub(" ", text))
    if "@" in bare or re.search(r"\bdot\s+(?:com|org|net)\b", bare, re.IGNORECASE):
        return "unresolved_contact"
    if _ADDRESS_HINT.search(bare):
        return "unresolved_address"
    if _LONG_NUMBER.search(bare) or _SPELLED_NUMBER.search(bare):
        return "unresolved_number"
    if _PERSON_CUE.search(text):
        return "unresolved_name"
    for word in _WORD.findall(bare):
        folded = word.casefold().replace("’", "'").removesuffix("'s")
        if word[0].isupper() and folded not in ALLOWED:
            return "unresolved_name"
    return None


def looks_english(text: str) -> bool:
    words = [w.casefold().replace("’", "'") for w in _WORD.findall(PLACEHOLDER.sub(" ", text))]
    return len(words) < 5 or sum(w in _STOPWORDS for w in words) / len(words) >= 0.15
