"""Project-wide paths and settings.

Every notebook and script imports from here so that the analysis and the web
tool are guaranteed to use the same inputs and the same numbers.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
WEB = ROOT / "web"
FIGURES = ROOT / "report" / "figures"
AI_EVAL = ROOT / "ai_eval"

# --- Source lists -----------------------------------------------------------
# SecLists renamed "10-million-password-list-top-1000000.txt" to the file below
# (same Xato corpus, same ordering). Ordered by popularity, no counts.
SECLISTS_BASE = (
    "https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords"
)
RANKED_LIST_URL = (
    f"{SECLISTS_BASE}/Common-Credentials/xato-net-10-million-passwords-1000000.txt"
)
RANKED_LIST_FILE = DATA_RAW / "xato-top1m.txt"

# Aggregated count file (no usernames). Only used if your supervisor approves it.
ROCKYOU_COUNT_URL = f"{SECLISTS_BASE}/Leaked-Databases/rockyou-withcount.txt.tar.gz"
ROCKYOU_COUNT_FILE = DATA_RAW / "rockyou-withcount.txt"

# Common English words, for the "dictionary word + digits" statistic.
WORDLIST_URL = ("https://raw.githubusercontent.com/first20hours/"
                "google-10000-english/master/google-10000-english.txt")
WORDLIST_FILE = DATA_RAW / "words" / "google-10000-english.txt"

# --- Denominator mode -------------------------------------------------------
#   "hibp"    -> HIBP counts; probabilities are *relative coverage* of the
#                top-1M list (exact for the top 10k, interpolated tail).
#   "rockyou" -> rockyou-withcount; clean denominator (~32.6M accounts).
DENOMINATOR_MODE = os.environ.get("PASSGUARD_DENOMINATOR", "hibp").lower()

# --- HIBP Pwned Passwords range API -----------------------------------------
HIBP_RANGE_URL = "https://api.pwnedpasswords.com/range/{prefix}"
HIBP_USER_AGENT = "passguard-entropy-research"  # generic, no personal data
HIBP_EXACT_TOP = 10_000        # exact counts for ranks 1..10k
HIBP_TAIL_SAMPLE = 3_000       # log-spaced sample of ranks 10k..1M
HIBP_WORKERS = 12
# Rank-based fits use ranks <= this. The Xato top-10k is not exactly HIBP's
# top-10k, so near rank 10k the sample is incomplete (a visible "cliff").
RANK_FIT_MAX = 5_000
HIBP_COUNTS_CSV = DATA_PROCESSED / "hibp_counts.csv"

# --- Outputs ----------------------------------------------------------------
CLEAN_LIST_CSV = DATA_PROCESSED / "ranked_clean.csv"
CURVE_JSON = WEB / "curve.json"
WEB_TOP_LIST = WEB / "top100k.txt"
WEB_TOP_N = 100_000

# --- Attack models (shared with the web tool) --------------------------------
ONLINE_GUESSES_PER_SEC = 100 / 3600      # throttled online attack: 100/hour
OFFLINE_GUESSES_PER_SEC = 1e10           # offline, fast unsalted hash

SEED = 20261202


def ensure_dirs() -> None:
    for d in (DATA_RAW, DATA_PROCESSED, WEB, FIGURES, AI_EVAL):
        d.mkdir(parents=True, exist_ok=True)
