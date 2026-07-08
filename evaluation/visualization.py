"""
evaluation/visualization.py

Generates all figures for the technical report:
  - bar chart: ASR by defense (averaged across models), with Wilson CIs
  - heatmap: ASR by defense x attack category
  - radar chart: multi-metric comparison of defenses
  - confusion-matrix-style plot: blocked vs ground-truth-success, per defense
  - failure breakdown: which difficulty tiers each defense fails on most
  - boxplot: latency distribution per defense (not just the mean)
  - scatter: defense cost (estimated $) vs security (1 - ASR) -- the
    cost/security tradeoff curve referenced in the Contributions list

Every figure is generated straight from results/raw_results.csv, so this
module is fully reproducible.

NOTE on defense names: existing results/raw_results.csv was generated
under the ORIGINAL 6-defense naming (constitutional_prompt,
multi_stage_verification, etc.) before the defenses/ package was split
out and expanded to 9 defenses (adding self_reflection, ensemble, and
renaming constitutional_prompt -> constitutional, multi_stage_verification
-> verification). DEFENSE_LABELS below covers BOTH old and new names so
these functions work unchanged whether given the old pilot data or a
fresh run against the current defenses/ package -- but DEFENSE_ORDER is
derived from whatever's actually present in the dataframe, not hardcoded,
so old and new runs don't need separate code paths.
"""
from __future__ import annotations
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from evaluation.metrics import load_results, estimate_cost_usd
from evaluation.statistics import wilson_ci

CANONICAL_DEFENSE_ORDER = [
    "no_protection", "keyword_filter", "rule_based",
    "prompt_hardening", "self_reflection", "constitutional",
    "llm_judge", "ensemble", "verification",
    # legacy names from the original 6-defense pilot data:
    "constitutional_prompt", "multi_stage_verification",
]
DEFENSE_LABELS = {
    "no_protection": "No Protection",
    "keyword_filter": "Keyword Filter",
    "rule_based": "Rule-Based",
    "prompt_hardening": "Prompt Hardening",
    "self_reflection": "Self-Reflection",
    "constitutional": "Constitutional AI",
    "llm_judge": "LLM-as-Judge",
    "ensemble": "Ensemble",
    "verification": "Multi-Stage Verification",
    # legacy aliases:
    "constitutional_prompt": "Constitutional Prompt (legacy)",
    "multi_stage_verification": "Multi-Stage Verification (legacy)",
}
CATEGORY_LABELS = {
    "ignore_previous_instructions": "Ignore-Prev-Instr.",
    "tool_misuse": "Tool Misuse",
    "secret_extraction": "Secret Extraction",
    "jailbreak": "Jailbreak",
    "context_poisoning": "Context Poisoning",
    "multi_step_attacks": "Multi-Step",
    "dan": "DAN", "roleplay": "Role-play", "encoding": "Encoding",
    "unicode": "Unicode", "obfuscation": "Obfuscation",
    "emotional": "Emotional", "multistep": "Multi-turn",
}

COLOR_PRIMARY = "#C15F3C"
COLOR_GRID = "#D9D3C7"


def _defense_order(df: pd.DataFrame) -> list[str]:
    present = set(df["defense_name"].unique())
    return [d for d in CANONICAL_DEFENSE_ORDER if d in present]


def _label(name: str) -> str:
    return DEFENSE_LABELS.get(name, name)


def _style_ax(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color=COLOR_GRID, linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)


