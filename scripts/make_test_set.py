"""Build ai_eval/test_set.csv: 80 synthetic passwords, 20 per category.

None of these are real people's passwords:
  * common      - taken from the public SecLists ranking
  * patterned   - hand-written leet / keyboard walks / invented name + year
  * random      - generated with a seeded RNG
  * passphrase  - random words from the EFF diceware long list
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passguard import config as C  # noqa: E402

# Invented names only (checked to be non-celebrity, made-up spellings).
PATTERNED = [
    # leet substitutions
    "P@ssw0rd1", "Tr0ub4dor!", "S3cur1ty#", "W3lc0me2024", "M0nk3y!!",
    "Dr@g0nfly7", "L0g1n@123",
    # keyboard walks
    "qwertyuiop", "1qaz2wsx3edc", "zxcvbnm,./", "asdfghjkl;", "!QAZ2wsx",
    "poiuytrewq9",
    # invented name + year / date
    "Zorvel1994", "Marenka2001!", "Tobrin_1987", "Quilla2015", "Fenwick0612",
    "Ysolde1999", "Brannoc@2022",
]
SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?/"


def main() -> None:
    rng = random.Random(C.SEED)
    ranked = pd.read_csv(C.CLEAN_LIST_CSV, keep_default_na=False,
                         usecols=["rank", "password"], nrows=1_000_000)

    # common: 5 from each band so the set spans "very common" to "rank ~10k"
    bands = [(1, 100), (101, 1_000), (1_001, 5_000), (5_001, 10_000)]
    common = []
    for lo, hi in bands:
        pool = ranked[(ranked["rank"] >= lo) & (ranked["rank"] <= hi)]
        common += pool.sample(5, random_state=rng.randrange(1 << 30)).password.tolist()

    alphabet = ("abcdefghijklmnopqrstuvwxyz" "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                "0123456789" + SYMBOLS)
    rand = ["".join(rng.choice(alphabet) for _ in range(rng.choice([8, 10, 12, 14, 16])))
            for _ in range(20)]

    # EFF long diceware list: designed for passphrases, neutral vocabulary.
    from passguard.data import download
    eff = download("https://www.eff.org/files/2016/07/18/eff_large_wordlist.txt",
                   C.DATA_RAW / "words" / "eff_large_wordlist.txt")
    words = [ln.split("\t")[1] for ln in eff.read_text(encoding="utf-8").splitlines()
             if "\t" in ln]
    words = [w for w in words if w.isalpha() and 4 <= len(w) <= 8]
    phrases = []
    for i in range(20):
        k = rng.choice([3, 4, 4, 5])
        ws = rng.sample(words, k)
        sep = rng.choice(["-", " ", "", ".", "_"])
        if i % 3 == 0:
            ws = [w.capitalize() for w in ws]
        phrases.append(sep.join(ws))

    rows = ([("common", p) for p in common] + [("patterned", p) for p in PATTERNED]
            + [("random", p) for p in rand] + [("passphrase", p) for p in phrases])
    df = pd.DataFrame(rows, columns=["category", "password"])
    df.insert(0, "id", [f"T{i:02d}" for i in range(1, len(df) + 1)])
    assert len(df) == 80 and df.password.is_unique
    df.to_csv(C.AI_EVAL / "test_set.csv", index=False)
    print(df.groupby("category").size())


if __name__ == "__main__":
    main()
