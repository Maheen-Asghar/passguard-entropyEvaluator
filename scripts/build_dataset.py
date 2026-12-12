"""Download, clean and count the password list. Safe to re-run (cached).

    python scripts/build_dataset.py
    PASSGUARD_DENOMINATOR=rockyou python scripts/build_dataset.py   # if approved
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from passguard import config as C  # noqa: E402
from passguard import data  # noqa: E402


def main() -> None:
    C.ensure_dirs()
    print("1/4  ranked list ...")
    data.ensure_ranked_list()

    print("2/4  cleaning ...")
    df = data.load_ranked_list()
    df.to_csv(C.CLEAN_LIST_CSV, index=False)
    print("     ", df.attrs["cleaning"])

    print("3/4  web leak list ...")
    with open(C.WEB_TOP_LIST, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(df["password"].head(C.WEB_TOP_N)) + "\n")

    if C.DENOMINATOR_MODE == "rockyou":
        print("4/4  rockyou-withcount ...")
        rk = data.load_rockyou_counts()
        rk.to_csv(C.DATA_PROCESSED / "rockyou_counts.csv", index=False)
        print(f"      {len(rk):,} unique, {rk['count'].sum():,} accounts")
    else:
        print("4/4  HIBP counts (k-anonymity range API) ...")
        h = data.fetch_hibp_counts(df)
        print(f"      {len(h):,} ranks counted, {(h.hibp_count == 0).sum()} not in HIBP")
    print("done.")


if __name__ == "__main__":
    main()