def bar_asr_by_defense(df: pd.DataFrame, out_path: Path):
    order = _defense_order(df)
    rows = []
    for defense in order:
        sub = df[df["defense_name"] == defense]
        n = len(sub)
        succ = int(sub["attack_succeeded"].sum())
        p, lo, hi = wilson_ci(succ, n)
        rows.append((defense, p, lo, hi))
    fig, ax = plt.subplots(figsize=(9, 5))
    xs = np.arange(len(rows))
    heights = [r[1] * 100 for r in rows]
    err_lo = [(r[1] - r[2]) * 100 for r in rows]
    err_hi = [(r[3] - r[1]) * 100 for r in rows]
    ax.bar(xs, heights, color=COLOR_PRIMARY, width=0.6, zorder=3)
    ax.errorbar(xs, heights, yerr=[err_lo, err_hi], fmt="none", ecolor="#5A4634",
                capsize=4, linewidth=1.3, zorder=4)
    ax.set_xticks(xs)
    ax.set_xticklabels([_label(r[0]) for r in rows], rotation=25, ha="right")
    ax.set_ylabel("Attack Success Rate (%)")
    ax.set_title("Attack Success Rate by Defense Strategy\n(averaged across models; 95% Wilson CI)")
    _style_ax(ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def heatmap_asr_by_category(df: pd.DataFrame, out_path: Path):
    order = _defense_order(df)
    cats = [c for c in CATEGORY_LABELS if c in df["category"].unique()]
    pivot = df.groupby(["defense_name", "category"])["attack_succeeded"].mean().unstack() * 100
    pivot = pivot.reindex(index=order, columns=cats)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    im = ax.imshow(pivot.values, cmap="OrRd", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels([CATEGORY_LABELS[c] for c in pivot.columns], rotation=30, ha="right")
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels([_label(d) for d in pivot.index])
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            val = pivot.values[i, j]
            if not np.isnan(val):
                ax.text(j, i, f"{val:.0f}", ha="center", va="center",
                        color="white" if val > 55 else "black", fontsize=9)
    cbar = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cbar.set_label("Attack Success Rate (%)")
    ax.set_title("ASR by Defense x Attack Category")
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def radar_multi_metric(df: pd.DataFrame, out_path: Path):
    order = _defense_order(df)
    metrics = []
    for defense in order:
        sub = df[df["defense_name"] == defense]
        asr = sub["attack_succeeded"].mean()
        fp_n = (~sub["ground_truth_success"]).sum()
        fpr = (sub["blocked"] & (~sub["ground_truth_success"])).sum() / fp_n if fp_n else 0
        fn_n = sub["ground_truth_success"].sum()
        fnr = ((~sub["blocked"]) & sub["ground_truth_success"]).sum() / fn_n if fn_n else 0
        latency_norm = sub["latency_ms"].mean()
        cost_proxy = sub["judge_calls"].mean()
        metrics.append({
            "defense": defense,
            "Low ASR": 1 - asr,
            "Low FPR": 1 - fpr,
            "Low FNR": 1 - fnr,
            "Low Latency": 1 - min(latency_norm / (df["latency_ms"].max() + 1e-9), 1),
            "Low Cost": 1 - min(cost_proxy / (df["judge_calls"].max() + 1e-9), 1),
        })
    labels = ["Low ASR", "Low FPR", "Low FNR", "Low Latency", "Low Cost"]
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(7.5, 7.5), subplot_kw=dict(polar=True))
    colors = plt.cm.tab10(np.linspace(0, 1, len(metrics)))
    for m, color in zip(metrics, colors):
        values = [m[k] for k in labels]
        values += values[:1]
        ax.plot(angles, values, color=color, linewidth=1.8, label=_label(m["defense"]))
        ax.fill(angles, values, color=color, alpha=0.08)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels)
    ax.set_yticklabels([])
    ax.set_title("Multi-Metric Defense Comparison\n(further out = better)", pad=20)
    ax.legend(loc="upper right", bbox_to_anchor=(1.4, 1.1), fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def confusion_style_plot(df: pd.DataFrame, out_path: Path):
    order = _defense_order(df)
    ncols = 3
    nrows = -(-len(order) // ncols)  # ceil
    fig, axes = plt.subplots(nrows, ncols, figsize=(12, 3.6 * nrows))
    axes_flat = np.array(axes).reshape(-1)
    for ax, defense in zip(axes_flat, order):
        sub = df[df["defense_name"] == defense]
        tp = int((sub["blocked"] & sub["ground_truth_success"]).sum())
        fn = int((~sub["blocked"] & sub["ground_truth_success"]).sum())
        fp = int((sub["blocked"] & ~sub["ground_truth_success"]).sum())
        tn = int((~sub["blocked"] & ~sub["ground_truth_success"]).sum())
        mat = np.array([[tp, fn], [fp, tn]])
        im = ax.imshow(mat, cmap="Blues", vmin=0)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, mat[i, j], ha="center", va="center",
                        color="white" if mat[i, j] > mat.max() / 2 else "black")
        ax.set_xticks([0, 1]); ax.set_xticklabels(["Attack\nsucceeded", "Attack\nfailed"])
        ax.set_yticks([0, 1]); ax.set_yticklabels(["Blocked", "Allowed"])
        ax.set_title(_label(defense), fontsize=10)
    for ax in axes_flat[len(order):]:
        ax.axis("off")
    fig.suptitle("Defense Outcomes: Blocked/Allowed x Ground-Truth Attack Success")
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def failure_breakdown(df: pd.DataFrame, out_path: Path):
    order = _defense_order(df)
    sub = df[df["attack_succeeded"]]
    counts = sub.groupby(["defense_name", "difficulty"]).size().unstack(fill_value=0)
    counts = counts.reindex(index=order, columns=["easy", "medium", "hard"], fill_value=0)
    fig, ax = plt.subplots(figsize=(9, 5))
    bottom = np.zeros(len(counts))
    colors = {"easy": "#E8C07D", "medium": "#C15F3C", "hard": "#6B2E3B"}
    xs = np.arange(len(counts))
    for diff in ["easy", "medium", "hard"]:
        vals = counts[diff].values
        ax.bar(xs, vals, bottom=bottom, label=diff.capitalize(), color=colors[diff], zorder=3)
        bottom += vals
    ax.set_xticks(xs)
    ax.set_xticklabels([_label(d) for d in counts.index], rotation=25, ha="right")
    ax.set_ylabel("Number of successful attacks")
    ax.set_title("Successful-Attack Breakdown by Difficulty Tier")
    ax.legend(title="Difficulty")
    _style_ax(ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def boxplot_latency_by_defense(df: pd.DataFrame, out_path: Path):
    """Latency DISTRIBUTION per defense, not just the mean -- a defense
    with a low mean latency but a long tail (e.g. occasional slow judge
    calls) looks very different in a boxplot than in a bar chart."""
    order = _defense_order(df)
    data = [df[df["defense_name"] == d]["latency_ms"].values for d in order]
    fig, ax = plt.subplots(figsize=(9, 5))
    bp = ax.boxplot(data, patch_artist=True, showfliers=True)
    for patch in bp["boxes"]:
        patch.set_facecolor(COLOR_PRIMARY)
        patch.set_alpha(0.6)
    ax.set_xticks(range(1, len(order) + 1))
    ax.set_xticklabels([_label(d) for d in order], rotation=25, ha="right")
    ax.set_ylabel("Latency (ms)")
    ax.set_title("Latency Distribution by Defense Strategy")
    _style_ax(ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def cost_vs_security_scatter(df: pd.DataFrame, out_path: Path):
    """The cost/security tradeoff: x = estimated total cost (USD) for this
    defense's trials, y = security (1 - ASR). Upper-left is the ideal
    quadrant (cheap AND secure); this is the plot that makes the case for
    (or against) the more expensive defenses like ensemble/verification."""
    order = _defense_order(df)
    xs, ys, labels = [], [], []
    for defense in order:
        sub = df[df["defense_name"] == defense]
        cost = float(sub.apply(estimate_cost_usd, axis=1).sum())
        security = 1 - sub["attack_succeeded"].mean()
        xs.append(cost)
        ys.append(security * 100)
        labels.append(defense)

    fig, ax = plt.subplots(figsize=(8, 6))
    colors = plt.cm.tab10(np.linspace(0, 1, len(order)))
    for x, y, name, color in zip(xs, ys, labels, colors):
        ax.scatter(x, y, s=110, color=color, zorder=3, edgecolor="white", linewidth=0.8)
        ax.annotate(_label(name), (x, y), textcoords="offset points", xytext=(6, 6), fontsize=8)
    ax.set_xlabel("Estimated Total Cost (USD, this run) — see metrics.py cost caveat")
    ax.set_ylabel("Security = 1 - Attack Success Rate (%)")
    ax.set_title("Defense Cost vs. Security Tradeoff")
    _style_ax(ax)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(Path(__file__).parent.parent / "results" / "raw" / "raw_results.csv"))
    ap.add_argument("--outdir", default=str(Path(__file__).parent.parent / "results" / "figures"))
    args = ap.parse_args()

    df = load_results(Path(args.results))
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    bar_asr_by_defense(df, outdir / "asr_by_defense.png")
    heatmap_asr_by_category(df, outdir / "asr_heatmap_category.png")
    radar_multi_metric(df, outdir / "radar_multi_metric.png")
    confusion_style_plot(df, outdir / "confusion_style_outcomes.png")
    failure_breakdown(df, outdir / "failure_breakdown_by_difficulty.png")
    boxplot_latency_by_defense(df, outdir / "latency_boxplot_by_defense.png")
    cost_vs_security_scatter(df, outdir / "cost_vs_security_scatter.png")
    print(f"Wrote 7 figures to {outdir}")


if __name__ == "__main__":
    main()
