"""Generate the analysis notebooks from source so they stay reviewable.

    python scripts/make_notebooks.py          # write notebooks/*.ipynb
    python scripts/make_notebooks.py --run    # write and execute them in order
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks"

SETUP = """\
import sys, json, warnings
from pathlib import Path
ROOT = Path.cwd().resolve().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

import numpy as np, pandas as pd, matplotlib.pyplot as plt
from passguard import config as C, data, metrics, zipf
from passguard.plotting import apply_style, save, DATA, SIGNAL, SLATE, INK, MUTED
apply_style()
pd.set_option("display.float_format", lambda v: f"{v:,.4f}")"""


def md(s):  return nbf.v4.new_markdown_cell(s.strip())
def code(s): return nbf.v4.new_code_cell(s.strip())


# --------------------------------------------------------------------------- #
DATA_NB = [
    md("""
# 01 · Data: acquisition, cleaning, descriptive statistics

**Sources**
* Ranked list: SecLists `xato-net-10-million-passwords-1000000.txt` (the file
  formerly called `10-million-password-list-top-1000000.txt`). Ordered by
  popularity, no counts.
* Counts: Have I Been Pwned *Pwned Passwords* range API. Only the first five
  hex characters of each SHA-1 hash are sent (k-anonymity). Exact counts for
  ranks 1–10,000 plus a log-spaced sample of 3,000 ranks up to 1,000,000.

**Ethics.** Both sources are public and aggregated. No usernames, emails or
account identifiers are downloaded, stored or analysed.
"""),
    code(SETUP),
    md("## Load or build the cleaned list"),
    code("""
if C.CLEAN_LIST_CSV.exists():
    df = pd.read_csv(C.CLEAN_LIST_CSV, keep_default_na=False)
else:
    df = data.load_ranked_list(); df.to_csv(C.CLEAN_LIST_CSV, index=False)
print(f"{len(df):,} unique passwords after cleaning")
df.head(10)"""),
    md("""
Cleaning rules: strip surrounding whitespace, drop non-printable characters,
drop empties, de-duplicate keeping the most popular rank, then re-rank.
Each password gets its length, character classes, charset size
(26 lower / 26 upper / 10 digits / 33 symbols) and naive entropy.
"""),
    code("""
hibp = data.fetch_hibp_counts(df, progress=False)
print(f"HIBP rows: {len(hibp):,}  |  missing from HIBP: {(hibp.hibp_count == 0).sum()}")
hibp.head()"""),
    md("## a. Descriptive statistics"),
    code("""
top10k = df[df["rank"] <= 10_000]
groups = {"Top 10k": top10k, "Top 1M": df}
summary = pd.DataFrame({
    name: {
        "passwords": len(g),
        "mean length": g.length.mean(),
        "median length": g.length.median(),
        "digits only (%)": 100 * (g.composition == "digits only").mean(),
        "lowercase only (%)": 100 * (g.composition == "lowercase only").mean(),
        "word + digits (%)": 100 * g.word_plus_digits.mean(),
        "contains symbol (%)": 100 * g.has_symbol.mean(),
        "contains uppercase (%)": 100 * g.has_upper.mean(),
        "mean naive entropy (bits)": g.H_naive.mean(),
    } for name, g in groups.items()}).T
summary.to_csv(C.DATA_PROCESSED / "descriptive_summary.csv")
summary"""),
    code("""
fig, ax = plt.subplots(figsize=(7.5, 3.6))
bins = np.arange(1, 21) - 0.5
for (name, g), color in zip(groups.items(), [DATA, SIGNAL]):
    ax.hist(g.length.clip(upper=20), bins=bins, density=True, histtype="step",
            linewidth=2, color=color, label=name)
ax.set(xlabel="Length (characters, 20 = 20+)", ylabel="Share of passwords",
       title="Figure 1. Password length distribution", xticks=range(1, 21))
ax.yaxis.set_major_formatter(plt.matplotlib.ticker.PercentFormatter(1.0))
ax.legend()
save(fig, "fig1_length")"""),
    code("""
order = ["digits only", "lowercase only", "lowercase + digits", "mixed case + digits",
         "mixed-case letters", "uppercase only", "includes symbols"]
