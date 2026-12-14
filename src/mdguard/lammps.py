"""Static linter for LAMMPS input scripts and analyzer for log.lammps."""

from __future__ import annotations

import math

from mdguard.models import ColumnStats, Finding, Severity, ThermoRun, compute_column_stats

_INTEGRATOR_STYLES = {"nve", "nvt", "npt", "nph", "nve/limit"}
_TIMESTEP_LIMITS = {
    "real": (2.0, "fs"),
    "metal": (0.002, "ps"),
    "si": (2e-15, "s"),
}


def _strip_comment(line: str) -> str:
    return line.split("#", 1)[0]


def _iter_logical_lines(text: str) -> list[tuple[int, str]]:
    """Join LAMMPS '&' continuation lines while tracking the starting line number."""
    commands: list[tuple[int, str]] = []
    buffer: list[str] = []
    start_line: int | None = None

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        cleaned = _strip_comment(raw_line).strip()
        if not buffer and not cleaned:
            continue
        if start_line is None:
            start_line = line_no
        if cleaned.endswith("&"):
            buffer.append(cleaned[:-1].rstrip())
            continue
        if cleaned:
            buffer.append(cleaned)
        joined = " ".join(part for part in buffer if part).strip()
        if joined and start_line is not None:
            commands.append((start_line, joined))
        buffer.clear()
        start_line = None

    if buffer and start_line is not None:
        joined = " ".join(part for part in buffer if part).strip()
        if joined:
            commands.append((start_line, joined))

    return commands


def _try_float(token: str) -> float | None:
    try:
        val = float(token)
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def _try_int(token: str) -> int | None:
    try:
        return int(token)
    except ValueError:
        return None


def _extract_tdamp(tokens: list[str]) -> str | None:
    """Extract Tdamp token after `temp Tstart Tstop Tdamp` in fix nvt/npt."""
    for idx in range(4, len(tokens) - 3):
        if tokens[idx].lower() == "temp":
            return tokens[idx + 3]
    return None


def lint_lammps(text: str, path: str | None = None) -> list[Finding]:
    """Run static validation rules LMP001-LMP006 on a LAMMPS input script."""
    findings: list[Finding] = []
    units: str | None = None
    dt: float | None = None
    seen_thermo = False
    warned_units = False
    active_integrators: dict[str, tuple[str, int]] = {}
    boundary_axes: list[str] = ["p", "p", "p"]
    kspace_info: tuple[str, int] | None = None
    has_kspace_slab = False

    for line_no, command in _iter_logical_lines(text):
        tokens = command.split()
        if not tokens:
            continue
        cmd = tokens[0].lower()

        if cmd == "units" and len(tokens) >= 2:
            units = tokens[1].lower()
            continue

        if cmd in {"timestep", "pair_style"} and units is None and not warned_units:
            warned_units = True
            findings.append(
                Finding(
                    rule_id="LMP005",
                    severity=Severity.WARN,
                    line=line_no,
                    file=path,
                    message=f"'{cmd}' appears before any 'units' command; LAMMPS defaults to 'lj'.",
                    suggestion="Declare 'units real' (or metal/lj/si) near the top of the script.",
                )
            )

        if cmd == "timestep" and len(tokens) >= 2:
            parsed_dt = _try_float(tokens[1])
            if parsed_dt is not None:
                dt = parsed_dt
                if units in _TIMESTEP_LIMITS:
                    limit, unit_label = _TIMESTEP_LIMITS[units]
                    if dt > limit:
                        findings.append(
                            Finding(
                                rule_id="LMP002",
                                severity=Severity.WARN,
                                line=line_no,
                                file=path,
                                message=(
                                    f"Timestep {dt} {unit_label} is large for 'units {units}' "
                                    f"(typical <= {limit} {unit_label})."
                                ),
                                suggestion=f"Verify integrator stability or reduce timestep <= {limit} {unit_label}.",
                            )
                        )
            continue

        if cmd == "boundary" and len(tokens) >= 4:
            boundary_axes = [tok.lower() for tok in tokens[1:4]]
            continue

        if cmd == "thermo":
            seen_thermo = True
            continue

        if cmd == "kspace_style" and len(tokens) >= 2:
            style = tokens[1].lower()
            if style.startswith("pppm") or style.startswith("ewald"):
                kspace_info = (style, line_no)
            elif style == "none":
                kspace_info = None
            continue

        if cmd == "kspace_modify" and "slab" in [t.lower() for t in tokens[1:]]:
            has_kspace_slab = True
            continue

        if cmd == "unfix" and len(tokens) >= 2:
            active_integrators.pop(tokens[1], None)
            continue

        if cmd == "fix" and len(tokens) >= 4:
            fix_id, group, style = tokens[1], tokens[2], tokens[3].lower()
            if style in _INTEGRATOR_STYLES:
                for other_id, (other_group, _) in active_integrators.items():
                    if other_id != fix_id and (
                        other_group == group or other_group == "all" or group == "all"
                    ):
                        findings.append(
                            Finding(
                                rule_id="LMP001",
                                severity=Severity.ERROR,
                                line=line_no,
                                file=path,
                                message=(
                                    f"Fix '{fix_id}' ({style} on '{group}') overlaps with active "
                                    f"time-integration fix '{other_id}' on '{other_group}'."
                                ),
                                suggestion="Remove duplicate time integration or call 'unfix' before starting a new ensemble.",
                            )
                        )
                        break
                active_integrators[fix_id] = (group, line_no)

            if style in {"nvt", "npt"} and dt is not None and dt > 0.0:
                tdamp_tok = _extract_tdamp(tokens)
                if tdamp_tok is not None:
                    tdamp = _try_float(tdamp_tok)
                    if tdamp is not None and (tdamp < 10.0 * dt or tdamp > 1000.0 * dt):
                        findings.append(
                            Finding(
                                rule_id="LMP003",
                                severity=Severity.WARN,
                                line=line_no,
                                file=path,
                                message=(
                                    f"Thermostat damping Tdamp={tdamp} is outside the typical "
                                    f"[10*dt, 1000*dt] range for dt={dt}."
                                ),
                                suggestion=f"Recommended Tdamp is around {100.0 * dt:g} (100 * dt).",
                            )
                        )
            continue

        if cmd == "run" and len(tokens) >= 2:
            steps = _try_int(tokens[1])
            if steps is not None and steps > 0 and not seen_thermo:
                findings.append(
                    Finding(
                        rule_id="LMP004",
                        severity=Severity.WARN,
                        line=line_no,
                        file=path,
                        message=f"'run {steps}' has no preceding 'thermo' output interval.",
                        suggestion="Add e.g. 'thermo 500' before 'run' to monitor energy and temperature.",
                    )
                )

    if kspace_info is not None and not has_kspace_slab:
        if any(ax in {"f", "s", "m"} for ax in boundary_axes):
            style, k_line = kspace_info
            findings.append(
                Finding(
                    rule_id="LMP006",
                    severity=Severity.INFO,
                    line=k_line,
                    file=path,
                    message=(
                        f"'{style}' used with non-periodic boundary '{' '.join(boundary_axes)}' "
                        "without 'kspace_modify slab'."
                    ),
                    suggestion="For 2D slab geometry, use 'boundary p p f' with 'kspace_modify slab 3.0'.",
                )
            )

    return findings


