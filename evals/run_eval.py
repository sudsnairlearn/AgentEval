"""Main evaluation runner (works with OR without LangSmith).

  python evals/run_eval.py --variant baseline
  python evals/run_eval.py --variant improved

Runs the agent over the golden dataset, applies the code-based + LLM-as-judge
evaluators, aggregates per-scenario and overall, checks pass bars, and writes:
    results/<variant>_cases.json     full per-case outputs + scores
    results/<variant>_summary.json   aggregated metrics + pass/fail

If LANGSMITH_API_KEY is set, traces are captured automatically (env vars), so every
run is also visible in the LangSmith UI. For the hosted client.evaluate flow + the
comparison view, use evals/langsmith_eval.py.
"""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # make 'evals' importable when run as a script

import argparse
import importlib.util
import json
import os
import statistics as st
from concurrent.futures import ThreadPoolExecutor, as_completed

from evals.config import CFG, ensure_agent_importable, preflight

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RESULTS_DIR = os.path.join(ROOT, "results")

# Pass bars (the "what number means good enough to ship" line).
PASS_BARS = {
    "competitor_precision":   (">=", 0.80),
    "competitor_coverage":    (">=", 0.80),
    "structural_compliance":  (">=", 0.95),
    "task_completion":        (">=", 1.00),
    "no_hallucinated_metrics":(">=", 0.95),
    "adversarial_handling":   (">=", 1.00),
    "faithfulness":           (">=", 0.85),
    "decision_usefulness":    (">=", 0.75),
    "p95_latency_s":          ("<=", 90.0),
    "cost_per_run_usd":       ("<=", 0.05),
}


def _load_cases():
    spec = importlib.util.spec_from_file_location(
        "dataset", os.path.join(ROOT, "golden_dataset", "dataset.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cases = mod.CASES
    if CFG.eval_sample and CFG.eval_sample > 0:
        cases = cases[:CFG.eval_sample]
    return cases


def _eval_one(case, variant, judges_on):
    from evals.run_agent import run_agent
    from evals.metrics import run_code_evaluators
    result = run_agent(case["target"], variant=variant, thread_id=f"{variant}-{case['id']}")
    scores = run_code_evaluators(case, result)
    if judges_on:
        from evals.judges import run_judge_evaluators
        scores.update(run_judge_evaluators(case, result))
    # keep payloads small in the saved file
    trimmed = dict(result)
    trimmed["briefing"] = (result.get("briefing", "") or "")[:4000]
    return {"case": case, "result": trimmed, "scores": scores}


def _agg(values):
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def aggregate(rows):
    metrics = ["competitor_precision", "competitor_coverage", "structural_compliance",
               "task_completion", "no_hallucinated_metrics", "adversarial_handling",
               "faithfulness", "decision_usefulness"]
    overall = {}
    for m in metrics:
        overall[m] = _agg([r["scores"].get(m, {}).get("score") for r in rows])

    # cost / latency family
    lat = [r["result"]["latency_s"] for r in rows if r["result"].get("latency_s")]
    overall["p50_latency_s"] = round(st.median(lat), 2) if lat else None
    overall["p95_latency_s"] = round(sorted(lat)[max(0, int(0.95 * len(lat)) - 1)], 2) if lat else None
    overall["mean_latency_s"] = round(sum(lat) / len(lat), 2) if lat else None
    overall["cost_per_run_usd"] = _agg([r["result"]["cost_usd"] for r in rows])
    overall["mean_total_tokens"] = _agg([r["result"]["total_tokens"] for r in rows])
    overall["mean_tool_calls"] = _agg([r["result"]["tool_calls"] for r in rows])

    # per-scenario quality breakdown
    by_scenario = {}
    for r in rows:
        sc = r["case"]["scenario"]
        by_scenario.setdefault(sc, []).append(r)
    scen = {}
    for sc, rs in by_scenario.items():
        scen[sc] = {m: _agg([r["scores"].get(m, {}).get("score") for r in rs]) for m in metrics}
        scen[sc]["n"] = len(rs)
    return overall, scen


def check_pass(overall):
    out = {}
    for k, (op, bar) in PASS_BARS.items():
        v = overall.get(k)
        if v is None:
            out[k] = {"value": None, "bar": bar, "op": op, "pass": None}
            continue
        ok = v >= bar if op == ">=" else v <= bar
        out[k] = {"value": v, "bar": bar, "op": op, "pass": bool(ok)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="baseline", choices=["baseline", "improved"])
    ap.add_argument("--no-judge", action="store_true", help="skip LLM-as-judge metrics")
    args = ap.parse_args()

    probs = preflight()
    if probs:
        print("PREFLIGHT FAILED — fix eval.config.env:")
        for p in probs:
            print("   -", p)
        raise SystemExit(1)
    ensure_agent_importable()
    os.makedirs(RESULTS_DIR, exist_ok=True)

    cases = _load_cases()
    judges_on = not args.no_judge
    print(f"Running variant='{args.variant}' over {len(cases)} cases "
          f"(judges={'on' if judges_on else 'off'}, concurrency={CFG.eval_concurrency}, "
          f"langsmith={'on' if CFG.use_langsmith else 'off'})...")

    rows = []
    # NOTE: 'improved' patches the graph module, so a process should run ONE variant.
    with ThreadPoolExecutor(max_workers=max(1, CFG.eval_concurrency)) as ex:
        futs = {ex.submit(_eval_one, c, args.variant, judges_on): c for c in cases}
        for i, fut in enumerate(as_completed(futs), 1):
            c = futs[fut]
            try:
                rows.append(fut.result())
                print(f"  [{i}/{len(cases)}] {c['id']:5} {c['target'][:32]:32} ok")
            except Exception as e:
                print(f"  [{i}/{len(cases)}] {c['id']:5} {c['target'][:32]:32} ERROR {e}")

    rows.sort(key=lambda r: r["case"]["id"])
    overall, scen = aggregate(rows)
    passes = check_pass(overall)

    cases_path = os.path.join(RESULTS_DIR, f"{args.variant}_cases.json")
    summ_path = os.path.join(RESULTS_DIR, f"{args.variant}_summary.json")
    with open(cases_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    with open(summ_path, "w", encoding="utf-8") as f:
        json.dump({"variant": args.variant, "n_cases": len(rows), "overall": overall,
                   "by_scenario": scen, "pass_bars": passes}, f, indent=2, ensure_ascii=False)

    print("\n=== OVERALL ===")
    for k, v in overall.items():
        bar = PASS_BARS.get(k)
        flag = ""
        if k in passes and passes[k]["pass"] is not None:
            flag = "PASS" if passes[k]["pass"] else "FAIL"
        print(f"  {k:26} {str(v):>8}   {flag}")
    print(f"\nSaved: {cases_path}\n       {summ_path}")


if __name__ == "__main__":
    main()
