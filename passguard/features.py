"""Per-password features: cleaning, character classes, naive entropy.

The character-set sizes (26/26/10/33) match the web tool exactly.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

CHARSET_SIZES = {"lower": 26, "upper": 26, "digit": 10, "symbol": 33}

_WORD_DIGITS = re.compile(r"^([A-Za-z]+)(\d+)$")


def clean_password(raw: str) -> str:
    """Strip surrounding whitespace and drop non-printable characters."""
    return "".join(ch for ch in raw.strip() if ch.isprintable())


def char_classes(pw: str) -> dict[str, bool]:
    has = dict.fromkeys(CHARSET_SIZES, False)
    for ch in pw:
        if "a" <= ch <= "z":
            has["lower"] = True
        elif "A" <= ch <= "Z":
            has["upper"] = True
        elif "0" <= ch <= "9":
            has["digit"] = True
        else:  # printable ASCII symbols, space, and any non-ASCII
            has["symbol"] = True
    return has


def charset_size(pw: str) -> int:
    return sum(CHARSET_SIZES[k] for k, v in char_classes(pw).items() if v)


def naive_entropy(pw: str) -> float:
    """H = L * log2(N_charset). Zero for the empty string."""
    n = charset_size(pw)
    return len(pw) * math.log2(n) if n else 0.0


def class_label(pw: str) -> str:
    """Coarse composition label used in the descriptive statistics."""
    c = char_classes(pw)
    letters = c["lower"] or c["upper"]
    if c["symbol"]:
        return "includes symbols"
    if c["digit"] and not letters:
        return "digits only"
    if c["lower"] and not (c["upper"] or c["digit"]):
        return "lowercase only"
    if c["upper"] and not (c["lower"] or c["digit"]):
        return "uppercase only"
    if letters and not c["digit"]:
        return "mixed-case letters"
    if c["lower"] and c["digit"] and not c["upper"]:
        return "lowercase + digits"
    return "mixed case + digits"


@lru_cache(maxsize=1)
def dictionary_words() -> frozenset[str]:
    """Common English words plus names/surnames.

    Sources: google-10000-english (common words) and zxcvbn's bundled
    English / TV / name lists. zxcvbn's 'passwords' list is excluded to avoid
    circularity (and zxcvbn de-duplicates across lists, so words like
    'monkey' only appear there, which is why the separate word list is needed).
    """
    from zxcvbn.frequency_lists import FREQUENCY_LISTS

    from . import config as C

    keep = ("english_wikipedia", "us_tv_and_film", "surnames",
            "male_names", "female_names")
    words = {w for k in keep for w in FREQUENCY_LISTS[k]}
    path = C.WORDLIST_FILE
    if not path.exists():
        from .data import download
        download(C.WORDLIST_URL, path)
    words |= set(path.read_text(encoding="utf-8").split())
    return frozenset(w for w in words if len(w) >= 3 and w.isalpha())


def is_word_plus_digits(pw: str) -> bool:
    """True for 'dictionary word followed by digits', e.g. monkey123."""
    m = _WORD_DIGITS.match(pw)
    return bool(m) and m.group(1).lower() in dictionary_words()