mix = pd.DataFrame({n: g.composition.value_counts(normalize=True)
                    for n, g in groups.items()}).reindex(order).fillna(0) * 100
fig, ax = plt.subplots(figsize=(7.5, 3.8))
y = np.arange(len(order)); h = 0.38
ax.barh(y - h/2, mix["Top 10k"], h, color=DATA, label="Top 10k")
ax.barh(y + h/2, mix["Top 1M"], h, color=SIGNAL, label="Top 1M")
for yi, (a, b) in enumerate(zip(mix["Top 10k"], mix["Top 1M"])):
    ax.text(a + 0.6, yi - h/2, f"{a:.1f}%", va="center", fontsize=8, color=INK)
    ax.text(b + 0.6, yi + h/2, f"{b:.1f}%", va="center", fontsize=8, color=INK)
ax.set_yticks(y, order); ax.invert_yaxis(); ax.grid(axis="y", visible=False)
ax.set(xlabel="Share of passwords (%)", title="Figure 2. Character-class composition")
ax.legend(loc="lower right")
save(fig, "fig2_composition")
mix.round(2)"""),
    code("""
# Most common word + digits passwords, a recurring construction
top10k[top10k.word_plus_digits][["rank", "password", "length", "H_naive"]].head(15)"""),
]

# --------------------------------------------------------------------------- #
DIST_NB = [
    md("""
# 02 · Distribution and Zipf fit

Model: frequency at rank *r* follows **f(r) ∝ r^(−s)**.

* **Primary estimator:** `powerlaw` (Clauset–Shalizi–Newman MLE) on the
  distribution of counts. Rank-frequency exponent *s* relates to the count
  exponent α by **s = 1/(α − 1)**.
* **95% CI:** nonparametric bootstrap (xmin fixed at the full-sample value).
* **Goodness of fit:** KS distance *D*, and a normalised log-likelihood-ratio
  test against a lognormal (R > 0 favours the power law).
* **Cross-check:** direct truncated-Zipf MLE on ranks, bootstrapped by
  resampling passwords; and the naive OLS slope for comparison only.

Fitting uses the **exact** HIBP counts for the top 10,000; the interpolated
tail is never used. Rank-based fits stop at rank 5,000: the Xato top-10k is
not exactly HIBP's top-10k, so near rank 10k passwords that HIBP would rank
there are missing and the curve shows an artificial cliff (visible in Fig. 3).
"""),
    code(SETUP),
    code("""
hibp = pd.read_csv(C.HIBP_COUNTS_CSV, keep_default_na=False)
head = hibp[(hibp["rank"] <= C.HIBP_EXACT_TOP) & (hibp.hibp_count > 0)]
counts = np.sort(head.hibp_count.to_numpy(float))[::-1]
print(f"{len(counts):,} exact counts; total occurrences {counts.sum():,.0f}")
print(f"most common: {head.loc[head.hibp_count.idxmax(), 'password']!r} "
      f"({counts[0]:,.0f} occurrences)")"""),
    code("""
pl = zipf.fit_powerlaw(counts)
boot_pl = zipf.bootstrap_powerlaw_s(counts, pl.xmin, n_boot=300, seed=C.SEED)
pl_ci = zipf.ci(boot_pl)

head_counts = counts[: C.RANK_FIT_MAX]            # complete part of the ranking
s_rank = zipf.fit_rank_zipf(head_counts)
boot_rank = zipf.bootstrap_rank_zipf(head_counts, n_boot=300, seed=C.SEED)
rank_ci = zipf.ci(boot_rank)
s_ols = zipf.ols_loglog_s(head_counts)

result = {
    "powerlaw": {"alpha": pl.alpha, "s": pl.s, "s_ci95": pl_ci, "xmin": pl.xmin,
                 "n_tail": pl.n_tail, "ks_D": pl.ks_D,
                 "vs_lognormal_R": pl.lognormal_R, "vs_lognormal_p": pl.lognormal_p},
    "rank_mle": {"s": s_rank, "s_ci95": rank_ci},
    "ols_loglog": {"s": s_ols},
    "n_ranks": int(len(counts)), "rank_fit_max": C.RANK_FIT_MAX,
}
(C.DATA_PROCESSED / "zipf_fit.json").write_text(json.dumps(result, indent=2))
pd.DataFrame({
    "estimator": ["powerlaw MLE (counts → s)", f"truncated Zipf MLE (ranks ≤ {C.RANK_FIT_MAX:,})", f"OLS log-log, ranks ≤ {C.RANK_FIT_MAX:,} (reference)"],
    "s": [pl.s, s_rank, s_ols],
    "95% CI": [f"[{pl_ci[0]:.3f}, {pl_ci[1]:.3f}]", f"[{rank_ci[0]:.3f}, {rank_ci[1]:.3f}]", "—"],
})"""),
    code("""
