"""Data acquisition and cleaning.

Nothing here touches real user accounts: the ranked list is a public SecLists
file, and the HIBP range API is queried with k-anonymity (only the first five
hex characters of each SHA-1 hash leave the machine).
"""
from __future__ import annotations

import csv
import hashlib
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from . import config as C
from .features import (char_classes, charset_size, class_label, clean_password,
                       is_word_plus_digits, naive_entropy)


# --------------------------------------------------------------------------- #
# Downloads
# --------------------------------------------------------------------------- #
def download(url: str, dest: Path, chunk: int = 1 << 20) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=60,
                      headers={"User-Agent": C.HIBP_USER_AGENT}) as r:
        r.raise_for_status()
        with open(tmp, "wb") as fh:
            for block in r.iter_content(chunk):
                fh.write(block)
    tmp.replace(dest)
    return dest


def ensure_ranked_list() -> Path:
    return download(C.RANKED_LIST_URL, C.RANKED_LIST_FILE)


# --------------------------------------------------------------------------- #
# Cleaning
# --------------------------------------------------------------------------- #
def load_ranked_list(path: Path | None = None, limit: int | None = None
                     ) -> pd.DataFrame:
    """Read the popularity-ordered list, clean it, and add features.

    Rank is re-assigned after cleaning and de-duplication (first occurrence
    wins), so rank 1 is always the most popular surviving password.
    """
    path = path or ensure_ranked_list()
    seen: set[str] = set()
    rows: list[tuple[int, str, str]] = []
    dropped_empty = dropped_dupe = changed = 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        for orig_rank, line in enumerate(fh, start=1):
            raw = line.rstrip("\r\n")
            pw = clean_password(raw)
            if pw != raw:
                changed += 1
            if not pw:
                dropped_empty += 1
                continue
            if pw in seen:
                dropped_dupe += 1
                continue
            seen.add(pw)
            rows.append((orig_rank, raw, pw))
            if limit and len(rows) >= limit:
                break

    df = pd.DataFrame(rows, columns=["orig_rank", "raw", "password"])
    df.insert(0, "rank", np.arange(1, len(df) + 1))
    df = add_features(df)
    df.attrs["cleaning"] = {"changed": changed, "dropped_empty": dropped_empty,
                            "dropped_duplicate": dropped_dupe, "kept": len(df)}
    return df.drop(columns="raw")


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    pw = df["password"]
    classes = pd.DataFrame([char_classes(p) for p in pw], index=df.index)
    df = df.assign(
        length=pw.str.len(),
        has_lower=classes["lower"], has_upper=classes["upper"],
        has_digit=classes["digit"], has_symbol=classes["symbol"],
        charset=[charset_size(p) for p in pw],
        H_naive=[naive_entropy(p) for p in pw],
        composition=[class_label(p) for p in pw],
        word_plus_digits=[is_word_plus_digits(p) for p in pw],
    )
    return df


# --------------------------------------------------------------------------- #
# HIBP Pwned Passwords (range API, k-anonymity)
# --------------------------------------------------------------------------- #
def sha1_upper(pw: str) -> str:
    return hashlib.sha1(pw.encode("utf-8")).hexdigest().upper()


def _range_query(session: requests.Session, prefix: str, retries: int = 5
                 ) -> dict[str, int]:
    url = C.HIBP_RANGE_URL.format(prefix=prefix)
    for attempt in range(retries):
        try:
            r = session.get(url, timeout=30)
            if r.status_code == 429:
                time.sleep(float(r.headers.get("Retry-After", 2)))
                continue
            r.raise_for_status()
            out = {}
            for line in r.text.splitlines():
                suffix, _, n = line.partition(":")
                n = int(n)
                if n > 0:            # padding rows have count 0
                    out[suffix] = n
            return out
        except requests.RequestException:
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"HIBP range query failed for prefix {prefix}")


def hibp_sample_ranks(n_total: int) -> np.ndarray:
    """Ranks to query: every rank up to HIBP_EXACT_TOP plus a log-spaced tail."""
    head = np.arange(1, min(C.HIBP_EXACT_TOP, n_total) + 1)
    if n_total <= C.HIBP_EXACT_TOP:
        return head
    tail = np.unique(np.round(np.logspace(np.log10(C.HIBP_EXACT_TOP + 1),
                                          np.log10(n_total),
                                          C.HIBP_TAIL_SAMPLE)).astype(int))
    return np.union1d(head, tail)


