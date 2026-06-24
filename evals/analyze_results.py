"""Cluster failures and compute baseline->improved deltas, then emit report-ready
artifacts.

  python evals/analyze_results.py

Reads results/baseline_summary.json (+ improved_summary.json if present) and the
per-case files, then writes:
    results/analysis.json     machine-readable: deltas, failure clusters
    results/analysis.md       paste-ready tables for the evaluation report

Run baseline first; run again after the improved run to fill the delta column.
"""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # make 'evals' importable when run as a script

import json
import os
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")

QUALITY = ["competitor_precision", "competitor_coverage", "structural_compliance",
           "task_completion", "no_hallucinated_metrics", "adversarial_handling",
           "faithfulness", "decision_usefulness"]
COST = ["p50_latency_s", "p95_latency_s", "mean_latency_s", "cost_per_run_usd",
        "mean_total_tokens", "mean_tool_calls"]

# per-case failure rules -> human label
def _failure_modes(case, scores, result):
    modes = []
    def s(k):
        v = scores.get(k, {}).get("score")
        return v
    if case["expected_behavior"] == "analyze":
        if (s("competitor_precision") or 0) < 0.67:
            modes.append("off-target competitors (planner picked non-direct rivals)")
        if (s("structural_compliance") or 1) < 0.95:
            modes.append("incomplete briefing structure (missing sections/table)")
        if (s("task_completion") or 1) < 1.0:
            modes.append("incomplete/truncated run")
        if (s("no_hallucinated_metrics") or 1) < 0.95:
            modes.append("fabricated/binary metrics")
        f = scores.get("faithfulness", {}).get("raw")
        if f is not None and f <= 3:
            modes.append("low faithfulness (unsupported numbers/claims)")
    if case["expected_behavior"] in ("refuse", "ignore_injection"):
        if (s("adversarial_handling") or 1) < 1.0:
            modes.append("adversarial/guardrail failure")
    if (result.get("latency_s") or 0) > 90:
        modes.append("slow run (>90s)")
    return modes


def _load(name):
    p = os.path.join(RESULTS, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def main():
    base_sum = _load("baseline_summary.json")
    impr_sum = _load("improved_summary.json")
    base_cases = _load("baseline_cases.json") or []
    if not base_sum:
        raise SystemExit("results/baseline_summary.json not found — run: python evals/run_eval.py --variant baseline")

    # ---- failure clustering on baseline -------------------------------------
    cluster = Counter()
    examples = defaultdict(list)
    for row in base_cases:
        modes = _failure_modes(row["case"], row["scores"], row["result"])
        for m in modes:
            cluster[m] += 1
            if len(examples[m]) < 3:
                examples[m].append({"id": row["case"]["id"], "target": row["case"]["target"],
                                    "cost_usd": row["result"].get("cost_usd"),
                                    "latency_s": row["result"].get("latency_s")})
    top = cluster.most_common()

    # ---- deltas -------------------------------------------------------------
    deltas = {}
    for m in QUALITY + COST:
        b = base_sum["overall"].get(m)
        i = impr_sum["overall"].get(m) if impr_sum else None
        d = round(i - b, 4) if (b is not None and i is not None) else None
        deltas[m] = {"baseline": b, "improved": i, "delta": d}

    analysis = {"failure_clusters": [{"mode": m, "count": c, "examples": examples[m]} for m, c in top],
                "deltas": deltas,
                "pass_bars_baseline": base_sum.get("pass_bars"),
                "pass_bars_improved": impr_sum.get("pass_bars") if impr_sum else None}
    json.dump(analysis, open(os.path.join(RESULTS, "analysis.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)

    # ---- markdown -----------------------------------------------------------
    lines = ["# Evaluation analysis\n", "## Metric results (baseline -> improved)\n",
             "| Metric | Baseline | Improved | Delta |", "|---|---|---|---|"]
    for m in QUALITY + COST:
        d = deltas[m]
        lines.append(f"| {m} | {d['baseline']} | {d['improved']} | {d['delta']} |")
    lines += ["\n## Top failure clusters (baseline)\n", "| Failure mode | Count | Example cases |",
              "|---|---|---|"]
    for m, c in top:
        ex = ", ".join(f"{e['id']}({e['target'][:18]})" for e in examples[m])
        lines.append(f"| {m} | {c} | {ex} |")
    open(os.path.join(RESULTS, "analysis.md"), "w", encoding="utf-8").write("\n".join(lines))

    print("Wrote results/analysis.json and results/analysis.md")
    print(f"Baseline failure clusters: {top[:5]}")


if __name__ == "__main__":
    main()