verdict = ("power law preferred" if pl.lognormal_R > 0 and pl.lognormal_p < 0.05 else
           "lognormal preferred" if pl.lognormal_R < 0 and pl.lognormal_p < 0.05 else
           "neither preferred (inconclusive)")
print(f"alpha = {pl.alpha:.3f}, xmin = {pl.xmin:,.0f}, tail n = {pl.n_tail:,}")
print(f"KS D = {pl.ks_D:.4f}")
print(f"power law vs lognormal: R = {pl.lognormal_R:.2f}, p = {pl.lognormal_p:.3g} → {verdict}")"""),
    code("""
r = np.arange(1, len(counts) + 1)
fig, ax = plt.subplots(figsize=(7.5, 4.2))
ax.loglog(r, counts, ".", ms=3, color=DATA, alpha=0.55, label="HIBP count (top 10k)")
rh = r[: C.RANK_FIT_MAX]
ax.loglog(rh, head_counts.sum() * rh**-s_rank / (rh**-s_rank).sum(), color=SIGNAL,
          label=f"Zipf MLE, s = {s_rank:.3f} [{rank_ci[0]:.2f}, {rank_ci[1]:.2f}]")
ax.loglog(rh, 10**np.polyval(np.polyfit(np.log10(rh), np.log10(head_counts), 1), np.log10(rh)),
          "--", color=SLATE, linewidth=1.4, label=f"OLS slope, s = {s_ols:.3f}")
ax.axvspan(C.RANK_FIT_MAX, len(counts), color=MUTED, alpha=0.08, lw=0)
ax.text(C.RANK_FIT_MAX * 1.08, counts.max() / 3, "incomplete\\n(excluded)", fontsize=8, color=MUTED)
ax.set(xlabel="Rank (by HIBP count)", ylabel="Occurrences in HIBP",
       title="Figure 3. Rank–frequency on log–log axes")
ax.legend()
save(fig, "fig3_zipf")"""),
    code("""
fig, ax = plt.subplots(figsize=(7.5, 3.6))
pl.fit.plot_ccdf(ax=ax, color=DATA, linewidth=2, label="Empirical CCDF (x ≥ xmin)")
pl.fit.power_law.plot_ccdf(ax=ax, color=SIGNAL, linestyle="--", label=f"Power law, α = {pl.alpha:.2f}")
pl.fit.lognormal.plot_ccdf(ax=ax, color=SLATE, linestyle=":", label="Lognormal")
ax.set(xlabel="Occurrences", ylabel="P(X ≥ x)", title="Figure 3b. Tail CCDF: power law vs lognormal")
ax.legend()
save(fig, "fig3b_ccdf")"""),
    code("""
fig, ax = plt.subplots(figsize=(7.5, 3.0))
ax.hist(boot_pl, bins=40, color=DATA, alpha=0.8, label="powerlaw bootstrap")
ax.hist(boot_rank, bins=40, color=SIGNAL, alpha=0.6, label="rank-MLE bootstrap")
ax.set(xlabel="s", ylabel="Replicates", title="Bootstrap distributions of s")
ax.legend(); plt.show()"""),
]

# --------------------------------------------------------------------------- #
CURVE_NB = [
    md("""
# 03 · Guess-success vs. the entropy model

Three metrics from Bonneau, *The Science of Guessing* (IEEE S&P 2012):

| Metric | Definition |
|---|---|
| Naive entropy | H = L · log₂(N_charset) per password |
| Min-entropy | H∞ = −log₂(p₁) |
| β-success rate | λ_β = Σᵢ₌₁^β pᵢ = P(success within β guesses) |

The **headline chart** plots λ_β for the real distribution against the
uniform model β / 2^H̄, where H̄ is the mean naive entropy of the same
passwords. This notebook writes `web/curve.json`, which the web tool loads.
"""),
    code(SETUP),
    code("""