def fetch_hibp_counts(df: pd.DataFrame, cache: Path = C.HIBP_COUNTS_CSV,
                      workers: int = C.HIBP_WORKERS, progress: bool = True
                      ) -> pd.DataFrame:
    """Return rank, password, sha1, hibp_count for the sampled ranks.

    Results are appended to ``cache`` as they arrive, so an interrupted run
    resumes where it stopped.
    """
    ranks = hibp_sample_ranks(len(df))
    todo = df.set_index("rank").loc[ranks, ["password"]].reset_index()
    todo["sha1"] = todo["password"].map(sha1_upper)

    done = pd.read_csv(cache, keep_default_na=False) if cache.exists() else None
    if done is not None and len(done):
        todo = todo[~todo["rank"].isin(done["rank"])]

    if len(todo):
        cache.parent.mkdir(parents=True, exist_ok=True)
        new_file = not cache.exists()
        by_prefix = todo.groupby(todo["sha1"].str[:5])
        session = requests.Session()
        session.headers.update({"User-Agent": C.HIBP_USER_AGENT,
                                "Add-Padding": "true"})
        with open(cache, "a", newline="", encoding="utf-8") as fh, \
                ThreadPoolExecutor(max_workers=workers) as pool:
            w = csv.writer(fh)
            if new_file:
                w.writerow(["rank", "password", "sha1", "hibp_count"])
            futs = {pool.submit(_range_query, session, p): g
                    for p, g in by_prefix}
            for i, fut in enumerate(as_completed(futs), 1):
                hits = fut.result()
                for row in futs[fut].itertuples():
                    w.writerow([row.rank, row.password, row.sha1,
                                hits.get(row.sha1[5:], 0)])
                if progress and i % 1000 == 0:
                    fh.flush()
                    print(f"  HIBP: {i:,}/{len(futs):,} prefixes")

    out = pd.read_csv(cache, keep_default_na=False)
    out = out.drop_duplicates("rank").sort_values("rank").reset_index(drop=True)
    return out


# --------------------------------------------------------------------------- #
# rockyou-withcount (only with supervisor approval)
# --------------------------------------------------------------------------- #
def load_rockyou_counts() -> pd.DataFrame:
    """Aggregated '<count> <password>' file. Contains no usernames."""
    if not C.ROCKYOU_COUNT_FILE.exists():
        archive = download(C.ROCKYOU_COUNT_URL,
                           C.DATA_RAW / "rockyou-withcount.txt.tar.gz")
        with tarfile.open(archive) as tf:
            member = next(m for m in tf.getmembers() if m.isfile())
            with tf.extractfile(member) as src, \
                    open(C.ROCKYOU_COUNT_FILE, "wb") as dst:
                dst.write(src.read())
    counts: dict[str, int] = {}
    with open(C.ROCKYOU_COUNT_FILE, encoding="latin-1") as fh:
        for line in fh:
            n, _, pw = line.lstrip().rstrip("\r\n").partition(" ")
            pw = clean_password(pw)
            if pw and n.isdigit():
                counts[pw] = counts.get(pw, 0) + int(n)
    df = pd.DataFrame({"password": list(counts), "count": list(counts.values())})
    return df.sort_values("count", ascending=False, ignore_index=True)


# --------------------------------------------------------------------------- #
# Frequency model used by every downstream step
# --------------------------------------------------------------------------- #
def hibp_frequency_model(hibp: pd.DataFrame, n_total: int) -> dict:
    """Exact HIBP counts for the head, interpolated counts for the tail.

    Returns per-rank counts for ranks 1..n_total and the relative-coverage
    denominator (total estimated occurrences across the whole list).
    """
    head = hibp[hibp["rank"] <= C.HIBP_EXACT_TOP]
    tail = hibp[(hibp["rank"] > C.HIBP_EXACT_TOP) & (hibp["hibp_count"] > 0)]

    head_counts = head.sort_values("rank")["hibp_count"].to_numpy(float)
    tail_ranks = np.arange(C.HIBP_EXACT_TOP + 1, n_total + 1)
    if len(tail) >= 10:
        # Smooth log-count vs log-rank with a rolling median, then interpolate.
        t = tail.sort_values("rank")
        lr = np.log10(t["rank"].to_numpy(float))
        lc = (pd.Series(np.log10(t["hibp_count"].to_numpy(float)))
              .rolling(51, center=True, min_periods=5).median().to_numpy())
        tail_counts = 10 ** np.interp(np.log10(tail_ranks), lr, lc)
    else:
        tail_counts = np.zeros(len(tail_ranks))

    counts = np.concatenate([head_counts, tail_counts])
    return {"counts": counts, "denominator": float(counts.sum()),
            "exact_upto": int(len(head_counts)),
            "label": "relative coverage of the top-1M list (HIBP counts)"}


def rockyou_frequency_model(rk: pd.DataFrame) -> dict:
    counts = rk["count"].to_numpy(float)
    return {"counts": counts, "denominator": float(counts.sum()),
            "exact_upto": int(len(counts)),
            "label": "share of RockYou accounts (rockyou-withcount)"}
