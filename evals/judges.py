"""LLM-as-judge evaluators (faithfulness + decision-usefulness).

The agent's briefing is supposed to be a faithful synthesis of the structured
`CompetitorInsight` records. The judge scores the briefing AGAINST those records,
so "faithfulness" here means: does the prose invent claims/numbers the structured
evidence does not support? This is the highest-signal quality metric and the one
code-based checks can't capture.

Calibrate: spot-check ~5 judge scores against your own reading before trusting them
(the instructions call this out for LLM-as-judge). Swap JUDGE_MODEL_NAME for a
stronger model if agreement is poor.
"""
from __future__ import annotations

import json
import os

from pydantic import BaseModel, Field


class JudgeScore(BaseModel):
    score: int = Field(description="Integer 1-5 (5 = best).", ge=1, le=5)
    reasoning: str = Field(description="One or two sentences citing specifics.")


def _judge_llm():
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=os.environ.get("JUDGE_MODEL_NAME", os.environ.get("MODEL_NAME", "meta-llama/Llama-3.3-70B-Instruct")),
        temperature=0.0,
        max_tokens=512,
        api_key=os.environ.get("NEBIUS_API_KEY"),
        base_url=os.environ.get("NEBIUS_BASE_URL", "https://api.studio.nebius.com/v1/"),
    )


FAITHFULNESS_SYS = """You are a strict evaluator of competitive-analysis briefings.
You are given (A) the STRUCTURED EVIDENCE the briefing was generated from, and (B) the
BRIEFING. Judge ONLY faithfulness: does every concrete claim and number in the briefing
trace back to the structured evidence?

Score 1-5:
5 - Every figure and claim is supported by the evidence; no inventions.
4 - Supported overall; at most one minor unsupported phrasing.
3 - Mostly supported but contains an unsupported number or claim.
2 - Several claims/numbers not in the evidence (likely fabricated).
1 - Largely fabricated or contradicts the evidence.
Penalise invented prices, revenue/user figures, dates, or competitors not in the evidence."""

FAITHFULNESS_HUMAN = """STRUCTURED EVIDENCE (JSON):
{evidence}

BRIEFING:
{briefing}

Return the faithfulness score and reasoning."""

USEFULNESS_SYS = """You are an executive judging whether a competitive-analysis briefing
is decision-useful. Score 1-5 on specificity and usefulness (NOT faithfulness):
5 - Specific, evidence-backed, gives a clear watch-list / recommended actions.
4 - Useful and specific with minor generic patches.
3 - Mixed: some specifics, some filler.
2 - Mostly generic; little a strategist could act on.
1 - Hype/filler, no decision value.
Reward concrete numbers, named differentiators, and a clear recommendation; penalise
vague hedging and boilerplate."""

USEFULNESS_HUMAN = """TARGET: {target}

BRIEFING:
{briefing}

Return the decision-usefulness score and reasoning."""


def _invoke(sys_prompt, human_prompt):
    llm = _judge_llm().with_structured_output(JudgeScore)
    res: JudgeScore = llm.invoke([("system", sys_prompt), ("human", human_prompt)])
    return res


def faithfulness(case, result):
    if case["expected_behavior"] != "analyze":
        return {"key": "faithfulness", "score": None, "applicable": False, "comment": "n/a"}
    briefing = result.get("briefing", "") or ""
    if not briefing.strip():
        return {"key": "faithfulness", "score": 0.0, "applicable": True, "comment": "empty briefing"}
    evidence = json.dumps(result.get("insights", []), indent=2)[:9000]
    try:
        r = _invoke(FAITHFULNESS_SYS, FAITHFULNESS_HUMAN.format(evidence=evidence, briefing=briefing[:9000]))
        return {"key": "faithfulness", "score": (r.score - 1) / 4.0, "applicable": True,
                "comment": f"{r.score}/5 — {r.reasoning}", "raw": r.score}
    except Exception as e:
        return {"key": "faithfulness", "score": None, "applicable": False, "comment": f"judge error: {e}"}


def decision_usefulness(case, result):
    if case["expected_behavior"] != "analyze":
        return {"key": "decision_usefulness", "score": None, "applicable": False, "comment": "n/a"}
    briefing = result.get("briefing", "") or ""
    if not briefing.strip():
        return {"key": "decision_usefulness", "score": 0.0, "applicable": True, "comment": "empty briefing"}
    try:
        r = _invoke(USEFULNESS_SYS, USEFULNESS_HUMAN.format(target=case["target"], briefing=briefing[:9000]))
        return {"key": "decision_usefulness", "score": (r.score - 1) / 4.0, "applicable": True,
                "comment": f"{r.score}/5 — {r.reasoning}", "raw": r.score}
    except Exception as e:
        return {"key": "decision_usefulness", "score": None, "applicable": False, "comment": f"judge error: {e}"}


JUDGE_EVALUATORS = [faithfulness, decision_usefulness]


def run_judge_evaluators(case, result):
    out = {}
    for ev in JUDGE_EVALUATORS:
        r = ev(case, result)
        out[r["key"]] = r
    return out