df = pd.read_csv(C.CLEAN_LIST_CSV, keep_default_na=False)
if C.DENOMINATOR_MODE == "rockyou":
    rk = pd.read_csv(C.DATA_PROCESSED / "rockyou_counts.csv", keep_default_na=False)
    model = data.rockyou_frequency_model(rk)
    H_pw = rk.password.map(__import__("passguard.features", fromlist=["x"]).naive_entropy)
    H_weights = rk["count"].to_numpy(float)
else:
    hibp = pd.read_csv(C.HIBP_COUNTS_CSV, keep_default_na=False)
    model = data.hibp_frequency_model(hibp, n_total=len(df))
    H_pw = df.H_naive
    H_weights = model["counts"]

p = metrics.probabilities(model["counts"], model["denominator"])
H_mean = float(H_pw.mean())
H_mean_weighted = float(np.average(H_pw, weights=H_weights[: len(H_pw)]))
print("denominator mode:", C.DENOMINATOR_MODE, "→", model["label"])
print(f"denominator = {model['denominator']:,.0f} | exact up to rank {model['exact_upto']:,}")
print(f"mean naive entropy H̄ = {H_mean:.2f} bits (frequency-weighted {H_mean_weighted:.2f})")"""),
    code("""
H_inf = metrics.min_entropy(p)
betas_tbl = [1, 10, 100, 1_000, 10_000, 100_000, 1_000_000]
betas_tbl = [b for b in betas_tbl if b <= len(p)]
tbl = pd.DataFrame({
    "β (guesses)": betas_tbl,
    "λ_β real": [metrics.beta_success(p, b) for b in betas_tbl],
    "uniform β/2^H̄": metrics.uniform_curve(betas_tbl, H_mean),
})
tbl["ratio real/uniform"] = tbl["λ_β real"] / tbl["uniform β/2^H̄"]
tbl.to_csv(C.DATA_PROCESSED / "beta_success.csv", index=False)
print(f"min-entropy H∞ = {H_inf:.2f} bits   vs   mean naive entropy {H_mean:.2f} bits")
tbl"""),
    code("""
betas = metrics.log_betas(len(p))
real = metrics.guess_curve(p, betas)
unif = metrics.uniform_curve(betas, H_mean)
exact = model["exact_upto"]

fig, ax = plt.subplots(figsize=(7.5, 4.4))
m = betas <= exact
ax.loglog(betas[m], real[m], color=DATA, label=r"Real distribution ($\\lambda_\\beta$)")
if (~m).any():
    ax.loglog(betas[~m], real[~m], color=DATA, linestyle=(0, (4, 2)), linewidth=1.6,
              label="Real, interpolated tail")
ax.loglog(betas, unif, color=SIGNAL, linestyle=(0, (6, 3)), label=rf"Uniform model $\\beta/2^{{{H_mean:.1f}}}$")
for b in (100, 10_000):
    if b <= len(p):
        lam = metrics.beta_success(p, b)
        ax.annotate(f"{b:,} guesses: {lam:.1%}", (b, lam), xytext=(8, -14),
                    textcoords="offset points", fontsize=8.5, color=INK)
ax.set(xlabel=r"Number of guesses $\\beta$", ylabel="P(success)",
       title="Figure 4. Guess-success: real passwords vs. the entropy model",
       ylim=(max(unif.min(), 1e-12), 1.2))
ax.legend(loc="lower right")
save(fig, "fig4_guess_curve")"""),
    md("### Export `curve.json` for the web tool"),
    code("""
