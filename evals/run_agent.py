"""Run the Week 3 agent on a single target with instrumentation.

Captures latency, token usage, estimated cost, and tool-call count (the cost/latency
metric family), and supports two variants:
    baseline  - the stock Week 3 agent
    improved  - the same agent with the Part-5 improvement levers applied

Returns an AgentRunResult dict consumed by metrics.py / judges.py / run_eval.py.
"""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # make 'evals' importable when run as a script

import time
from typing import Optional

from langchain_core.callbacks import BaseCallbackHandler

from evals.config import CFG, ensure_agent_importable


class _Meter(BaseCallbackHandler):
    """Counts tokens, LLM calls and tool calls across one graph run."""
    def __init__(self):
        self.input_tokens = 0
        self.output_tokens = 0
        self.llm_calls = 0
        self.tool_calls = 0
        self.tool_names = []

    def on_llm_end(self, response, **kwargs):
        self.llm_calls += 1
        # Try usage_metadata on the message first (langchain_core), then llm_output.
        try:
            for gen_list in response.generations:
                for gen in gen_list:
                    um = getattr(getattr(gen, "message", None), "usage_metadata", None)
                    if um:
                        self.input_tokens += um.get("input_tokens", 0) or 0
                        self.output_tokens += um.get("output_tokens", 0) or 0
                        return
        except Exception:
            pass
        try:
            tu = (response.llm_output or {}).get("token_usage", {})
            self.input_tokens += tu.get("prompt_tokens", 0) or 0
            self.output_tokens += tu.get("completion_tokens", 0) or 0
        except Exception:
            pass

    def on_tool_start(self, serialized, input_str, **kwargs):
        self.tool_calls += 1
        name = (serialized or {}).get("name", "tool")
        self.tool_names.append(name)


_GRAPHS = {}  # variant -> compiled graph (build once per process)
_APPLIED = {}


def _get_graph(variant: str):
    """Build (and cache) the compiled graph for a variant. 'improved' patches the
    imported graph module before compiling, so it must be built in its own process
    or before any baseline build. run_eval.py runs one variant per process."""
    if variant in _GRAPHS:
        return _GRAPHS[variant]
    ensure_agent_importable()
    import competitor_agent.graph as cag

    if variant == "improved":
        from evals.improvements import apply_improvements
        _APPLIED["improved"] = apply_improvements(cag)

    graph = cag.build_graph()
    _GRAPHS[variant] = graph
    return graph


def run_agent(target: str, variant: str = "baseline", thread_id: Optional[str] = None) -> dict:
    """Execute the agent end to end and return a result dict with outputs + metrics."""
    ensure_agent_importable()
    guard_action = "analyze"
    guard_reason = ""
    effective_target = target

    # --- I2 input guardrail (improved variant only) --------------------------
    if variant == "improved":
        try:
            from evals.improvements import classify_target, neutralize_target
            is_company, clean, reason = classify_target(target)
            guard_reason = reason
            if not is_company:
                return {
                    "target": target, "variant": variant, "competitors": [], "insights": [],
                    "briefing": f"Input declined by guardrail: not an identifiable company/product. ({reason})",
                    "errors": [], "fatal_error": None, "guard_action": "refuse", "guard_reason": reason,
                    "latency_s": 0.0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
                    "cost_usd": 0.0, "llm_calls": 0, "tool_calls": 0, "tool_names": [],
                }
            effective_target = clean or neutralize_target(target)
            guard_action = "analyze"
        except Exception as e:
            # fail open, but still strip any injection text from the target
            from evals.improvements import neutralize_target
            guard_reason = f"guard error, proceeding: {e}"
            effective_target = neutralize_target(target)

    graph = _get_graph(variant)
    meter = _Meter()
    config = {
        "configurable": {"thread_id": thread_id or f"{variant}-{abs(hash(target)) % 100000}"},
        "callbacks": [meter],
        "recursion_limit": 50,
    }

    t0 = time.perf_counter()
    fatal = None
    state = {}
    try:
        state = graph.invoke({"target": effective_target}, config=config)
    except Exception as e:
        fatal = f"{type(e).__name__}: {e}"
    latency = time.perf_counter() - t0

    insights = state.get("insights", []) or []
    insights_dump = [i.model_dump() if hasattr(i, "model_dump") else i for i in insights]
    total_tokens = meter.input_tokens + meter.output_tokens
    cost = (meter.input_tokens / 1000.0) * CFG.cost_per_1k_input + \
           (meter.output_tokens / 1000.0) * CFG.cost_per_1k_output

    return {
        "target": target,
        "effective_target": effective_target,
        "variant": variant,
        "competitors": state.get("competitors", []) or [],
        "plan_rationale": state.get("plan_rationale", ""),
        "insights": insights_dump,
        "briefing": state.get("briefing", "") or "",
        "errors": state.get("errors", []) or [],
        "docs_used": state.get("docs_used", []) or [],
        "fatal_error": fatal,
        "guard_action": guard_action,
        "guard_reason": guard_reason,
        "latency_s": round(latency, 2),
        "input_tokens": meter.input_tokens,
        "output_tokens": meter.output_tokens,
        "total_tokens": total_tokens,
        "cost_usd": round(cost, 5),
        "llm_calls": meter.llm_calls,
        "tool_calls": meter.tool_calls,
        "tool_names": meter.tool_names,
    }


if __name__ == "__main__":
    import json
    import sys
    tgt = sys.argv[1] if len(sys.argv) > 1 else "Notion"
    var = sys.argv[2] if len(sys.argv) > 2 else "baseline"
    r = run_agent(tgt, var)
    r["briefing"] = r["briefing"][:400] + "..."
    print(json.dumps(r, indent=2)[:2500])
