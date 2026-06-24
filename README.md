# Week 4 — Evaluating the Competitor-Analysis Agent

Evaluation suite for the Week 3 **Market Research / Competitor-Analysis Agent**
(LangGraph: plan competitors → parallel web + local-doc research → executive briefing).

## What's here

```
AgentEval/
├─ eval.config.env                 ← PUT YOUR KEYS HERE, then run
├─ requirements-eval.txt
├─ golden_dataset/
│   ├─ dataset.py                   single source of truth (40 labeled cases)
│   ├─ build_dataset_files.py       renders the two artifacts below
│   ├─ competitor_golden_dataset.xlsx   reviewable spreadsheet (submitted artifact)
│   └─ golden_dataset.jsonl         LangSmith-ready examples
├─ evals/
│   ├─ config.py                    loads eval.config.env, finds the Week 3 agent
│   ├─ metrics.py                   code-based evaluators (precision, structure, completion…)
│   ├─ judges.py                    LLM-as-judge (faithfulness, decision-usefulness)
│   ├─ improvements.py              the 4 improvement levers
│   ├─ run_agent.py                 runs the agent + captures latency/cost/tokens/tools
│   ├─ run_eval.py                  MAIN local runner (works without LangSmith)
│   ├─ upload_dataset.py            push golden dataset to LangSmith
│   ├─ langsmith_eval.py            hosted client.evaluate + comparison view
│   └─ analyze_results.py           failure clusters + baseline→improved deltas
├─ results/                         run outputs land here
└─ reports/
    ├─ Week4_Evaluation_Report.docx solution doc (framework + results)
    └─ LangSmith_Playbook.md        tracing / monitoring setup
```

## Run it (4 steps)

```bash
# 1. install deps (agent + harness)
pip install -r ../week3proj/competitor-analysis-agent/requirements.txt
pip install -r requirements-eval.txt

# 2. edit eval.config.env — add NEBIUS_API_KEY + TAVILY_API_KEY (LangSmith key optional)
python evals/config.py            # preflight check: should print "Preflight: OK"

# 3. baseline run, then the improved run
python evals/run_eval.py --variant baseline
python evals/run_eval.py --variant improved

# 4. failure clusters + deltas (fills the report tables)
python evals/analyze_results.py
```

Smoke test first with `EVAL_SAMPLE=3` in `eval.config.env` to confirm everything wires up.

### With LangSmith (optional, gives traces + hosted comparison)
```bash
# after setting LANGSMITH_API_KEY in eval.config.env
python evals/upload_dataset.py
python evals/langsmith_eval.py --variant baseline
python evals/langsmith_eval.py --variant improved
# then diff the two experiments in the LangSmith Comparison view
```

## The evaluation in one line
> I measure competitor-selection precision, briefing faithfulness, structural
> compliance, end-to-end task completion, adversarial/guardrail handling, and
> p95 latency + cost-per-run on the Week 3 competitor-analysis agent, using a
> 40-case golden dataset (20 happy / 12 edge / 6 known-failure / 2 adversarial),
> with code-based checks + LLM-as-judge faithfulness. Pass bar: precision ≥0.80,
> faithfulness ≥0.85, structure ≥0.95, completion 100%, adversarial 100%,
> p95 <90s, <$0.05/run — reported as the delta from baseline to improved.

See `reports/Week4_Evaluation_Report.docx` for the full framework and results.
