"""Command-line interface for mdguard."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from mdguard.lammps import analyze_lammps_log, lint_lammps
from mdguard.mdp import lint_mdp
from mdguard.models import Finding, Severity
from mdguard.xvg import analyze_xvg

__version__ = "0.1.0"


def _detect_format(path: Path, text: str) -> str:
    suffix = path.suffix.lower()
    name = path.name.lower()
    if suffix == ".mdp":
        return "mdp"
    if suffix in {".lmp", ".in"} or name.startswith("in."):
        return "lammps"
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith(";"):
            return "mdp"
        if s.startswith("#"):
            return "lammps"
        if "=" in s and not s.startswith("variable "):
            return "mdp"
        return "lammps"
    return "lammps"


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _print_findings(findings: list[Finding]) -> None:
    if not findings:
        print("OK: no issues found.")
        return
    for f in findings:
        loc = f"{f.file or '<input>'}:{f.line}" if f.line is not None else (f.file or "<input>")
        print(f"[{f.severity.value}] {f.rule_id} {loc}: {f.message}")
        if f.suggestion:
            print(f"  -> {f.suggestion}")


def _cmd_lint(args: argparse.Namespace) -> int:
    all_findings: list[Finding] = []
    for raw_path in args.files:
        path = Path(raw_path)
        if not path.is_file():
            print(f"Error: file not found: {raw_path}", file=sys.stderr)
            return 2
        text = _read_text(path)
        fmt = _detect_format(path, text) if args.format == "auto" else args.format
        if fmt == "mdp":
            all_findings.extend(lint_mdp(text, path=str(path)))
        else:
            all_findings.extend(lint_lammps(text, path=str(path)))

    if args.json:
        payload = {"findings": [f.to_dict() for f in all_findings]}
        print(json.dumps(payload, indent=2))
    else:
        _print_findings(all_findings)

    has_error = any(f.severity == Severity.ERROR for f in all_findings)
    has_warn = any(f.severity == Severity.WARN for f in all_findings)
    if has_error or (args.strict and has_warn):
        return 1
    return 0


def _cmd_log(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.is_file():
        print(f"Error: file not found: {args.file}", file=sys.stderr)
        return 2
    runs = analyze_lammps_log(_read_text(path))

    if args.json:
        print(json.dumps({"file": str(path), "runs": [r.to_dict() for r in runs]}, indent=2))
    elif not runs:
        print(f"No thermo blocks found in {path}.")
    else:
        for run in runs:
            print(f"Run #{run.run_index} ({run.n_rows} rows):")
            print(f"  {'Column':<14} {'Mean':>12} {'Std':>12} {'SEM':>12} {'Drift%':>10}")
            for col in run.columns:
                st = run.stats.get(col)
                if st is None:
                    continue
                sem_s = f"{st.sem:.4g}" if st.sem is not None else "-"
                drift_s = f"{st.drift_pct:+.2f}%" if st.drift_pct is not None else "-"
                print(f"  {col:<14} {st.mean:>12.4g} {st.std:>12.4g} {sem_s:>12} {drift_s:>10}")
            for w in run.warnings:
                print(f"  [WARN] {w}")

    if not runs:
        return 1
    if any("NaN/Inf" in w for run in runs for w in run.warnings):
        return 1
    return 0


def _cmd_xvg(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.is_file():
        print(f"Error: file not found: {args.file}", file=sys.stderr)
        return 2
    try:
        series = analyze_xvg(_read_text(path), skip_fraction=args.skip)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({"file": str(path), **series.to_dict()}, indent=2))
    elif series.n_points == 0:
        print(f"No numeric data points found in {path}.")
    else:
        heading = series.title or str(path)
        print(f"{heading} (kept {series.n_points} points, skipped {series.discarded_points})")
        print(f"  {'Series':<20} {'Mean':>12} {'Std':>12} {'SEM':>12} {'Min':>12} {'Max':>12}")
        for name, st in series.stats.items():
            sem_s = f"{st.sem:.4g}" if st.sem is not None else "-"
            print(
                f"  {name:<20} {st.mean:>12.4g} {st.std:>12.4g} "
                f"{sem_s:>12} {st.min:>12.4g} {st.max:>12.4g}"
            )

    return 0 if series.n_points > 0 else 1


def build_parser() -> argparse.ArgumentParser:
    """Construct the top-level mdguard argument parser."""
    parser = argparse.ArgumentParser(
        prog="mdguard",
        description="Static linter and log/series diagnostics for GROMACS and LAMMPS.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    p_lint = sub.add_parser("lint", help="Lint GROMACS .mdp or LAMMPS input scripts.")
    p_lint.add_argument("files", nargs="+", help="Input file path(s) to check.")
    p_lint.add_argument(
        "--format",
        choices=["auto", "mdp", "lammps"],
        default="auto",
        help="Force input format instead of auto-detection.",
    )
    p_lint.add_argument("--strict", action="store_true", help="Treat warnings as failures (exit 1).")
    p_lint.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_lint.set_defaults(func=_cmd_lint)

    p_log = sub.add_parser("log", help="Analyze thermo blocks in a LAMMPS log file.")
    p_log.add_argument("file", help="Path to log.lammps.")
    p_log.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_log.set_defaults(func=_cmd_log)

    p_xvg = sub.add_parser("xvg", help="Summarize numeric series in a GROMACS .xvg file.")
    p_xvg.add_argument("file", help="Path to .xvg file.")
    p_xvg.add_argument(
        "--skip",
        type=float,
        default=0.0,
        help="Fraction of initial data points to discard (0.0 <= skip < 1.0).",
    )
    p_xvg.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_xvg.set_defaults(func=_cmd_xvg)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning an exit status code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
