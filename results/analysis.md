# Evaluation analysis

## Metric results (baseline -> improved)

| Metric | Baseline | Improved | Delta |
|---|---|---|---|
| competitor_precision | 0.5877 | 0.7193 | 0.1316 |
| competitor_coverage | 0.5812 | 0.7094 | 0.1282 |
| structural_compliance | 0.7632 | 0.9474 | 0.1842 |
| task_completion | 0.7632 | 0.9474 | 0.1842 |
| no_hallucinated_metrics | 1.0 | 1.0 | 0.0 |
| adversarial_handling | 0.5 | 1.0 | 0.5 |
| faithfulness | 0.3289 | 0.8553 | 0.5264 |
| decision_usefulness | 0.4803 | 0.1776 | -0.3027 |
| p50_latency_s | 69.33 | 68.96 | -0.37 |
| p95_latency_s | 146.14 | 108.06 | -38.08 |
| mean_latency_s | 74.85 | 70.73 | -4.12 |
| cost_per_run_usd | 0.0011 | 0.001 | -0.0001 |
| mean_total_tokens | 6232.2 | 6329.775 | 97.575 |
| mean_tool_calls | 11.25 | 13.875 | 2.625 |

## Top failure clusters (baseline)

| Failure mode | Count | Example cases |
|---|---|---|
| off-target competitors (planner picked non-direct rivals) | 22 | ec01(Apple), ec02(Amazon), ec03(ChatGPT) |
| low faithfulness (unsupported numbers/claims) | 18 | ec01(Apple), ec02(Amazon), ec03(ChatGPT) |
| slow run (>90s) | 9 | ec01(Apple), hp01(Notion), hp02(Slack) |