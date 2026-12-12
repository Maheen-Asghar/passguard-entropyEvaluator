# How Much Is a "Bit" Worth? Measuring Password Guessability Against the Entropy Model

*PassGuard Entropy Evaluator · project report (draft)*
*Data snapshot: 2 December 2026*

> Numbers below come from the notebooks in `notebooks/` and the CSV/JSON
> outputs in `data/processed/`. If you re-run the pipeline, update the
> numbers marked ⟲. The item marked **TODO** needs your input: the
> denominator decision (§2.3).

---

## 1. Introduction

Password strength meters and composition policies usually rely on *naive
entropy*, H = L · log₂ N, where L is the length and N is the size of the
character set in use. The model assumes that every password is drawn uniformly
at random from N^L possibilities. Human-chosen passwords are nothing like that.
They concentrate on a small number of popular strings and predictable
patterns, so an attacker who guesses in order of popularity succeeds far
sooner than the entropy figure suggests.

This project quantifies that gap. It has three contributions:

1. **Measurement.** We characterise a public popularity-ranked list of one
   million passwords with frequency counts from Have I Been Pwned (HIBP). We
   fit a Zipf model and compute Bonneau's (2012) guessing metrics.
2. **A guess-success comparison.** We compare the real success-vs-guesses
   curve with the uniform model implied by the same passwords' mean naive
   entropy. This is the headline result.
3. **A public tool and an AI comparison.** A client-side web tool lets anyone
   see the same gap for their own password. A small study tests whether a
   large language model (LLM) judges strength better than the naive formula.

## 2. Data and ethics

### 2.1 Sources

| Role | Source | Notes |
|---|---|---|
| Popularity ranking | SecLists `xato-net-10-million-passwords-1000000.txt` (formerly `10-million-password-list-top-1000000.txt`) | Ordered by popularity, no counts |
| Frequencies | HIBP *Pwned Passwords* range API | k-anonymity: only the first 5 hex chars of SHA-1 are sent |
| Dictionary (for "word + digits") | google-10000-english, plus zxcvbn's English, TV, name and surname lists | zxcvbn's *passwords* list excluded to avoid circularity |
| Passphrase vocabulary (§6) | EFF long diceware list | Neutral vocabulary |

HIBP counts were fetched for **every rank from 1 to 10,000** and for a
**log-spaced sample of 3,000 ranks between 10,001 and 1,000,000**, which is
13,000 passwords in total. Only 3 of them were absent from HIBP, all in the deep
tail. Results are cached in `data/processed/hibp_counts.csv`, and the fetch
resumes if interrupted.

### 2.2 Cleaning

We stripped surrounding whitespace and removed non-printable characters,
dropped empty strings, removed duplicates (keeping the more popular rank) and
re-ranked. This changed 2 entries, dropped 1 empty and 3 duplicates, and left
**999,996 unique passwords** ⟲. For each password we recorded its length, the
character classes present (26 lower / 26 upper / 10 digits / 33 symbols), its
charset size and its naive entropy.

### 2.3 The denominator problem

A statement such as "100 guesses crack X% of accounts" needs the total number
of accounts. HIBP aggregates many breaches and does not give a clean total. We
therefore report **relative coverage**. The denominator is the estimated total
HIBP occurrences across the whole top-1M list: exact for ranks ≤ 10k, plus a
tail interpolated from the 3,000-rank sample using a rolling median in
log–log space. The total is 4.54 × 10⁹ occurrences ⟲. Every probability in
this report should be read as *"share of the occurrences of the top-1M list"*,
not as a share of all accounts on the internet.

The pipeline also supports a clean denominator.
`PASSGUARD_DENOMINATOR=rockyou` switches to the aggregated
`rockyou-withcount` file (about 32.6M accounts, no usernames). **TODO:
confirm with your supervisor whether this file is acceptable**, and if it is,
re-run and add those results as a robustness check.

### 2.4 Ethics

Only public, aggregated lists are used. No usernames, e-mail addresses or
account identifiers are downloaded or stored. HIBP queries reveal only a
5-character hash prefix, which matches about 800 to 1,000 unrelated hashes. The
AI test set (§6) is synthetic. Its "common" items come from the public list,
and the rest are hand-written patterns with invented names, seeded random
strings, or diceware passphrases. It contains no real person's password.

## 3. Distribution and Zipf fit

### 3.1 Descriptive statistics

