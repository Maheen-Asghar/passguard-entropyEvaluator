"""Run the fixed AI-eval prompt N times and append results to llm_responses.csv.

Option A, API (Anthropic SDK; credentials from ANTHROPIC_API_KEY or `ant auth login`):
    python scripts/run_llm_eval.py --runs 3
    python scripts/run_llm_eval.py --runs 3 --model claude-sonnet-5-5

Option B, any chat UI (ChatGPT, Gemini, Claude.ai ...):
    python scripts/run_llm_eval.py --print-prompt      # copy into the chat
    python scripts/run_llm_eval.py --ingest reply.json --model "<name>" --run 1

The model name actually served and the date are recorded on every row.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passguard import config as C  # noqa: E402

PROMPT = C.AI_EVAL / "prompt.txt"
TEST = C.AI_EVAL / "test_set.csv"
OUT = C.AI_EVAL / "llm_responses.csv"


def build_prompt() -> tuple[str, list[str]]:
    with open(TEST, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    listing = "\n".join(f"{r['id']}\t{r['password']}" for r in rows)
    return PROMPT.read_text(encoding="utf-8").replace("{PASSWORDS}", listing), \
        [r["id"] for r in rows]


def parse_reply(text: str, ids: list[str]) -> list[dict]:
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError("no JSON array found in the reply")
    items = json.loads(m.group(0))
    got = {str(i["id"]): i for i in items}
    missing = [i for i in ids if i not in got]
    if missing:
        print(f"warning: {len(missing)} ids missing from reply: {missing[:5]}...")
    return [{"id": i, "rating": got[i].get("rating"), "bits": got[i].get("bits")}
            for i in ids if i in got]


def append(rows: list[dict], model: str, run: int) -> None:
    new = not OUT.exists() or OUT.stat().st_size == 0
    with open(OUT, "a", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, ["model", "date", "run", "id", "rating", "bits"])
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({"model": model, "date": date.today().isoformat(),
                        "run": run, **r})
    print(f"run {run}: wrote {len(rows)} rows for {model}")


def run_api(model: str, runs: int, effort: str, fallback: bool) -> None:
    import anthropic

    client = anthropic.Anthropic()
    prompt, ids = build_prompt()
    for run in range(1, runs + 1):
        kwargs = dict(model=model, max_tokens=16000,
                      output_config={"effort": effort},
                      messages=[{"role": "user", "content": prompt}])
        if fallback:
            resp = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                **kwargs)
        else:
            resp = client.messages.create(**kwargs)
        if resp.stop_reason == "refusal":
            print(f"run {run}: model declined ({resp.stop_details}); skipped")
            continue
        if resp.stop_reason == "max_tokens":
            print(f"run {run}: reply truncated at max_tokens; skipped")
            continue
        text = "".join(b.text for b in resp.content if b.type == "text")
        append(parse_reply(text, ids), resp.model, run)   # record the served model


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--effort", default="medium",
                    choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--no-fallback", action="store_true",
                    help="disable server-side refusal fallback to another model")
    ap.add_argument("--print-prompt", action="store_true")
    ap.add_argument("--ingest", type=Path, help="file holding a pasted chat reply")
    ap.add_argument("--run", type=int, default=1, help="run number for --ingest")
    a = ap.parse_args()

    if a.print_prompt:
        print(build_prompt()[0])
    elif a.ingest:
        _, ids = build_prompt()
        append(parse_reply(a.ingest.read_text(encoding="utf-8"), ids), a.model, a.run)
    else:
        run_api(a.model, a.runs, a.effort, fallback=not a.no_fallback)


if __name__ == "__main__":
    main()
