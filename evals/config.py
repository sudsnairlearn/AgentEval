"""Loads eval.config.env, exports settings, and puts the Week 3 agent on sys.path.

Import this first in every eval script:  `from evals.config import CFG, ensure_agent_importable`
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # the AgentEval folder
CONFIG_PATH = os.path.join(ROOT, "eval.config.env")


def _load_env_file(path: str) -> None:
    """Minimal .env loader (no dependency on python-dotenv). Does not overwrite
    variables already set in the real environment."""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


_load_env_file(CONFIG_PATH)


def _f(name, default):
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return float(default)


def _i(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return int(default)


@dataclass
class Settings:
    nebius_api_key: str = os.environ.get("NEBIUS_API_KEY", "")
    tavily_api_key: str = os.environ.get("TAVILY_API_KEY", "")
    langsmith_api_key: str = os.environ.get("LANGSMITH_API_KEY", "")
    langsmith_project: str = os.environ.get("LANGSMITH_PROJECT", "competitor-analysis-eval")
    model_name: str = os.environ.get("MODEL_NAME", "meta-llama/Llama-3.3-70B-Instruct")
    judge_model_name: str = os.environ.get("JUDGE_MODEL_NAME", os.environ.get("MODEL_NAME", "meta-llama/Llama-3.3-70B-Instruct"))
    nebius_base_url: str = os.environ.get("NEBIUS_BASE_URL", "https://api.studio.nebius.com/v1/")
    week3_agent_path: str = os.environ.get("WEEK3_AGENT_PATH", "")
    docs_dir: str = os.environ.get("DOCS_DIR", "docs")
    max_competitors: int = _i("MAX_COMPETITORS", 3)
    searches_per_competitor: int = _i("SEARCHES_PER_COMPETITOR", 4)
    cost_per_1k_input: float = _f("COST_PER_1K_INPUT", 0.00013)
    cost_per_1k_output: float = _f("COST_PER_1K_OUTPUT", 0.00040)
    eval_sample: int = _i("EVAL_SAMPLE", 0)
    eval_concurrency: int = _i("EVAL_CONCURRENCY", 2)

    @property
    def use_langsmith(self) -> bool:
        return bool(self.langsmith_api_key)


CFG = Settings()


def _guess_week3_path() -> str:
    """Best-effort default if WEEK3_AGENT_PATH is not set: look for a sibling
    competitor-analysis-agent next to the week4 project."""
    candidates = [
        CFG.week3_agent_path,
        os.path.abspath(os.path.join(ROOT, "..", "..", "week3proj", "competitor-analysis-agent")),
        os.path.abspath(os.path.join(ROOT, "..", "competitor-analysis-agent")),
    ]
    for c in candidates:
        if c and os.path.isdir(os.path.join(c, "competitor_agent")):
            return c
    return CFG.week3_agent_path or candidates[1]


def ensure_agent_importable() -> str:
    """Put the Week 3 project on sys.path so `import competitor_agent` works, and
    export the agent-facing env vars the agent reads at runtime."""
    path = _guess_week3_path()
    if path and path not in sys.path:
        sys.path.insert(0, path)
    # Propagate settings the agent itself reads from os.environ.
    os.environ.setdefault("MODEL_NAME", CFG.model_name)
    os.environ.setdefault("NEBIUS_BASE_URL", CFG.nebius_base_url)
    os.environ["MAX_COMPETITORS"] = str(CFG.max_competitors)
    os.environ["SEARCHES_PER_COMPETITOR"] = str(CFG.searches_per_competitor)
    if CFG.docs_dir:
        os.environ["DOCS_DIR"] = CFG.docs_dir
    return path


def preflight() -> list[str]:
    """Return a list of human-readable problems; empty list means good to go."""
    problems = []
    if not CFG.nebius_api_key:
        problems.append("NEBIUS_API_KEY is empty in eval.config.env (required).")
    if not CFG.tavily_api_key:
        problems.append("TAVILY_API_KEY is empty in eval.config.env (required for web search).")
    path = _guess_week3_path()
    if not os.path.isdir(os.path.join(path, "competitor_agent")):
        problems.append(f"Could not find the Week 3 agent at '{path}'. Set WEEK3_AGENT_PATH in eval.config.env.")
    return problems


if __name__ == "__main__":
    print("Config loaded from:", CONFIG_PATH)
    print("Week 3 agent path :", _guess_week3_path())
    print("LangSmith         :", "ON" if CFG.use_langsmith else "off (local-only)")
    probs = preflight()
    print("Preflight         :", "OK" if not probs else "PROBLEMS")
    for p in probs:
        print("   -", p)