| | Top 10k | Top 1M |
|---|---:|---:|
| Mean / median length | 6.65 / 7 | 7.56 / 7 |
| Digits only | 19.8% | 16.5% |
| Lowercase only | 71.0% | 35.4% |
| Dictionary word + digits | 4.5% | 10.2% |
| Contains uppercase | 1.1% | 8.6% |
| Contains a symbol | 0.1% | 0.9% |
| Mean naive entropy | 29.6 bits | 36.3 bits |

*Table 1 ⟲. Source: `data/processed/descriptive_summary.csv`.*

![Figure 1](figures/fig1_length.png)
*Figure 1. Length distribution. Most passwords are 6 to 8 characters long,
the length that minimum-length policies push people towards.*

![Figure 2](figures/fig2_composition.png)
*Figure 2. Character-class composition. In the top 10k, 91% of passwords are
lowercase-only or digits-only. Symbols are almost absent throughout.*

Popular passwords are short and use a single character class. The share of
"word + digits" doubles from the head to the long tail. People who avoid the
very top passwords mostly do so by appending digits.

### 3.2 Zipf fit

We model frequency against rank as f(r) ∝ r^(−s), using the exact HIBP counts
for the top 10,000. The interpolated tail is never used for fitting.

* **Primary: `powerlaw` MLE** (Clauset, Shalizi and Newman, 2009) on the
  distribution of counts. If rank-frequency follows r^(−s), counts follow a
  power law with α = 1 + 1/s. The fit selected x_min = 291,982 occurrences
  (n_tail = 1,522 passwords) and α = 2.364, giving
  **s = 0.733, 95% bootstrap CI [0.701, 0.773]** ⟲. The bootstrap used 300
  resamples with x_min held fixed.
* **Goodness of fit.** KS distance D = 0.020. The likelihood-ratio test of
  power law against lognormal gives R = −0.94, p = 0.35, so **neither model is
  significantly preferred**.
* **Cross-check: truncated-Zipf MLE on ranks ≤ 5,000** gives
  s = 0.880, 95% CI [0.757, 0.967] (300 bootstrap resamples of passwords). The
  OLS log–log slope over the same range is 0.849. It is shown for reference
  only, because least-squares on log–log plots is biased.

![Figure 3](figures/fig3_zipf.png)
*Figure 3. Rank–frequency on log–log axes. The shaded band beyond rank 5,000
is excluded from rank-based fits (see the text).*

![Figure 3b](figures/fig3b_ccdf.png)
*Figure 3b. Tail CCDF with power-law and lognormal fits.*

**Interpretation.** All estimators put s between about 0.7 and 0.9. That is
consistent with earlier studies of leaked password corpora, which report s
somewhat below 1. The estimates differ for two reasons. The `powerlaw` fit
describes only the extreme head (above x_min), while the rank MLE covers ranks
1 to 5,000. The data also curve visibly: the top ~20 passwords fall more
steeply than the body. The inconclusive lognormal test agrees with this. A
pure power law describes the data well but not uniquely.

**Why the cut at rank 5,000.** Our ranking comes from the Xato list but our
counts come from HIBP. Near Xato rank 10k, some passwords have far fewer HIBP
occurrences than their rank suggests. Other passwords that HIBP would rank
there are not in our sample at all. When sorted by count, this produces the
artificial "cliff" in Figure 3. Fitting through it pushed the OLS slope to
1.21, which is spurious.

## 4. Guess-success vs. the entropy model

### 4.1 Metrics (Bonneau, 2012)

* **Naive entropy**: H = L · log₂ N, averaged over the 1M passwords:
  **H̄ = 36.3 bits** (30.2 bits weighted by frequency) ⟲.
* **Min-entropy**: H∞ = −log₂ p₁. The most common password, `123456`
  (210 million HIBP occurrences), alone accounts for 4.6% of the occurrences,
  so **H∞ = 4.4 bits** ⟲.
* **β-success rate**: λ_β = Σ_{i≤β} p_i, the probability of success within β
  guesses for an attacker who guesses in order of popularity.

| β (guesses) | λ_β (real) | Uniform model β / 2^36.3 | Real ÷ uniform |
|---:|---:|---:|---:|
| 1 | 4.6% | 1.2 × 10⁻¹¹ | 3.9 × 10⁹ |
| 10 | 13.0% | 1.2 × 10⁻¹⁰ | 1.1 × 10⁹ |
| 100 | **21.7%** | 1.2 × 10⁻⁹ | **1.8 × 10⁸** |
| 1,000 | 36.5% | 1.2 × 10⁻⁸ | 3.0 × 10⁷ |
| 10,000 | 56.3% | 1.2 × 10⁻⁷ | 4.7 × 10⁶ |
| 100,000 | 82.1%* | 1.2 × 10⁻⁶ | 6.8 × 10⁵ |

