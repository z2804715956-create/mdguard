"""mdguard: Static linter and log/series diagnostics for GROMACS and LAMMPS."""

from mdguard.lammps import analyze_lammps_log, lint_lammps
from mdguard.mdp import lint_mdp, parse_mdp
from mdguard.models import ColumnStats, Finding, Severity, ThermoRun, XvgSeries
from mdguard.xvg import analyze_xvg

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ColumnStats",
    "Finding",
    "Severity",
    "ThermoRun",
    "XvgSeries",
    "analyze_lammps_log",
    "analyze_xvg",
    "lint_lammps",
    "lint_mdp",
    "parse_mdp",
]
