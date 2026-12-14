"""Parser and statistical analyzer for GROMACS .xvg output files."""

from __future__ import annotations

import math
import re

from mdguard.models import ColumnStats, XvgSeries, compute_column_stats

_TITLE_RE = re.compile(r'^@\s+title\s+"(.*)"\s*$')
_XLABEL_RE = re.compile(r'^@\s+xaxis\s+label\s+"(.*)"\s*$')
_YLABEL_RE = re.compile(r'^@\s+yaxis\s+label\s+"(.*)"\s*$')
_LEGEND_RE = re.compile(r'^@\s+s(\d+)\s+legend\s+"(.*)"\s*$')


def analyze_xvg(text: str, skip_fraction: float = 0.0) -> XvgSeries:
    """Parse GROMACS .xvg metadata/series and compute statistics after skipping equilibration."""
    if not (0.0 <= skip_fraction < 1.0):
        raise ValueError("skip_fraction must satisfy 0.0 <= skip_fraction < 1.0.")

    title = ""
    xlabel = ""
    ylabel = ""
    legend_map: dict[int, str] = {}
    rows: list[list[float]] = []

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or stripped == "&":
            continue
        if stripped.startswith("@"):
            if m := _TITLE_RE.match(stripped):
                title = m.group(1)
            elif m := _XLABEL_RE.match(stripped):
                xlabel = m.group(1)
            elif m := _YLABEL_RE.match(stripped):
                ylabel = m.group(1)
            elif m := _LEGEND_RE.match(stripped):
                legend_map[int(m.group(1))] = m.group(2)
            continue

        tokens = stripped.split()
        try:
            parsed = [float(tok) for tok in tokens]
        except ValueError:
            continue
        if all(math.isfinite(v) for v in parsed):
            rows.append(parsed)

    if not rows:
        return XvgSeries(
            title=title,
            xlabel=xlabel,
            ylabel=ylabel,
            legends=[],
            n_points=0,
            discarded_points=0,
            stats={},
        )

    discarded = int(len(rows) * skip_fraction)
    kept = rows[discarded:]
    n_cols = min(len(r) for r in kept)
    y_indices = list(range(1, n_cols)) if n_cols > 1 else [0]

    legends: list[str] = []
    stats: dict[str, ColumnStats] = {}
    for series_idx, col_idx in enumerate(y_indices):
        label = legend_map.get(series_idx, f"col_{series_idx + 1}")
        if label in stats:
            label = f"{label}_{series_idx + 1}"
        legends.append(label)
        col_values = [row[col_idx] for row in kept]
        stats[label] = compute_column_stats(col_values, include_drift=False)

    return XvgSeries(
        title=title,
        xlabel=xlabel,
        ylabel=ylabel,
        legends=legends,
        n_points=len(kept),
        discarded_points=discarded,
        stats=stats,
    )
