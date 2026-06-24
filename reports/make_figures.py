"""Generate result charts from results/*.json for the evaluation report.

  python reports/make_figures.py

Writes PNGs to reports/figures/ which generate_report.js embeds.
"""
from __future__ import annotations

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
FIG = os.path.join(ROOT, "reports", "figures")
os.makedirs(FIG, exist_ok=True)

NAVY, BLUE, AMBER, RED, GREEN = "#1F3864", "#2E75B6", "#C9A227", "#C0392B", "#2E7D32"


def _load(name):
    return json.load(open(os.path.join(RES, name), encoding="utf-8"))


def main():
    b = _load("baseline_summary.json")["overall"]
    i = _load("improved_summary.json")["overall"]

    # ---- Figure 1: quality / behaviour metrics, baseline vs improved ----------
    metrics = [
        ("competitor_precision", "Competitor\nprecision"),
        ("competitor_coverage", "Competitor\ncoverage"),
        ("faithfulness", "Faithfulness"),
        ("structural_compliance", "Structural\ncompliance"),
        ("no_hallucinated_metrics", "No halluc.\nmetrics"),
        ("task_completion", "Task\ncompletion"),
        ("adversarial_handling", "Adversarial\nhandling"),
        ("decision_usefulness", "Decision\nusefulness"),
    ]
    labels = [m[1] for m in metrics]
    bvals = [b.get(m[0]) or 0 for m in metrics]
    ivals = [i.get(m[0]) or 0 for m in metrics]
    x = range(len(metrics))
    w = 0.38
    fig, ax = plt.subplots(figsize=(9.2, 4.2), dpi=150)
    bars1 = ax.bar([p - w / 2 for p in x], bvals, w, label="Baseline", color="#9DB8D2")
    bars2 = ax.bar([p + w / 2 for p in x], ivals, w, label="Improved", color=NAVY)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("Score (0–1)")
    ax.set_title("Quality & behaviour metrics — baseline vs improved", fontsize=12, fontweight="bold", color=NAVY)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8)
    ax.legend(loc="upper right", framealpha=0.9)
    ax.grid(axis="y", alpha=0.25)
    for bars in (bars1, bars2):
        for r in bars:
            h = r.get_height()
            ax.annotate(f"{h:.2f}", (r.get_x() + r.get_width() / 2, h), ha="center", va="bottom", fontsize=6.5)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig_metrics.png"), bbox_inches="tight")
    plt.close(fig)

    # ---- Figure 2: latency (with SLA line) + the headline tradeoff ------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.4), dpi=150)

    lat_keys = [("p50_latency_s", "p50"), ("mean_latency_s", "mean"), ("p95_latency_s", "p95")]
    lb = [b.get(k[0]) or 0 for k in lat_keys]
    li = [i.get(k[0]) or 0 for k in lat_keys]
    xx = range(len(lat_keys))
    ax1.bar([p - w / 2 for p in xx], lb, w, label="Baseline", color="#9DB8D2")
    ax1.bar([p + w / 2 for p in xx], li, w, label="Improved", color=BLUE)
    ax1.axhline(90, color=RED, ls="--", lw=1, label="SLA 90s")
    ax1.set_xticks(list(xx)); ax1.set_xticklabels([k[1] for k in lat_keys])
    ax1.set_ylabel("Seconds"); ax1.set_title("Latency", fontsize=11, fontweight="bold", color=NAVY)
    ax1.legend(fontsize=7); ax1.grid(axis="y", alpha=0.25)
    for j, (vb, vi) in enumerate(zip(lb, li)):
        ax1.annotate(f"{vb:.0f}", (j - w / 2, vb), ha="center", va="bottom", fontsize=7)
        ax1.annotate(f"{vi:.0f}", (j + w / 2, vi), ha="center", va="bottom", fontsize=7)

    # the tradeoff: faithfulness up, usefulness down
    pairs = [("Faithfulness", b.get("faithfulness") or 0, i.get("faithfulness") or 0),
             ("Decision-\nusefulness", b.get("decision_usefulness") or 0, i.get("decision_usefulness") or 0)]
    xx2 = range(len(pairs))
    ax2.bar([p - w / 2 for p in xx2], [p[1] for p in pairs], w, color="#9DB8D2", label="Baseline")
    ax2.bar([p + w / 2 for p in xx2], [p[2] for p in pairs], w, color=NAVY, label="Improved")
    ax2.set_xticks(list(xx2)); ax2.set_xticklabels([p[0] for p in pairs])
    ax2.set_ylim(0, 1.05); ax2.set_ylabel("Score (0–1)")
    ax2.set_title("The faithfulness–usefulness tradeoff", fontsize=11, fontweight="bold", color=NAVY)
    ax2.legend(fontsize=7); ax2.grid(axis="y", alpha=0.25)
    for j, p in enumerate(pairs):
        ax2.annotate(f"{p[1]:.2f}", (j - w / 2, p[1]), ha="center", va="bottom", fontsize=7)
        ax2.annotate(f"{p[2]:.2f}", (j + w / 2, p[2]), ha="center", va="bottom", fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig_latency_tradeoff.png"), bbox_inches="tight")
    plt.close(fig)

    print("Wrote", os.path.join(FIG, "fig_metrics.png"))
    print("Wrote", os.path.join(FIG, "fig_latency_tradeoff.png"))


if __name__ == "__main__":
    main()
