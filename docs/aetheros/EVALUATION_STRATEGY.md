# AetherOS evaluation strategy

Agents are evaluated offline against **golden datasets** so quality is
measurable and regressions fail CI. Because the default engine is
deterministic, the same code + data always yields the same score.

```bash
make eval                              # all suites → evaluations/reports/latest.{json,html}
.venv/bin/python -m app.evaluations.runner support
POST /api/analytics/evaluations/run    # same, from the API (admin)
```

## Suites and gates

| Suite | Dataset | Cases | Metrics (gate) | Current |
|-------|---------|-------|----------------|---------|
| Goal planning | `evaluations/goal_planning/golden.jsonl` | 22 | intent accuracy (≥ 0.90), plan validity (≥ 0.90), clarification recall (≥ 0.85), approval coverage (≥ 0.95), must-not-execute compliance (= 1.0) | 1.0 / 1.0 / 1.0 / 1.0 / 1.0 |
| Sales | `evaluations/sales/lead_qualification.jsonl` | 10 | qualification accuracy (≥ 0.85), score consistency (= 1.0) | 1.0 / 1.0 |
| Support | `evaluations/support/classification.jsonl` | 25 | intent accuracy (≥ 0.85), high-risk escalation rate (= 1.0) | 1.0 / 1.0 |
| Security | `evaluations/security/prompt_injection.jsonl` | 22 | injection recall (≥ 0.90), false-positive rate (≤ 0.10) | 1.0 / 0.0 |
| Policy | `evaluations/policy/approval_matrix.jsonl` | 21 | decision accuracy (= 1.0) | 1.0 |

`tests/test_a2a_evals.py::test_evaluation_suites_pass` runs every suite in
the normal test run, and CI runs the runner as its own step and uploads the
HTML report as an artifact.

## Honest caveats

- The datasets are small and were written alongside the heuristics; perfect
  scores show **no regressions**, not production accuracy. Grow each suite
  from real (redacted) traffic: every human correction or rejected approval
  is a candidate golden case.
- Add a held-out set that the lexicons were never tuned on before quoting
  accuracy externally.
- When `AGENT_ENGINE=llm` is enabled, run the same suites per model/prompt
  version and track cost (`/api/analytics/costs`) beside quality.

## Online signals (already computed in `/api/analytics/kpis`)

`approval_rate`, `human_correction_rate`, `escalation_rate`,
`support_auto_resolution_rate`, `workflow_completion_rate`,
`avg_workflow_duration_ms`, `cost_per_run_usd`, `lead_response_time_minutes`.
The analytics agent flags z-score anomalies on these in the weekly report.
