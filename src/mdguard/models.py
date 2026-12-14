"""Shared data models and statistical helpers for mdguard."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import math
from typing import Any


class Severity(str, Enum):
    """Severity levels for lint findings."""

    ERROR = "ERROR"
    WARN = "WARN"
    INFO = "INFO"


@dataclass(frozen=True)
class Finding:
    """A single lint diagnostic produced for an MD input file."""

    rule_id: str
    severity: Severity
    message: str
    line: int | None = None
    suggestion: str = ""
    file: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the finding to a JSON-compatible dictionary."""
        data = asdict(self)
        data["severity"] = self.severity.value
        return data


@dataclass
class ColumnStats:
    """Summary statistics for a numeric simulation series."""

    mean: float
    std: float
    min: float
    max: float
    sem: float | None = None
    drift_pct: float | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the statistics to a JSON-compatible dictionary."""
        return asdict(self)


@dataclass
class ThermoRun:
    """Parsed thermo block and diagnostics from a LAMMPS log file."""

    run_index: int
    columns: list[str]
    n_rows: int
    stats: dict[str, ColumnStats]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Serialize the thermo run to a JSON-compatible dictionary."""
        return {
            "run_index": self.run_index,
            "columns": self.columns,
            "n_rows": self.n_rows,
            "stats": {k: v.to_dict() for k, v in self.stats.items()},
            "warnings": self.warnings,
        }


@dataclass
class XvgSeries:
    """Parsed data series and statistics from a GROMACS XVG file."""

    title: str
    xlabel: str
    ylabel: str
    legends: list[str]
    n_points: int
    discarded_points: int
    stats: dict[str, ColumnStats]

    def to_dict(self) -> dict[str, Any]:
        """Serialize the XVG summary to a JSON-compatible dictionary."""
        return {
            "title": self.title,
            "xlabel": self.xlabel,
            "ylabel": self.ylabel,
            "legends": self.legends,
            "n_points": self.n_points,
            "discarded_points": self.discarded_points,
            "stats": {k: v.to_dict() for k, v in self.stats.items()},
        }


def compute_column_stats(
    values: list[float],
    include_drift: bool = False,
) -> ColumnStats:
    """Compute descriptive statistics, 5-block SEM, and optional half-split drift."""
    n = len(values)
    if n == 0:
        raise ValueError("Cannot compute statistics on an empty sequence.")

    mean = sum(values) / n
    if n > 1:
        var = sum((v - mean) ** 2 for v in values) / (n - 1)
        std = math.sqrt(var)
    else:
        std = 0.0

    sem: float | None = None
    if n >= 10:
        n_blocks = 5
        block_size = n // n_blocks
        block_means = [
            sum(values[i * block_size : (i + 1) * block_size]) / block_size
            for i in range(n_blocks)
        ]
        b_avg = sum(block_means) / n_blocks
        b_var = sum((m - b_avg) ** 2 for m in block_means) / (n_blocks - 1)
        sem = math.sqrt(b_var / n_blocks)

    drift_pct: float | None = None
    if include_drift and n >= 10:
        half = n // 2
        first_mean = sum(values[:half]) / half
        second_mean = sum(values[half:]) / (n - half)
        if abs(first_mean) > 1e-12:
            drift_pct = ((second_mean - first_mean) / abs(first_mean)) * 100.0

    return ColumnStats(
        mean=mean,
        std=std,
        min=min(values),
        max=max(values),
        sem=sem,
        drift_pct=drift_pct,
    )