*Table 2 ⟲. Source: `data/processed/beta_success.csv`. \*Ranks above 10k use
the interpolated tail. Relative coverage, see §2.3.*

### 4.2 The key chart

![Figure 4](figures/fig4_guess_curve.png)
*Figure 4. Probability of success against number of guesses. Blue shows the
real distribution (dashed beyond rank 10k, where the tail is interpolated).
Orange shows the uniform model with the same mean naive entropy.*

**Headline.** An attacker who tries just the 100 most popular passwords covers
**21.7%** of the list's occurrences. A uniform 36-bit model predicts about one
in a billion. The two curves are **8 orders of magnitude apart at β = 100**.
The gap narrows only slowly, and is still more than 10⁶ at β = 10⁴. The
mean naive entropy says 36 bits. The min-entropy, which governs the weakest
accounts, is 4.4 bits. Naive entropy therefore says almost nothing about
resistance to an online, rate-limited attacker, which is exactly the threat
model in which only the first few hundred guesses matter.

The same curve (`web/curve.json`, 130 points) drives the chart in the web tool,
so the report and the tool show identical numbers.

## 5. The web tool

The tool is a single static page, `web/index.html`, hosted on GitHub Pages.
`.github/workflows/pages.yml` publishes `web/` on every push.

| Panel | What it shows |
|---|---|
| Specimen | Password field with show/hide. Example passwords and a cryptographically random generator |
| Verdict | *Realistic guess number*: leak rank if listed, otherwise zxcvbn guesses (the smaller of the two). Tier: Critical, Weak, Moderate or Strong |
| Scale | One log₁₀ ruler with the naive 2^H, zxcvbn and leak-rank estimates, attack-time thresholds, and the size of the overestimate |
| 01 Naive entropy | Detected charsets (26/26/10/33), L, N, H in bits, the formula |
| 02 Pattern-aware | zxcvbn-ts log₁₀ guesses, score, matched patterns (dictionary + l33t, keyboard walk, year…), feedback |
| 03 Leak check | "Found at rank #N" (exact `Map` lookup in `top100k.txt`) and the share of accounts the top-N cover |
| 04 Time to crack | Online (100 guesses/h) and offline fast hash (10¹⁰/s), for the entropy model and the realistic estimate |
| Figure | The guess-success curve from `curve.json`, with a marker at this password's guess number. Log or linear y-axis, plus a table view |
| Explainer | Why `P@ssw0rd1` has 59 bits but falls within about 2,000 guesses |

**Privacy by construction.** All computation runs in the browser. Chart.js,
zxcvbn-ts and the fonts are self-hosted, so the page contacts no third party. A
Content-Security-Policy with `connect-src 'self'` stops any script from sending
data to another origin. A header indicator uses the `PerformanceObserver` API
to count network requests made after the user starts typing. In testing it
stays at 0. The input disables spell-checking and autocomplete (enhanced spell
checkers can send text to a server), and the field is cleared when the page is
unloaded.

**Worked example.** For `P@ssw0rd1`: L = 9 and N = 95, so H = 59.1 bits
(about 10^17.8 guesses, or 2 years offline). zxcvbn reads it as "password"
with l33t substitutions plus "1", about 1,833 guesses (under 1 ms offline,
about 18 hours online). The overestimate is about 10¹⁵.

![Figure 5a](figures/fig5a_tool_overview.png)
*Figure 5a. The tool before any input. The header indicator confirms that no
network requests have been made. The ruler shows the attack-time thresholds
on a log₁₀ scale of guesses.*

![Figure 5b](figures/fig5b_tool_password.png)
*Figure 5b. `P@ssw0rd1` loaded. Naive entropy claims 59.1 bits (about
10^17.8 guesses, or 2 years offline). zxcvbn recognises "password" with l33t
substitutions and estimates about 1,833 guesses (an instant offline crack, or
about 18 hours online). The ruler shows the 10¹⁵ overestimate as a bracket
between the two markers. The password is not in the Xato top-100k, so the
verdict comes from the pattern-aware estimate.*

![Figure 5c](figures/fig5c_tool_curve.png)
*Figure 5c. The guess-success figure in the tool, drawn from `curve.json`.
The marker shows where `P@ssw0rd1` falls on the real curve. The side panel
repeats the dataset statistics from §4.*

Screenshots were taken with headless Chrome at a 1280 px viewport (2×,
downscaled to 1920 px) in light mode. Example inputs are loaded through
`index.html#example=N`, where N indexes the built-in example buttons, so no
password appears in a URL.