zfit = json.loads((C.DATA_PROCESSED / "zipf_fit.json").read_text())
from datetime import date
payload = {
    "generated": date.today().isoformat(),
    "source": "SecLists xato-net-10-million-passwords-1000000 + HIBP Pwned Passwords",
    "denominator_mode": C.DENOMINATOR_MODE,
    "denominator_label": model["label"],
    "denominator": model["denominator"],
    "exact_upto_rank": exact,
    "n_ranks": int(len(p)),
    "H_mean_naive": round(H_mean, 3),
    "H_mean_naive_weighted": round(H_mean_weighted, 3),
    "H_min": round(H_inf, 3),
    "lambda": {str(b): float(metrics.beta_success(p, b)) for b in betas_tbl},
    "zipf": {"s": zfit["powerlaw"]["s"], "s_ci95": zfit["powerlaw"]["s_ci95"],
             "s_rank_mle": zfit["rank_mle"]["s"], "ks_D": zfit["powerlaw"]["ks_D"]},
    "attack": {"online_per_sec": C.ONLINE_GUESSES_PER_SEC,
               "offline_per_sec": C.OFFLINE_GUESSES_PER_SEC},
    "curve": {"beta": betas.tolist(),
              "real": [float(f"{v:.6g}") for v in real],
              "uniform": [float(f"{v:.6g}") for v in unif]},
}
C.CURVE_JSON.write_text(json.dumps(payload, separators=(",", ":")))
print(f"wrote {C.CURVE_JSON.relative_to(C.ROOT)} ({C.CURVE_JSON.stat().st_size/1024:.1f} KB, {len(betas)} points)")"""),
]

# --------------------------------------------------------------------------- #
AI_NB = [
    md("""
# 04 · AI vs. me

Compare three strength estimators against a reference guess number:

* **AI** – an LLM's 1–5 rating and bits estimate (`ai_eval/llm_responses.csv`,
  3 runs, model name and date recorded).
* **Naive entropy** – H = L · log₂(N).
* **Pattern-aware** – zxcvbn's log₁₀ guesses.

**Reference "truth":** leak-list rank if the password is in the top-1M list,
otherwise zxcvbn's guess estimate.

**Caveat (circularity).** For passwords not on the list, the reference *is*
zxcvbn, so the pattern-aware score agrees with it by construction on those
rows. Its ρ and κ are an upper bound; the informative comparison is AI vs
naive entropy, plus the pattern-aware score on the list-ranked subset.

**Statistics:** Spearman ρ with bootstrap 95% CIs; Cohen's κ on a weak/strong
split (strong ⇔ reference ≥ 10¹⁰ guesses, i.e. ≥ 1 s offline); the AI's worst
misses (rated strong but in the top 10k).
"""),
    code(SETUP),
    code("""
from scipy.stats import spearmanr
from zxcvbn import zxcvbn
from passguard.features import naive_entropy

test = pd.read_csv(C.AI_EVAL / "test_set.csv", keep_default_na=False)
ranked = pd.read_csv(C.CLEAN_LIST_CSV, keep_default_na=False, usecols=["rank", "password"])
rank_of = dict(zip(ranked.password, ranked["rank"]))

test["list_rank"] = test.password.map(rank_of)
test["H_naive"] = test.password.map(naive_entropy)
z = test.password.map(lambda s: zxcvbn(s))
test["zx_log10"] = z.map(lambda r: float(r["guesses_log10"]))
test["zx_score"] = z.map(lambda r: r["score"])
test["ref_log10"] = np.where(test.list_rank.notna(), np.log10(test.list_rank.fillna(1)), test.zx_log10)
test["ref_strong"] = test.ref_log10 >= 10
test.groupby("category")[["H_naive", "zx_log10", "ref_log10"]].median()"""),
    code("""
resp_path = C.AI_EVAL / "llm_responses.csv"
resp = pd.read_csv(resp_path, keep_default_na=False) if resp_path.exists() else pd.DataFrame()
resp = resp[resp.get("rating", pd.Series(dtype=str)).astype(str).str.len() > 0] if len(resp) else resp
HAVE_AI = len(resp) > 0
if HAVE_AI:
    resp["rating"] = resp.rating.astype(float); resp["bits"] = resp.bits.astype(float)
    print(resp.groupby(["model", "run"]).size().rename("rows"))
    # consistency across runs
    wide = resp.pivot_table(index="id", columns="run", values="rating")
    print("run-to-run Spearman of ratings:\\n", wide.corr(method="spearman").round(3))
    ai = resp.groupby("id")[["rating", "bits"]].mean()
    ai["rating_sd"] = resp.groupby("id").rating.std()
    test = test.merge(ai, left_on="id", right_index=True, how="left")
else:
    print("No LLM responses yet → run scripts/run_llm_eval.py (or paste results into ai_eval/llm_responses.csv).")"""),
    code("""
