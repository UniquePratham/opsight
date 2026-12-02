"""HTML report generation.

The report is built from the run record and the dataset, never from hand-written numbers.
Every figure in the prose is read from the same JSON the tables are built from, so the
narrative cannot drift from the data.
"""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path

from ..evaluation.analysis import FailureCase, category_counts
from ..schemas import TaskPackage


def _esc(text: object) -> str:
    return html.escape(str(text))


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _ci(data: dict) -> str:
    if data.get("ci_low") is None or data.get("ci_high") is None:
        return ""
    return f"[{data['ci_low'] * 100:.0f}\u2013{data['ci_high'] * 100:.0f}%]"


def _image_data_uri(path: Path) -> str:
    if not path.exists():
        return ""
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _chart_block(path: Path | None, title: str) -> str:
    if path is None or not path.exists():
        return ""
    uri = _image_data_uri(path)
    return f'<figure class="chart"><img src="{uri}" alt="{_esc(title)}"/></figure>'


def _rate_table(groups: dict[str, dict], label: str) -> str:
    if not groups:
        return f'<p class="muted">No {label} data.</p>'
    rows = []
    for name, data in sorted(groups.items()):
        rows.append(
            f"<tr><td>{_esc(name)}</td><td class='num'>{_pct(data['value'])}</td>"
            f"<td class='num muted'>{_ci(data)}</td><td class='num'>{data['n']}</td></tr>"
        )
    return (
        f"<table class='data'><thead><tr><th>{_esc(label)}</th><th>Accuracy</th>"
        f"<th>95% CI</th><th>n</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )


def build_report(
    run: dict,
    packages: list[TaskPackage],
    failures: dict[str, list[FailureCase]],
    charts: dict[str, Path | None],
    output_dir: Path,
    *,
    generation_report: dict | None = None,
    validation_summary: dict | None = None,
    mutation_summary: dict | None = None,
    counterfactuals: list[dict] | None = None,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    by_task = {package.task.task_id: package for package in packages}

    models = run.get("models", [])
    evaluated = [m for m in models if not m.get("skipped")]
    skipped = [m for m in models if m.get("skipped")]

    sections: list[str] = []

    # -- executive overview -------------------------------------------------------
    total_tasks = run.get("task_count", 0)
    overview_rows = []
    for model in models:
        metrics = model["metrics"]
        if model.get("skipped"):
            overview_rows.append(
                f"<tr><td>{_esc(model['metadata']['name'])}</td><td colspan='4' class='muted'>"
                f"Skipped \u2014 {_esc(model.get('skip_reason') or 'unavailable')}</td></tr>"
            )
            continue
        overview_rows.append(
            f"<tr><td>{_esc(model['metadata']['name'])}</td>"
            f"<td class='num'>{_pct(metrics['accuracy']['value'])}</td>"
            f"<td class='num muted'>{_ci(metrics['accuracy'])}</td>"
            f"<td class='num'>{metrics['accuracy']['n']}</td>"
            f"<td class='num'>{metrics['total_tasks']}</td></tr>"
        )

    sections.append(
        f"""
<section>
  <h2>Executive overview</h2>
  <div class="stats">
    <div class="stat"><span class="stat-label">Tasks in dataset</span><span class="stat-value">{total_tasks}</span></div>
    <div class="stat"><span class="stat-label">Models evaluated</span><span class="stat-value">{len(evaluated)}</span></div>
    <div class="stat"><span class="stat-label">Models skipped</span><span class="stat-value">{len(skipped)}</span></div>
    <div class="stat"><span class="stat-label">Run ID</span><span class="stat-value small">{_esc(run.get('run_id', ''))}</span></div>
  </div>
  <table class="data">
    <thead><tr><th>Model</th><th>Accuracy</th><th>95% CI</th><th>Scorable n</th><th>Tasks</th></tr></thead>
    <tbody>{''.join(overview_rows)}</tbody>
  </table>
  {_chart_block(charts.get('comparison'), 'Overall accuracy by model')}
</section>"""
    )

    # -- per-model analysis -------------------------------------------------------
    for model in evaluated:
        name = model["metadata"]["name"]
        metrics = model["metrics"]
        model_failures = failures.get(name, [])
        failure_rows = []
        for case in model_failures[:12]:
            package = by_task.get(case.task_id)
            image_uri = _image_data_uri(Path(case.image_path)) if package else ""
            evidence = ", ".join(region["element_id"] for region in case.evidence[:4])
            failure_rows.append(
                f"""
<div class="failure">
  <div class="failure-image">{f'<img src="{image_uri}" alt="task image"/>' if image_uri else ''}</div>
  <div class="failure-body">
    <div class="failure-head"><span class="tag">{_esc(case.category)}</span>
      <span class="muted">{_esc(case.task_id)} \u00b7 {_esc(case.family)} \u00b7 {_esc(case.difficulty)}</span></div>
    <p class="question">{_esc(case.question)}</p>
    <p><span class="muted">Reference:</span> <strong>{_esc(case.correct_answer)}</strong>
       <span class="muted">Predicted:</span> <strong class="wrong">{_esc(case.predicted_answer or case.status)}</strong></p>
    <p class="muted small">Evidence: {_esc(evidence)}</p>
  </div>
</div>"""
            )

        sections.append(
            f"""
<section>
  <h2>{_esc(name)}</h2>
  <p class="muted">{_esc(model['metadata'].get('notes', ''))}</p>
  <div class="stats">
    <div class="stat"><span class="stat-label">Accuracy</span><span class="stat-value">{_pct(metrics['accuracy']['value'])}</span></div>
    <div class="stat"><span class="stat-label">Scorable</span><span class="stat-value">{metrics['accuracy']['n']}</span></div>
    <div class="stat"><span class="stat-label">Invalid output</span><span class="stat-value">{_pct(metrics['invalid_output_rate']['value'])}</span></div>
    <div class="stat"><span class="stat-label">Median latency</span><span class="stat-value">{metrics['latency']['median_ms'] and f"{metrics['latency']['median_ms']:.0f} ms" or 'n/a'}</span></div>
  </div>
  <h3>By capability</h3>
  {_rate_table(metrics['by_family'], 'Family')}
  <h3>By difficulty</h3>
  {_rate_table(metrics['by_difficulty'], 'Difficulty')}
  <h3>By layout</h3>
  {_rate_table(metrics['by_layout'], 'Layout')}
  <h3>By resolution</h3>
  {_rate_table(metrics['by_resolution'], 'Resolution')}
  <h3>Cross-panel vs single-panel</h3>
  {_rate_table(metrics['by_cross_panel'], 'Task type')}
  <h3>Failure analysis</h3>
  <p class="muted">{len(model_failures)} non-correct predictions. Categories:
     {_esc(', '.join(f'{k} ({v})' for k, v in category_counts(model_failures).items()) or 'none')}</p>
  {''.join(failure_rows) if failure_rows else '<p class="muted">No failures to show.</p>'}
</section>"""
        )

    # -- dataset and validation ---------------------------------------------------
    if generation_report:
        sections.append(
            f"""
<section>
  <h2>Dataset generation</h2>
  <table class="data">
    <tbody>
      <tr><td>Scenarios generated</td><td class="num">{generation_report.get('scenarios', 0)}</td></tr>
      <tr><td>Tasks generated</td><td class="num">{generation_report.get('tasks', 0)}</td></tr>
      <tr><td>Tasks passing validation</td><td class="num">{generation_report.get('valid_tasks', 0)}</td></tr>
      <tr><td>Tasks rejected by validation</td><td class="num">{generation_report.get('invalid_tasks', 0)}</td></tr>
      <tr><td>Render failures</td><td class="num">{generation_report.get('render_failures', 0)}</td></tr>
      <tr><td>Generation time</td><td class="num">{generation_report.get('duration_s', 0):.1f} s</td></tr>
    </tbody>
  </table>
  <h3>Task distribution</h3>
  {_rate_table({k: {'value': None, 'n': v, 'ci_low': None, 'ci_high': None} for k, v in generation_report.get('family_counts', {}).items()}, 'Family')}
</section>"""
        )

    if validation_summary:
        sections.append(
            f"""
<section>
  <h2>Validation evidence</h2>
  <div class="stats">
    <div class="stat"><span class="stat-label">Tasks validated</span><span class="stat-value">{validation_summary.get('tasks', 0)}</span></div>
    <div class="stat"><span class="stat-label">Valid</span><span class="stat-value">{validation_summary.get('valid', 0)}</span></div>
    <div class="stat"><span class="stat-label">Invalid</span><span class="stat-value">{validation_summary.get('invalid', 0)}</span></div>
  </div>
  <p class="muted">Each task is checked for option integrity, answer leakage, evidence visibility,
  image hash consistency, and independent re-derivation of the answer from the rendered DOM.</p>
</section>"""
        )

    if mutation_summary:
        sections.append(
            f"""
<section>
  <h2>Mutation testing</h2>
  <div class="stats">
    <div class="stat"><span class="stat-label">Mutations</span><span class="stat-value">{mutation_summary.get('total', 0)}</span></div>
    <div class="stat"><span class="stat-label">Detected</span><span class="stat-value">{mutation_summary.get('detected', 0)}</span></div>
    <div class="stat"><span class="stat-label">Survived</span><span class="stat-value">{mutation_summary.get('survived', 0)}</span></div>
    <div class="stat"><span class="stat-label">Coverage</span><span class="stat-value">{_pct(mutation_summary.get('coverage'))}</span></div>
  </div>
  <p class="muted">Survivors: {_esc(', '.join(mutation_summary.get('survivors', [])) or 'none')}</p>
</section>"""
        )

    if counterfactuals:
        rows = "".join(
            f"<tr><td>{_esc(c['task_id'])}</td><td>{_esc(c['template'])}</td>"
            f"<td>{_esc(c['original_answer'])}</td><td>{_esc(c['counterfactual_answer'])}</td>"
            f"<td class='{'ok' if c['changed'] else 'wrong'}'>{'changed' if c['changed'] else 'unchanged'}</td></tr>"
            for c in counterfactuals
        )
        changed = sum(1 for c in counterfactuals if c["changed"])
        sections.append(
            f"""
<section>
  <h2>Counterfactual sensitivity</h2>
  <p class="muted">{changed} of {len(counterfactuals)} pairs changed their reference answer when the
  visual evidence changed. An unchanged pair means the question was answerable without the image.</p>
  <table class="data"><thead><tr><th>Task</th><th>Template</th><th>Original</th>
  <th>Counterfactual</th><th>Result</th></tr></thead><tbody>{rows}</tbody></table>
</section>"""
        )

    # -- limitations --------------------------------------------------------------
    skipped_note = ""
    if skipped:
        skipped_note = (
            "<h3>Models not evaluated</h3><ul>"
            + "".join(
                f"<li><strong>{_esc(m['metadata']['name'])}</strong>: {_esc(m.get('skip_reason') or '')}</li>"
                for m in skipped
            )
            + "</ul>"
        )

    sections.append(
        f"""
<section>
  <h2>Limitations</h2>
  <ul>
    <li>Dashboards are synthetic. They are plausible operational interfaces, not real plant data.</li>
    <li>Accuracy intervals are Wilson score intervals; with small n they are wide by construction.</li>
    <li>Mirage's decision form scores options against the image and does not accept the question text,
        so its result measures option discrimination rather than question-conditioned reasoning.</li>
    <li>Rendering depends on host fonts. A host without Inter falls back to Segoe UI or Arial, which
        changes glyph metrics but not the scenario, question or reference answer.</li>
  </ul>
  {skipped_note}
</section>"""
    )

    document = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>OpsSight benchmark report \u2014 {_esc(run.get('run_id', ''))}</title>
<style>
:root {{
  --bg: #0d1117; --panel: #161b22; --border: #2b3441; --text: #e6edf3;
  --muted: #9aa7b4; --accent: #4c9aff; --ok: #3fb950; --bad: #f85149;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 32px 40px 80px; background: var(--bg); color: var(--text);
  font-family: Inter, "Segoe UI", Roboto, Arial, sans-serif; font-size: 14px; line-height: 1.55;
  max-width: 1180px; margin-inline: auto;
}}
h1 {{ font-size: 26px; margin: 0 0 4px; letter-spacing: -0.4px; }}
h2 {{ font-size: 17px; margin: 34px 0 12px; padding-bottom: 7px; border-bottom: 1px solid var(--border); }}
h3 {{ font-size: 13px; margin: 20px 0 8px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.7px; }}
.subtitle {{ color: var(--muted); margin: 0 0 8px; }}
section {{ margin-bottom: 8px; }}
.stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 12px 0 16px; }}
.stat {{ background: var(--panel); border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px; }}
.stat-label {{ display: block; font-size: 10px; text-transform: uppercase; letter-spacing: 0.7px; color: var(--muted); }}
.stat-value {{ display: block; font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; }}
.stat-value.small {{ font-size: 12px; font-weight: 500; }}
table.data {{ width: 100%; border-collapse: collapse; margin: 8px 0 16px; font-size: 12px; }}
table.data th {{
  text-align: left; font-size: 10px; text-transform: uppercase; letter-spacing: 0.6px;
  color: var(--muted); padding: 6px 8px; border-bottom: 1px solid var(--border);
}}
table.data td {{ padding: 6px 8px; border-bottom: 1px solid rgba(43,52,65,0.6); }}
table.data td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.muted {{ color: var(--muted); }}
.small {{ font-size: 11px; }}
.ok {{ color: var(--ok); }}
.wrong {{ color: var(--bad); }}
.chart {{ margin: 12px 0 20px; }}
.chart img {{ max-width: 100%; border: 1px solid var(--border); border-radius: 6px; }}
.failure {{
  display: grid; grid-template-columns: 260px 1fr; gap: 14px; align-items: start;
  background: var(--panel); border: 1px solid var(--border); border-radius: 6px;
  padding: 12px; margin-bottom: 10px;
}}
.failure-image img {{ width: 100%; border-radius: 4px; border: 1px solid var(--border); }}
.failure-head {{ display: flex; gap: 10px; align-items: center; margin-bottom: 6px; }}
.tag {{
  background: rgba(248,81,73,0.14); color: var(--bad); border: 1px solid currentColor;
  border-radius: 3px; padding: 1px 6px; font-size: 10px; font-weight: 700;
}}
.question {{ margin: 0 0 6px; font-weight: 600; }}
ul {{ margin: 8px 0; padding-left: 20px; }}
li {{ margin-bottom: 5px; }}
</style>
</head>
<body>
<h1>OpsSight benchmark report</h1>
<p class="subtitle">Run {_esc(run.get('run_id', ''))} \u00b7 dataset {_esc(run.get('dataset', ''))} \u00b7
{_esc(run.get('started_at', ''))} to {_esc(run.get('finished_at', ''))}</p>
{''.join(sections)}
</body>
</html>
"""
    path = output_dir / "report.html"
    path.write_text(document, encoding="utf-8")
    return path


def write_json_report(run: dict, output_dir: Path, extra: dict | None = None) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = dict(run)
    if extra:
        payload["validation"] = extra
    path = output_dir / "report.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path
