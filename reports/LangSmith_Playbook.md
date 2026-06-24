# LangSmith Playbook — Competitor-Analysis Agent

The minimum-viable LangSmith setup for this agent, plus what to trace and what to
alert on in production. Same project across all four phases.

## 1. Create the project
In LangSmith, create a project named **`competitor-analysis-eval`**. All traces,
datasets and runs live under it.

## 2. Enable tracing
This is a LangGraph app, so env vars are all that's needed. They're already wired
through `eval.config.env`:

```
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=ls__...
LANGSMITH_PROJECT=competitor-analysis-eval
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
```

`evals/config.py` loads these into the environment, so any agent run — whether through
`run_eval.py` or `langsmith_eval.py` — is traced automatically. No code changes to the
Week 3 agent are required.

## 3. Run once and confirm the trace
```bash
python evals/run_agent.py "Notion" baseline
```
Open the run in LangSmith and confirm you can see, end to end:

- the top-level graph run (`plan_competitors → research_competitor ×N → synthesize_briefing`);
- the **fan-out**: one `research_competitor` branch per competitor, running in parallel;
- every **LLM call** (planner structured output, per-competitor extraction, final synthesis) with token counts;
- every **tool call** — `web_search` (≈4 per competitor) and `search_local_docs`;
- **latency** per node and **token cost** per call.

If any of these is missing, fix tracing before building evals. (Common cause: env vars
not loaded into the process — run `python evals/config.py` to verify.)

## 4. Upload the golden dataset
```bash
python evals/upload_dataset.py        # creates dataset 'competitor-eval-v1'
```
Each example carries `inputs.target`, `outputs.expected_competitors`,
`outputs.expected_behavior`, and metadata (`scenario`, `difficulty`). **Version/tag the
dataset in the UI before the baseline run** so baseline and post-improvement evals score
against identical data — otherwise the delta is meaningless.

## 5. Evaluators
- **Code-based** (`evals/metrics.py`): `competitor_precision`, `competitor_coverage`,
  `structural_compliance`, `task_completion`, `no_hallucinated_metrics`,
  `adversarial_handling`. Plain functions returning a 0–1 score.
- **LLM-as-judge** (`evals/judges.py`): `faithfulness`, `decision_usefulness` — rubric +
  judge model, scored 1–5 and normalized. Calibrate against ~5 hand reads before trusting.

`evals/langsmith_eval.py` adapts all of these to the LangSmith evaluator signature.

## 6. Run the eval
```bash
python evals/langsmith_eval.py --variant baseline
python evals/langsmith_eval.py --variant improved
```
Each call records an experiment under the project with per-metric scores and full traces,
so you can drill into any individual failure.

## 7. Compare runs
Open the two experiments and use the **Comparison view** to see per-metric delta,
per-case improvement/regression, and trace-level diffs between baseline and improved.

---

## What to monitor in production

If this agent were live (e.g. a weekly briefing job or an internal endpoint), alert on:

| Signal | Trigger | Why it matters |
|---|---|---|
| Quality drift | Faithfulness or task-completion drops > 5% over a 7-day rolling window | Model/route/tool change silently degrading output |
| Cost spike | p95 cost-per-run exceeds budget by > 25% over 24h | Usually a retrieval/tool loop or a model-pricing change |
| Latency regression | p95 latency exceeds SLA (e.g. 90s) on > 5% of runs | Slow web search or model congestion; weekly job overruns |
| Guardrail trips | Refusal / injection-neutralization rate changes > 2× baseline | Either an attack wave or an over-eager guard blocking real targets |
| Tool failure rate | `web_search` (Tavily) exceeds 5% failures over 1h | External dependency outage; briefings silently lose grounding |
| Empty-evidence runs | > 10% of runs produce a competitor profile with no sources | Search returning nothing → fabrication risk |

The agent already appends a Sources section and lists local documents used, so a cheap
production check is: **flag any briefing whose competitors have zero attached sources** —
that's the strongest leading indicator of a fabricated profile.
