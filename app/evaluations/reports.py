"""Evaluation report generation (JSON + self-contained HTML)."""

from __future__ import annotations

import html
import json
from pathlib import Path

REPORT_DIR = Path(__file__).resolve().parents[2] / "evaluations" / "reports"


def render_html(report: dict) -> str:
    rows = []
    for suite, res in report["suites"].items():
        for metric, check in res["targets"].items():
            color = "#15803d" if check["passed"] else "#b91c1c"
            rows.append(
                f"<tr><td>{html.escape(suite)}</td><td>{html.escape(metric)}</td>"
                f"<td>{check['value']}</td><td>{check['target']}</td>"
                f"<td style='color:{color};font-weight:600'>{'PASS' if check['passed'] else 'FAIL'}</td></tr>"
            )
    failures = []
    for suite, res in report["suites"].items():
        for f in res["metrics"].get("failures", [])[:20]:
            failures.append(
                f"<li><b>{html.escape(suite)}</b>: <code>{html.escape(json.dumps(f, default=str))[:400]}</code></li>"
            )
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>AetherOS evaluation report</title>
<style>body{{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#111}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #e5e7eb;padding:.5rem;text-align:left}}
th{{background:#f9fafb}}code{{font-size:.8rem}}</style></head><body>
<h1>AetherOS evaluation report</h1>
<p>Generated {html.escape(report['generated_at'])} · engine <b>{report['engine']}</b> ·
overall <b style="color:{'#15803d' if report['passed'] else '#b91c1c'}">{'PASS' if report['passed'] else 'FAIL'}</b></p>
<table><thead><tr><th>Suite</th><th>Metric</th><th>Value</th><th>Target</th><th>Status</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>Failures (first 20 per suite)</h2><ul>{''.join(failures) or '<li>None</li>'}</ul></body></html>"""


def write_reports(report: dict) -> dict:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORT_DIR / "latest.json"
    html_path = REPORT_DIR / "latest.html"
    json_path.write_text(json.dumps(report, indent=2, default=str))
    html_path.write_text(render_html(report))
    return {"json": str(json_path), "html": str(html_path)}
