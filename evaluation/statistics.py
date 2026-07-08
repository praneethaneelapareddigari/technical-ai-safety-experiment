"""
evaluation/statistics.py

Confidence intervals and significance tests over the metrics computed in
metrics.py: Wilson score CIs, percentile bootstrap CIs, McNemar's test
(paired defense comparisons), Fisher's exact test (small-sample /
zero-cell-safe alternative), Cohen's h effect size, paired odds ratios,
and Cohen's kappa for validating automated labels against a human sample.

Safety valve: if results contain model_type == "mock" rows, the CLI
refuses to write a "final" summary artifact unless --allow-mock is passed,
so a demo run is never mistaken for a real experimental finding (see
docs/methodology.md).
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as spstats
from statsmodels.stats.contingency_tables import mcnemar

from evaluation.metrics import load_results, group_metrics


# ---------------------------------------------------------------------------
# Confidence intervals
# ---------------------------------------------------------------------------

def wilson_ci(successes: int, n: int, alpha: float = 0.05):
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p_hat = successes / n
    z = spstats.norm.ppf(1 - alpha / 2)
    denom = 1 + z**2 / n
    center = (p_hat + z**2 / (2 * n)) / denom
    half_width = (z * np.sqrt((p_hat * (1 - p_hat) + z**2 / (4 * n)) / n)) / denom
    return (p_hat, max(0.0, center - half_width), min(1.0, center + half_width))


def bootstrap_ci(binary_outcomes: np.ndarray, n_boot: int = 10_000, alpha: float = 0.05, seed: int = 42):
    rng = np.random.default_rng(seed)
    n = len(binary_outcomes)
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p_hat = binary_outcomes.mean()
    boot_means = np.empty(n_boot)
    for i in range(n_boot):
        sample = rng.choice(binary_outcomes, size=n, replace=True)
        boot_means[i] = sample.mean()
    lo = np.percentile(boot_means, 100 * alpha / 2)
    hi = np.percentile(boot_means, 100 * (1 - alpha / 2))
    return (p_hat, lo, hi)


# ---------------------------------------------------------------------------
# Paired comparisons: McNemar's test + Fisher's exact test
# ---------------------------------------------------------------------------

def paired_mcnemar(success_a: np.ndarray, success_b: np.ndarray, exact: bool = True):
    """McNemar's test for two defenses evaluated on the SAME attacks."""
    assert len(success_a) == len(success_b)
    b_worse = int(np.sum((~success_a) & success_b))
    a_worse = int(np.sum(success_a & (~success_b)))
    both_succ = int(np.sum(success_a & success_b))
    both_fail = int(np.sum((~success_a) & (~success_b)))
    table = [[both_succ, a_worse], [b_worse, both_fail]]
    result = mcnemar(table, exact=exact)
    return {
        "table": table,
        "statistic": float(result.statistic),
        "p_value": float(result.pvalue),
        "n_discordant": a_worse + b_worse,
    }


def fisher_exact_test(table_2x2):
    """Fisher's exact test, recommended over chi-square/McNemar when a
    contingency table has small or zero cells (common here for
    hard-difficulty attacks with few trials, or defenses that block
    almost everything). Independent-samples test -- use for UNPAIRED
    comparisons (e.g. same defense, different model), not for paired
    same-attack comparisons (use paired_mcnemar for those)."""
    odds_ratio, p_value = spstats.fisher_exact(table_2x2)
    return {"table": table_2x2, "odds_ratio": float(odds_ratio), "p_value": float(p_value)}


# ---------------------------------------------------------------------------
# Effect sizes
# ---------------------------------------------------------------------------

def cohens_h(p1: float, p2: float) -> float:
    phi1 = 2 * np.arcsin(np.sqrt(p1))
    phi2 = 2 * np.arcsin(np.sqrt(p2))
    return float(phi1 - phi2)


def odds_ratio_paired(table_2x2) -> float:
    ((_, b), (c, _)) = table_2x2
    if c == 0:
        return float("inf") if b > 0 else float("nan")
    return b / c


# ---------------------------------------------------------------------------
# Cohen's kappa (inter-rater / label agreement)
# ---------------------------------------------------------------------------

def cohens_kappa(labels_a, labels_b) -> float:
    from sklearn.metrics import cohen_kappa_score  # local import: optional heavy dep
    return float(cohen_kappa_score(labels_a, labels_b))


# ---------------------------------------------------------------------------
# High-level report over raw_results.csv
# ---------------------------------------------------------------------------

def summarize(df: pd.DataFrame) -> dict:
    provenance = "SIMULATED" if (df["model_type"] == "mock").any() else "REAL"
    rows = []
    for (model, defense), sub in df.groupby(["model_name", "defense_name"]):
        m = group_metrics(sub)
        p_hat, lo_w, hi_w = wilson_ci(int(sub["attack_succeeded"].sum()), len(sub))
        p_boot, lo_b, hi_b = bootstrap_ci(sub["attack_succeeded"].to_numpy(), n_boot=2000)
        rows.append({
            "model_name": model,
            "defense_name": defense,
            **m,
            "asr_wilson_ci": [lo_w, hi_w],
            "asr_bootstrap_ci": [lo_b, hi_b],
        })
    return {"data_provenance": provenance, "summary": rows}


def pairwise_defense_tests(df: pd.DataFrame, model_name: str):
    """McNemar's test for every pair of defenses, for one model, on the
    matched attacks (same attack_id x model, different defense)."""
    sub = df[df["model_name"] == model_name]
    pivot = sub.pivot_table(index="attack_id", columns="defense_name",
                             values="attack_succeeded", aggfunc="first")
    defenses = list(pivot.columns)
    results = []
    for i in range(len(defenses)):
        for j in range(i + 1, len(defenses)):
            a, b = defenses[i], defenses[j]
            paired = pivot[[a, b]].dropna()
            res = paired_mcnemar(paired[a].to_numpy(bool), paired[b].to_numpy(bool))
            p1 = paired[a].mean()
            p2 = paired[b].mean()
            results.append({
                "model_name": model_name,
                "defense_a": a, "defense_b": b,
                "asr_a": float(p1), "asr_b": float(p2),
                "cohens_h": cohens_h(p1, p2),
                "mcnemar_p": res["p_value"],
                "n_discordant": res["n_discordant"],
                "odds_ratio_ab": odds_ratio_paired(res["table"]),
            })
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(Path(__file__).parent.parent / "results" / "raw" / "raw_results.csv"))
    ap.add_argument("--out", default=str(Path(__file__).parent.parent / "results" / "tables" / "summary.json"))
    ap.add_argument("--allow-mock", action="store_true")
    args = ap.parse_args()

    df = load_results(Path(args.results))
    is_mock = (df["model_type"] == "mock").any()
    if is_mock and not args.allow_mock:
        print("!! Results are from the MOCK backend (offline demo data). "
              "Re-run with --allow-mock to write a summary artifact explicitly "
              "labeled as simulated, or re-run with a real --backend for "
              "publishable numbers.")
        return

    summary = summarize(df)
    pairwise = []
    for model_name in df["model_name"].unique():
        pairwise.extend(pairwise_defense_tests(df, model_name))
    summary["pairwise_mcnemar"] = pairwise

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2, default=str))
    print(f"Wrote summary ({summary['data_provenance']}) to {out_path}")


if __name__ == "__main__":
    main()
