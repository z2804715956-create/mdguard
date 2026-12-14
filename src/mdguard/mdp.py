"""Parser and static linter for GROMACS .mdp parameter files."""

from __future__ import annotations

import math

from mdguard.models import Finding, Severity

_MD_INTEGRATORS = {"md", "md-vv", "md-vv-avek", "sd", "bd"}


def _normalize_key(raw: str) -> str:
    return raw.strip().lower().replace("_", "-")


def _normalize_val(raw: str) -> str:
    return " ".join(raw.strip().lower().replace("_", "-").split())


def parse_mdp(text: str) -> dict[str, tuple[str, int]]:
    """Parse GROMACS .mdp text into normalized key -> (raw_value, 1-based line)."""
    params: dict[str, tuple[str, int]] = {}
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        cleaned = raw_line.split(";", 1)[0].strip()
        if not cleaned or "=" not in cleaned:
            continue
        key_part, val_part = cleaned.split("=", 1)
        key = _normalize_key(key_part)
        if key:
            params[key] = (val_part.strip(), line_no)
    return params


def _try_float(raw: str) -> float | None:
    try:
        val = float(raw.split()[0])
    except (ValueError, IndexError):
        return None
    return val if math.isfinite(val) else None


def _try_int(raw: str) -> int | None:
    tokens = raw.split()
    if not tokens:
        return None
    try:
        return int(tokens[0])
    except ValueError:
        return None


def lint_mdp(text: str, path: str | None = None) -> list[Finding]:
    """Run static validation rules GMX001-GMX007 on a GROMACS .mdp file."""
    params = parse_mdp(text)
    findings: list[Finding] = []

    def get_norm(key: str) -> tuple[str | None, int | None]:
        entry = params.get(key)
        if entry is None:
            return None, None
        return _normalize_val(entry[0]), entry[1]

    integrator, int_line = get_norm("integrator")
    dt_raw = params.get("dt")
    dt_val = _try_float(dt_raw[0]) if dt_raw is not None else None
    nsteps_raw = params.get("nsteps")

    # GMX007: invalid dt or nsteps
    if dt_raw is not None and (dt_val is None or dt_val <= 0.0):
        findings.append(
            Finding(
                rule_id="GMX007",
                severity=Severity.ERROR,
                line=dt_raw[1],
                file=path,
                message=f"Invalid timestep 'dt = {dt_raw[0]}'; must be a positive number.",
                suggestion="Set dt to a positive value in ps (e.g. 0.002).",
            )
        )

    if nsteps_raw is not None:
        nsteps_val = _try_int(nsteps_raw[0])
        if nsteps_val is None or nsteps_val < -1:
            findings.append(
                Finding(
                    rule_id="GMX007",
                    severity=Severity.ERROR,
                    line=nsteps_raw[1],
                    file=path,
                    message=f"Invalid step count 'nsteps = {nsteps_raw[0]}'; must be an integer >= -1.",
                    suggestion="Set nsteps to a non-negative integer (or -1 for unlimited steps).",
                )
            )

    # GMX001: MD integrator with dt > 0.001 ps without constraints
    constraints, con_line = get_norm("constraints")
    if (
        integrator in _MD_INTEGRATORS
        and dt_val is not None
        and dt_val > 0.001
        and (constraints is None or constraints == "none")
    ):
        findings.append(
            Finding(
                rule_id="GMX001",
                severity=Severity.ERROR,
                line=con_line or (dt_raw[1] if dt_raw else int_line),
                file=path,
                message=(
                    f"Integrator '{integrator}' uses dt = {dt_val} ps (> 0.001 ps) "
                    "without bond constraints."
                ),
                suggestion="Set 'constraints = h-bonds' (or reduce dt <= 0.001 ps).",
            )
        )

    # GMX002: Berendsen thermostat
    tcoupl, tc_line = get_norm("tcoupl")
    if tcoupl == "berendsen":
        findings.append(
            Finding(
                rule_id="GMX002",
                severity=Severity.WARN,
                line=tc_line,
                file=path,
                message="Thermostat 'berendsen' does not sample a canonical NVT/NPT ensemble.",
                suggestion="Use 'tcoupl = V-rescale' or 'Nose-Hoover'.",
            )
        )

    # GMX003: Parrinello-Rahman with gen-vel = yes
    pcoupl, pc_line = get_norm("pcoupl")
    gen_vel, _ = get_norm("gen-vel")
    if pcoupl == "parrinello-rahman" and gen_vel == "yes":
        findings.append(
            Finding(
                rule_id="GMX003",
                severity=Severity.WARN,
                line=pc_line,
                file=path,
                message="Parrinello-Rahman barostat combined with 'gen-vel = yes' can destabilize box scaling.",
                suggestion="Equilibrate first with 'C-rescale' (or 'Berendsen'), or set 'gen-vel = no' when continuing.",
            )
        )

    # GMX004: Deprecated group cutoff-scheme
    cutoff_scheme, cs_line = get_norm("cutoff-scheme")
    if cutoff_scheme == "group":
        findings.append(
            Finding(
                rule_id="GMX004",
                severity=Severity.ERROR,
                line=cs_line,
                file=path,
                message="'cutoff-scheme = group' was removed in modern GROMACS (>= 2020).",
                suggestion="Set 'cutoff-scheme = Verlet'.",
            )
        )

    # GMX005: Plain cut-off electrostatics
    coulombtype, ct_line = get_norm("coulombtype")
    if coulombtype == "cut-off":
        findings.append(
            Finding(
                rule_id="GMX005",
                severity=Severity.WARN,
                line=ct_line,
                file=path,
                message="Plain 'coulombtype = Cut-off' introduces severe electrostatic artifacts in condensed phases.",
                suggestion="Use 'coulombtype = PME' for periodic systems.",
            )
        )

    # GMX006: PME with rcoulomb != rvdw
    if coulombtype == "pme" and "rcoulomb" in params and "rvdw" in params:
        rcoul_val = _try_float(params["rcoulomb"][0])
        rvdw_val = _try_float(params["rvdw"][0])
        if (
            rcoul_val is not None
            and rvdw_val is not None
            and not math.isclose(rcoul_val, rvdw_val, rel_tol=1e-9, abs_tol=1e-9)
        ):
            findings.append(
                Finding(
                    rule_id="GMX006",
                    severity=Severity.WARN,
                    line=params["rcoulomb"][1],
                    file=path,
                    message=f"PME 'rcoulomb' ({rcoul_val}) differs from 'rvdw' ({rvdw_val}).",
                    suggestion="Verify both cutoffs match (e.g. both 1.0 or 1.2 nm) as required by your force field.",
                )
            )

    return findings