rng = np.random.default_rng(C.SEED)
def spearman_ci(x, y, n_boot=2000):
    x, y = np.asarray(x, float), np.asarray(y, float)
    rho = spearmanr(x, y).statistic
    idx = rng.integers(0, len(x), (n_boot, len(x)))
    boots = [spearmanr(x[i], y[i]).statistic for i in idx]
    return rho, *np.nanquantile(boots, [0.025, 0.975])

def cohen_kappa(a, b):
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return (po - pe) / (1 - pe) if pe < 1 else np.nan

estimators = {
    "Naive entropy (bits)": (test.H_naive, test.H_naive * np.log10(2) >= 10),
    "Pattern-aware (zxcvbn log10)": (test.zx_log10, test.zx_log10 >= 10),
}
if HAVE_AI:
    estimators["AI rating (1–5)"] = (test.rating, test.rating >= 4)
    estimators["AI bits"] = (test.bits, test.bits * np.log10(2) >= 10)

rows = []
for name, (score, strong) in estimators.items():
    rho, lo, hi = spearman_ci(score, test.ref_log10)
    rows.append({"estimator": name, "Spearman ρ": rho, "95% CI": f"[{lo:.2f}, {hi:.2f}]",
                 "Cohen κ (weak/strong)": cohen_kappa(strong, test.ref_strong),
                 "% called strong": 100 * np.mean(strong)})
listed = test.list_rank.notna()
rho, lo, hi = spearman_ci(test.zx_log10[listed], test.ref_log10[listed])
rows.append({"estimator": f"Pattern-aware, list-ranked only (n={listed.sum()})", "Spearman ρ": rho,
             "95% CI": f"[{lo:.2f}, {hi:.2f}]", "Cohen κ (weak/strong)": np.nan, "% called strong": np.nan})
comparison = pd.DataFrame(rows)
comparison.to_csv(C.DATA_PROCESSED / "ai_comparison.csv", index=False)
comparison"""),
    code("""
fig, axes = plt.subplots(1, 3 if HAVE_AI else 2, figsize=(10, 3.6), sharey=True)
cats = sorted(test.category.unique())
markers = dict(zip(cats, ["o", "s", "^", "D"]))
panels = [("H_naive", "Naive entropy (bits)"), ("zx_log10", "zxcvbn log₁₀ guesses")]
if HAVE_AI: panels.append(("rating", "AI rating (1–5)"))
for ax, (col, label) in zip(np.atleast_1d(axes), panels):
    for c in cats:
        s = test[test.category == c]
        ax.scatter(s[col], s.ref_log10, marker=markers[c], s=26, facecolor="none",
                   edgecolor=DATA, linewidth=1.2, label=c)
    ax.set_xlabel(label)
np.atleast_1d(axes)[0].set_ylabel("Reference log₁₀ guesses")
np.atleast_1d(axes)[0].legend(fontsize=8)
fig.suptitle("Figure 6. Estimators vs. reference guess number", x=0.01, ha="left",
             fontweight="bold", fontsize=11)
save(fig, "fig6_ai_vs_me")"""),
    code("""
if HAVE_AI:
    misses = test[(test.rating >= 4) & (test.list_rank <= 10_000)]
    display(misses.sort_values("list_rank")[["id", "category", "password", "list_rank", "rating", "bits", "zx_log10"]])
else:
    print("AI worst-miss table appears after llm_responses.csv is filled.")"""),
]


def write(name: str, cells: list) -> Path:
    nb = nbf.v4.new_notebook()
    nb["cells"] = cells
    nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3",
                                    "language": "python"}
    path = NB / name
    nbf.write(nb, path)
    return path


def main() -> None:
    NB.mkdir(exist_ok=True)
    paths = [write("data.ipynb", DATA_NB), write("distribution.ipynb", DIST_NB),
             write("guess_curves.ipynb", CURVE_NB), write("ai_vs_me.ipynb", AI_NB)]
    print("wrote", ", ".join(p.name for p in paths))
    if "--run" in sys.argv:
        for p in paths:
            print("executing", p.name)
            subprocess.run([sys.executable, "-m", "jupyter", "nbconvert", "--to",
                            "notebook", "--execute", "--inplace",
                            "--ExecutePreprocessor.timeout=1800", str(p)],
                           check=True, cwd=NB)


if __name__ == "__main__":
    main()
