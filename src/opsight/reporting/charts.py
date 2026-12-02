"""Matplotlib charts for the evaluation report.

Charts are only produced for metrics that have a non-zero sample size.  A chart of a metric
with no data is omitted rather than drawn empty, so the report cannot imply a result that
was never measured.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PALETTE = ["#4c9aff", "#3fb950", "#d29922", "#f85149", "#a371f7", "#39c5cf"]
BACKGROUND = "#0d1117"
PANEL = "#161b22"
TEXT = "#e6edf3"
MUTED = "#9aa7b4"
GRID = "#2b3441"


def _style(ax) -> None:
    ax.set_facecolor(PANEL)
    ax.tick_params(colors=MUTED, labelsize=8)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    ax.grid(True, color=GRID, linewidth=0.6, alpha=0.7)
    ax.set_axisbelow(True)


def _figure(width: float = 7.0, height: float = 3.2):
    fig, ax = plt.subplots(figsize=(width, height), dpi=140)
    fig.patch.set_facecolor(BACKGROUND)
    _style(ax)
    return fig, ax


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, facecolor=BACKGROUND, bbox_inches="tight")
    plt.close(fig)
    return path


def accuracy_by_group(
    groups: dict[str, dict],
    title: str,
    path: Path,
    *,
    ylabel: str = "Accuracy",
) -> Path | None:
    """Horizontal bars with Wilson interval whiskers, one bar per group."""
    entries = [(name, data) for name, data in groups.items() if data.get("n")]
    if not entries:
        return None
    entries.sort(key=lambda kv: kv[1]["value"] or 0)
    labels = [name for name, _ in entries]
    values = [(data["value"] or 0) * 100 for _, data in entries]
    errors = [
        (
            ((data["value"] or 0) - (data["ci_low"] or 0)) * 100,
            ((data["ci_high"] or 0) - (data["value"] or 0)) * 100,
        )
        for _, data in entries
    ]

    fig, ax = _figure(7.0, max(2.2, 0.42 * len(entries) + 1.2))
    positions = range(len(entries))
    colours = [PALETTE[i % len(PALETTE)] for i in positions]
    ax.barh(list(positions), values, color=colours, height=0.62)
    ax.errorbar(
        values,
        list(positions),
        xerr=[[e[0] for e in errors], [e[1] for e in errors]],
        fmt="none",
        ecolor=MUTED,
        elinewidth=1,
        capsize=3,
    )
    ax.set_yticks(list(positions))
    ax.set_yticklabels([f"{label} (n={groups[label]['n']})" for label in labels], color=TEXT, fontsize=8)
    ax.set_xlim(0, 100)
    ax.set_xlabel(ylabel + " (%)", color=MUTED, fontsize=8)
    ax.set_title(title, color=TEXT, fontsize=10, loc="left")
    return _save(fig, path)


def model_comparison(models: list[dict], path: Path) -> Path | None:
    """Overall accuracy per model with confidence intervals."""
    entries = [m for m in models if not m.get("skipped") and m["metrics"]["accuracy"]["n"]]
    if not entries:
        return None
    labels = [m["metadata"]["name"] for m in entries]
    values = [(m["metrics"]["accuracy"]["value"] or 0) * 100 for m in entries]
    errors = [
        (
            ((m["metrics"]["accuracy"]["value"] or 0) - (m["metrics"]["accuracy"]["ci_low"] or 0)) * 100,
            ((m["metrics"]["accuracy"]["ci_high"] or 0) - (m["metrics"]["accuracy"]["value"] or 0)) * 100,
        )
        for m in entries
    ]

    fig, ax = _figure(6.0, 2.8)
    positions = list(range(len(entries)))
    ax.bar(positions, values, color=[PALETTE[i % len(PALETTE)] for i in positions], width=0.55)
    ax.errorbar(
        positions,
        values,
        yerr=[[e[0] for e in errors], [e[1] for e in errors]],
        fmt="none",
        ecolor=MUTED,
        elinewidth=1,
        capsize=4,
    )
    ax.set_xticks(positions)
    ax.set_xticklabels(
        [f"{label}\n(n={m['metrics']['accuracy']['n']})" for label, m in zip(labels, entries)],
        color=TEXT,
        fontsize=8,
    )
    ax.set_ylim(0, 100)
    ax.set_ylabel("Accuracy (%)", color=MUTED, fontsize=8)
    ax.set_title("Overall accuracy by model", color=TEXT, fontsize=10, loc="left")
    return _save(fig, path)


def status_breakdown(models: list[dict], path: Path) -> Path | None:
    """Stacked bar of prediction statuses per model."""
    entries = [m for m in models if not m.get("skipped") and m["metrics"]["total_tasks"]]
    if not entries:
        return None
    statuses = ["correct", "incorrect", "unparseable", "timeout", "provider_error", "unsupported"]
    colours = {
        "correct": "#3fb950",
        "incorrect": "#f85149",
        "unparseable": "#d29922",
        "timeout": "#a371f7",
        "provider_error": "#39c5cf",
        "unsupported": "#6e7b8a",
    }

    fig, ax = _figure(6.5, 2.8)
    labels = [m["metadata"]["name"] for m in entries]
    bottoms = [0.0] * len(entries)
    for status in statuses:
        values = [m["metrics"]["status_counts"].get(status, 0) for m in entries]
        if not any(values):
            continue
        ax.bar(labels, values, bottom=bottoms, color=colours[status], label=status, width=0.55)
        bottoms = [b + v for b, v in zip(bottoms, values)]
    ax.set_ylabel("Tasks", color=MUTED, fontsize=8)
    ax.set_title("Prediction status breakdown", color=TEXT, fontsize=10, loc="left")
    legend = ax.legend(fontsize=7, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT, loc="upper right")
    legend.get_frame().set_alpha(0.9)
    return _save(fig, path)


def latency_chart(models: list[dict], path: Path) -> Path | None:
    entries = [m for m in models if not m.get("skipped") and m["metrics"]["latency"]["n"]]
    if not entries:
        return None
    labels = [m["metadata"]["name"] for m in entries]
    medians = [m["metrics"]["latency"]["median_ms"] for m in entries]
    p95 = [m["metrics"]["latency"]["p95_ms"] for m in entries]

    fig, ax = _figure(6.0, 2.6)
    positions = list(range(len(entries)))
    ax.bar([p - 0.18 for p in positions], medians, width=0.34, color=PALETTE[0], label="median")
    ax.bar([p + 0.18 for p in positions], p95, width=0.34, color=PALETTE[2], label="p95")
    ax.set_xticks(positions)
    ax.set_xticklabels(labels, color=TEXT, fontsize=8)
    ax.set_ylabel("Latency (ms)", color=MUTED, fontsize=8)
    ax.set_title("Inference latency", color=TEXT, fontsize=10, loc="left")
    legend = ax.legend(fontsize=7, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)
    legend.get_frame().set_alpha(0.9)
    return _save(fig, path)


def failure_categories(counts: dict[str, int], path: Path) -> Path | None:
    entries = [(name, count) for name, count in counts.items() if count]
    if not entries:
        return None
    entries.sort(key=lambda kv: kv[1])
    fig, ax = _figure(6.5, max(2.0, 0.4 * len(entries) + 1.0))
    positions = list(range(len(entries)))
    ax.barh(positions, [count for _, count in entries], color=PALETTE[3], height=0.6)
    ax.set_yticks(positions)
    ax.set_yticklabels([name for name, _ in entries], color=TEXT, fontsize=8)
    ax.set_xlabel("Failures", color=MUTED, fontsize=8)
    ax.set_title("Failure categories", color=TEXT, fontsize=10, loc="left")
    return _save(fig, path)
