"""Hosted evaluation via LangSmith client.evaluate (Part 4, steps 5-7).

  python evals/langsmith_eval.py --variant baseline
  python evals/langsmith_eval.py --variant improved

Wraps the same evaluators (metrics.py + judges.py) as LangSmith evaluator functions,
runs the agent as the target, and records a run under LANGSMITH_PROJECT. Diff the two
runs in the LangSmith Comparison view to get per-metric delta + per-case regressions.

Requires LANGSMITH_API_KEY and a dataset uploaded via upload_dataset.py.
"""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # make 'evals' importable when run as a script

import argparse
import os

from evals.config import CFG, ensure_agent_importable

DATASET_NAME = os.environ.get("LANGSMITH_DATASET", "competitor-eval-v1")


def _make_target(variant):
    from evals.run_agent import run_agent

    def target(inputs: dict) -> dict:
        return run_agent(inputs["target"], variant=variant)
    return target


def _code_evaluator_factory(metric_fn):
    """Adapt a metrics.py function (case, result)->dict to a LangSmith evaluator."""
    def _evaluator(run, example):
        result = run.outputs or {}
        case = {
            "target": example.inputs.get("target"),
            "expected_competitors": (example.outputs or {}).get("expected_competitors", []),
            "expected_behavior": (example.outputs or {}).get("expected_behavior", "analyze"),
            "scenario": (example.metadata or {}).get("scenario", "happy"),
        }
        r = metric_fn(case, result)
        return {"key": r["key"], "score": r["score"], "comment": r.get("comment", "")}
    _evaluator.__name__ = metric_fn.__name__
    return _evaluator


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="baseline", choices=["baseline", "improved"])
    args = ap.parse_args()
    if not CFG.use_langsmith:
        raise SystemExit("LANGSMITH_API_KEY is empty — set it in eval.config.env.")
    ensure_agent_importable()

    from langsmith import Client
    from evals import metrics, judges
    client = Client(api_key=CFG.langsmith_api_key)

    evaluators = [_code_evaluator_factory(fn) for fn in metrics.CODE_EVALUATORS] + \
                 [_code_evaluator_factory(fn) for fn in judges.JUDGE_EVALUATORS]

    results = client.evaluate(
        _make_target(args.variant),
        data=DATASET_NAME,
        evaluators=evaluators,
        experiment_prefix=f"competitor-eval-{args.variant}",
        max_concurrency=max(1, CFG.eval_concurrency),
        metadata={"variant": args.variant, "model": CFG.model_name},
    )
    print(f"Done. Experiment recorded under project '{CFG.langsmith_project}'.")
    print("Open LangSmith -> Datasets & Experiments to see scores; use Compare for delta.")
    try:
        print("Experiment:", results.experiment_name)
    except Exception:
        pass


if __name__ == "__main__":
    main()