def _build_thermo_run(
    run_index: int,
    columns: list[str],
    rows: list[list[float]],
) -> ThermoRun:
    warnings: list[str] = []
    stats: dict[str, ColumnStats] = {}

    for col_idx, col_name in enumerate(columns):
        raw_vals = [row[col_idx] for row in rows]
        bad_count = sum(1 for v in raw_vals if not math.isfinite(v))
        if bad_count > 0:
            warnings.append(f"Column '{col_name}' contains {bad_count} NaN/Inf value(s).")
        finite_vals = [v for v in raw_vals if math.isfinite(v)]
        if finite_vals:
            stats[col_name] = compute_column_stats(finite_vals, include_drift=True)

    if len(rows) >= 10:
        for key in ("Temp", "TotEng"):
            col_stat = stats.get(key)
            if col_stat is not None and col_stat.drift_pct is not None:
                if abs(col_stat.drift_pct) > 5.0:
                    warnings.append(
                        f"'{key}' drifted by {col_stat.drift_pct:+.2f}% between first and second halves."
                    )

    return ThermoRun(
        run_index=run_index,
        columns=columns,
        n_rows=len(rows),
        stats=stats,
        warnings=warnings,
    )


def analyze_lammps_log(text: str) -> list[ThermoRun]:
    """Parse thermo blocks from a LAMMPS log file and compute per-run statistics."""
    runs: list[ThermoRun] = []
    current_cols: list[str] | None = None
    current_rows: list[list[float]] = []

    def flush() -> None:
        nonlocal current_cols, current_rows
        if current_cols is not None and current_rows:
            runs.append(_build_thermo_run(len(runs) + 1, current_cols, current_rows))
        current_cols = None
        current_rows = []

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            flush()
            continue

        tokens = stripped.split()
        if current_cols is None:
            if tokens[0] == "Step" and len(tokens) >= 2:
                current_cols = tokens
                current_rows = []
            continue

        if stripped.startswith("Loop time") or len(tokens) != len(current_cols):
            flush()
            if tokens[0] == "Step" and len(tokens) >= 2:
                current_cols = tokens
                current_rows = []
            continue

        try:
            parsed = [float(tok) for tok in tokens]
        except ValueError:
            flush()
            if tokens[0] == "Step" and len(tokens) >= 2:
                current_cols = tokens
                current_rows = []
            continue

        current_rows.append(parsed)

    flush()
    return runs
