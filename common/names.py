"""Horse name normalization so the same horse matches across sources."""

import re
import unicodedata

# Trailing foaling-place suffix: "(KY)", "(IRE)", "(GB)", "(FR)" ...
_SUFFIX_RE = re.compile(r"\s*\([A-Za-z]{2,3}\)\s*$")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9 ]+")
_SPACES_RE = re.compile(r"\s+")


def normalize_horse_name(name: str) -> str:
    """'Sovereignty (KY)' -> 'sovereignty', "Mage's  Dream" -> 'mages dream'."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = _SUFFIX_RE.sub("", text).lower()
    text = text.replace("'", "").replace("\u2019", "")  # apostrophes vanish, no space
    text = _NON_ALNUM_RE.sub(" ", text)
    return _SPACES_RE.sub(" ", text).strip()
