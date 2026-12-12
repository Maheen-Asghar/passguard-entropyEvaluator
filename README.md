# PassGuard: Entropy Evaluator

How guessable are real passwords, and how badly does "entropy" mislead us?

The project has two halves that share the same numbers:

* **Analysis** (`notebooks/`, `passguard/`): Zipf fit of the password
  distribution, Bonneau's strength metrics, and the guess-success curve
  compared with the uniform entropy model.
* **Web tool** (`web/`): a single static page where anyone can test a password.
  It loads `web/curve.json`, which notebook 03 exports.

```
passguard-entropyEvaluator/
├── passguard/            shared, unit-tested analysis code
├── scripts/              build_dataset · make_notebooks · make_test_set · run_llm_eval
├── data/raw/             downloaded lists (git-ignored)
├── data/processed/       cleaned CSVs, HIBP count cache, fit results
├── notebooks/            data · distribution · guess_curves · ai_vs_me
├── web/                  index.html, top100k.txt, curve.json, vendor/, fonts/
├── ai_eval/              test_set.csv · prompt.txt · llm_responses.csv
├── report/               report.md + figures/
└── tests/
```

## Reproduce

```powershell
pip install -r requirements.txt
python scripts/build_dataset.py          # download, clean, HIBP counts (cached, resumable)
python scripts/make_test_set.py          # 80 synthetic passwords for the AI study
python scripts/make_notebooks.py --run   # write and execute the 4 notebooks
python -m pytest -q tests
```

Figures go to `report/figures/`. The web export goes to `web/curve.json`.

### Denominator mode

To say that "100 guesses crack X% of accounts" you need the total number of
accounts. HIBP does not give that cleanly, so the default mode (`hibp`) reports
**relative coverage of the top-1M list**: exact counts for ranks 1 to 10,000 plus
an interpolated tail from 3,000 log-spaced sampled ranks.

If your supervisor approves an aggregated count file with no usernames
(`rockyou-withcount`, about 32.6M accounts), switch modes:

```powershell
$env:PASSGUARD_DENOMINATOR = "rockyou"; python scripts/build_dataset.py; python scripts/make_notebooks.py --run
```

## Web tool

Everything runs in the browser. The page loads only its own files (Chart.js,
zxcvbn-ts and the fonts are vendored), and a Content-Security-Policy with
`connect-src 'self'` blocks requests to any other origin. A header indicator
counts any network request made after you start typing.

```powershell
cd web; python -m http.server 8000      # then open http://localhost:8000
```

`fetch()` does not work from `file://`, so serve the folder over HTTP.

**GitHub Pages:** `.github/workflows/pages.yml` publishes `web/` on every push
to `main`. One-time setup: *Settings → Pages → Source: GitHub Actions*.

## AI vs. you

```powershell
python scripts/run_llm_eval.py --runs 3                       # Anthropic API
python scripts/run_llm_eval.py --print-prompt                 # or paste into any chat UI…
python scripts/run_llm_eval.py --ingest reply.json --model "<model name>" --run 1
```

Each row records the model that was actually served and the date. After that,
run `notebooks/ai_vs_me.ipynb`.

## Ethics

Only public, aggregated lists are used. HIBP is queried with k-anonymity: only
the first 5 hex characters of a SHA-1 hash are sent. The AI test set is
synthetic and contains no real person's password.