## 6. AI vs. you

### 6.1 Design

* **Test set** (`ai_eval/test_set.csv`): 80 synthetic passwords, 20 per
  category. *Common* has 5 each from ranks 1–100, 101–1k, 1k–5k and 5k–10k.
  *Patterned* covers leet, keyboard walks, and invented name + year. *Random*
  uses a seeded RNG, 8 to 16 characters, full ASCII set. *Passphrase* uses
  3 to 5 EFF diceware words with assorted separators.
* **Prompt** (`ai_eval/prompt.txt`): one fixed prompt asking for a 1–5 rating
  and a bits estimate per password, returned as JSON.
* **Runs**: 3 independent runs of **Claude Opus 5.5** (`claude-opus-5-5`) on
  2 December 2026. Each run was a fresh Claude Code subagent that received only
  the fixed prompt, with no access to files, tools, the reference data or the
  other runs. The replies were loaded with `scripts/run_llm_eval.py --ingest`.
  Because the runs went through Claude Code rather than the raw API, the
  sampling settings were not controlled and the agent's system prompt was
  present. This is noted as a limitation. `run_llm_eval.py --runs 3` repeats the
  study through the API when a key is available.
* **Reference "truth"**: the leak-list rank if the password is in the top-1M
  list, otherwise zxcvbn's guess estimate. Strong means reference ≥ 10¹⁰
  guesses (at least one second offline).
* **Statistics**: Spearman ρ with 2,000-resample bootstrap 95% CIs, Cohen's
  κ on the weak/strong split, run-to-run Spearman for consistency, and a list
  of the AI's worst misses (rated ≥ 4 but within the top 10k).

### 6.2 Results

| Estimator | Spearman ρ [95% CI] | Cohen κ | % called strong |
|---|---|---:|---:|
| Naive entropy | 0.96 [0.92, 0.98] | 0.38 | 81% |
| Pattern-aware (zxcvbn), all 80 | 0.997 [0.99, 1.00] | 1.00 | 50% |
| Pattern-aware, list-ranked only (n = 24) | 0.91 [0.75, 0.97] | — | — |
| **AI rating (1–5), mean of 3 runs** | **0.82 [0.71, 0.89]** | **0.80** | **40%** |
| **AI bits, mean of 3 runs** | **0.81 [0.69, 0.89]** | **0.90** | **50%** |

*Table 3 ⟲. Source: `data/processed/ai_comparison.csv`.*

![Figure 6](figures/fig6_ai_vs_me.png)
*Figure 6. Each estimator against the reference log₁₀ guess number.*

**Reading the baseline.** Naive entropy *ranks* the 80 passwords well
(ρ = 0.96), because the four categories differ so much in length. But it
*classifies* them poorly (κ = 0.38). It calls 81% of passwords strong when
only 50% are, which means every patterned password and some common ones get
through. The pattern-aware score agrees with the reference by construction
wherever the reference *is* zxcvbn. Its perfect κ is therefore an upper bound,
not a finding. The fair test is the list-ranked subset, where ρ = 0.91.

**The AI.** Claude Opus 5.5 was consistent across runs. Run-to-run Spearman ρ
of the ratings was 0.94 to 0.98. Its results are the mirror image of naive
entropy: it *ranks* less well than the formula (ρ = 0.82 vs 0.96) but
*classifies* much better (κ = 0.80 for ratings and 0.90 for bits, vs 0.38).

* **No worst misses.** The AI never rated a top-10k password as strong
  (rating ≥ 4). It gave all 20 common passwords a 1. It also identified every
  leet variant (`P@ssw0rd1`, `M0nk3y!!`, `Dr@g0nfly7`, …) and every keyboard
  walk (`1qaz2wsx3edc`, `!QAZ2wsx`, `poiuytrewq9`, …) as weak. These are the
  cases where naive entropy fails most badly.
* **All 8 disagreements are cautious.** On the weak/strong split, the AI
  called 8 passwords weaker than the reference and none stronger. They are 6
  three-word passphrases (e.g. `Ascend Murky Proud`, rated 3, ≈ 40 bits) and 2
  invented-name + year passwords with a symbol (`Marenka2001!`,
  `Brannoc@2022`, rated 2 to 3).
* **The lower ρ partly reflects the reference, not the AI.** For the synthetic
  passphrases and random strings, the true generation entropy is known.
  Each EFF word carries at most log₂ 7,776 ≈ 12.9 bits, so a 3-word phrase
  has at most about 39 bits, which is almost exactly the AI's estimate of 39
  to 41 bits. zxcvbn credits these phrases with about 10¹⁵ to 10¹⁷ guesses
  (50 to 58 bits) because it does not model an attacker who uses the diceware
  list. In the same way, the AI ranks 12 to 16 character random strings
  (77 to 103 bits by construction, from an 86-character alphabet) above most passphrases, which is correct
  by generation entropy, while the zxcvbn-based reference ranks them below.

In short, the LLM is a far better weak/strong *classifier* than naive entropy
and never misses a common password. Its disagreements with the reference lean
towards caution, and where the truth is known they tend to favour the AI. As a
fine-grained *ranker* of strong passwords it is coarse, because a 1–5 scale
cannot separate 60-bit from 100-bit passwords.

## 7. Limitations

* **List bias towards older leaks.** The Xato list mixes breaches from the
  2000s and early 2010s. Its ordering disagrees with HIBP in places. For
  example, `admin` is rank 1,012 in Xato but has the fifth-highest HIBP count
  (42 million). Present-day users, who are affected by password managers and
  stricter policies, are under-represented.
* **The denominator.** All probabilities are relative coverage of the top-1M
  list (§2.3). The absolute success rate against a real site's users would be
  lower, because some users choose passwords outside the top 1M. The shape and
  the size of the gap against the uniform model are the robust findings.
* **Interpolated tail.** For ranks above 10k we interpolated from 3,000
  sampled ranks. This affects λ_β for β > 10⁴ and the denominator, but not the
  Zipf fit.
* **Ranking mismatch.** Because ranks come from Xato and counts from HIBP, the
  sample near rank 10k is incomplete. We restricted rank-based fits to ranks
  ≤ 5,000 for this reason.
* **zxcvbn is an estimate.** It models a particular attacker (dictionaries,
  l33t, keyboard graphs, dates) and is not a real cracking run. Modern tools
  (hashcat rules, Markov or neural guessers) may be stronger. Using zxcvbn as
  part of the reference also makes the pattern-aware comparison partly
  circular (§6.2).
* **Bootstrap with fixed x_min** slightly understates the uncertainty of the
  `powerlaw` exponent.
* **LLM results are a snapshot.** They depend on the model version, the
  prompt and sampling, so they are recorded with the model name and date. Our
  runs went through Claude Code subagents, so the sampling settings were not
  controlled and the agent's system prompt was present. One model, three runs
  and 80 passwords give wide CIs; adding other LLMs is the obvious extension.
* **The reference is imperfect for synthetic strong passwords.** zxcvbn does
  not model diceware-aware attackers, which inflates the reference for
  passphrases (§6.2).

## 8. Conclusion

Naive entropy badly overstates the strength of human-chosen passwords. In a
million-password sample, the 100 most popular passwords cover about a fifth of
all occurrences. That is roughly 10⁸ times more than a uniform model with the
sample's own 36-bit average entropy predicts. The distribution is heavy-headed
and approximately Zipfian (s ≈ 0.7 to 0.9). It is best summarised not by its
average entropy but by its min-entropy (4.4 bits) and β-success rates.
Pattern-aware estimators such as zxcvbn track realistic guessability far
better, and the web tool makes the gap visible password by password. A
general-purpose LLM (Claude Opus 5.5) proved a surprisingly good weak/strong
judge (κ = 0.80 to 0.90 against 0.38 for naive entropy). It never rated a common
password as strong and erred only towards caution, although its 1–5 scale is
too coarse to rank strong passwords finely. Strength
meters and policies should therefore be based on guess numbers from
pattern-aware estimators and leak-list checks, not on length × charset rules.

## References

* J. Bonneau. *The Science of Guessing: Analyzing an Anonymized Corpus of 70
  Million Passwords.* IEEE Symposium on Security and Privacy, 2012.
* A. Clauset, C. R. Shalizi, M. E. J. Newman. *Power-law distributions in
  empirical data.* SIAM Review 51(4), 2009.
* J. Alstott, E. Bullmore, D. Plenz. *powerlaw: A Python package for analysis
  of heavy-tailed distributions.* PLoS ONE 9(1), 2014.
* D. L. Wheeler. *zxcvbn: Low-Budget Password Strength Estimation.* USENIX
  Security, 2016.
* D. Wang, Z. Zhang, P. Wang, J. Yan, X. Huang. *Zipf's Law in Passwords.*
  IEEE Transactions on Information Forensics and Security, 2017.
* D. Miessler et al. *SecLists.* github.com/danielmiessler/SecLists.
* T. Hunt. *Have I Been Pwned: Pwned Passwords.* haveibeenpwned.com/Passwords.
