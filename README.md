# mdguard

[![CI](https://github.com/z2804715956-create/mdguard/actions/workflows/ci.yml/badge.svg)](https://github.com/z2804715956-create/mdguard/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/mdguard.svg)](https://pypi.org/project/mdguard/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[中文文档 (README_zh.md)](README_zh.md)

**`mdguard`** is a zero-dependency static input linter and simulation diagnostics CLI/library for **GROMACS** (`.mdp`, `.xvg`) and **LAMMPS** (`in.*`, `log.lammps`).

Catch costly molecular dynamics setup mistakes (missing constraints, deprecated cutoff schemes, overlapping time-integration fixes, bad thermostat damping) **before** submitting jobs to HPC queues, and summarize equilibration drift and block-averaged errors in seconds.

## Why mdguard?

- **Zero runtime dependencies**: Pure Python `>=3.10` standard library — installable anywhere, including air-gapped HPC login nodes.
- **Actionable MD lint rules**: Covers GROMACS (`GMX001`–`GMX007`) and LAMMPS (`LMP001`–`LMP006`) with line numbers and concrete fixes.
- **Quick post-run checks**: Parses `log.lammps` multi-run thermo blocks (drift, 5-block SEM, `NaN`/`Inf` detection) and `.xvg` time series with equilibration skipping (`--skip`).
- **CI-friendly**: Supports `--strict` and `--json` output with clean exit codes (`0` clean, `1` errors/warnings, `2` invalid input).

## Installation

```bash
pip install mdguard
```

Or install from source:

```bash
git clone https://github.com/z2804715956-create/mdguard.git
cd mdguard
pip install -e .
```

## Quick Start

### 1. Lint GROMACS `.mdp` or LAMMPS `in.*` files

```bash
mdguard lint examples/bad.mdp examples/in.bad
mdguard lint production.mdp --strict --json
```

### 2. Inspect `log.lammps` thermo blocks

```bash
mdguard log log.lammps
mdguard log log.lammps --json
```

### 3. Summarize GROMACS `.xvg` series

```bash
mdguard xvg examples/energy.xvg --skip 0.2
```

### Python API

```python
from mdguard import lint_mdp, lint_lammps, analyze_lammps_log, analyze_xvg

findings = lint_mdp(open("md.mdp").read(), path="md.mdp")
for item in findings:
    print(item.rule_id, item.severity.value, item.message)
```

## Lint Rules Reference

### GROMACS (`.mdp`)

| Rule | Severity | Check |
| :--- | :--- | :--- |
| `GMX001` | ERROR | MD integrator with `dt > 0.001` ps and no bond `constraints` (`none` or unset) |
| `GMX002` | WARN | `tcoupl = berendsen` does not sample a canonical NVT/NPT ensemble |
| `GMX003` | WARN | `pcoupl = Parrinello-Rahman` combined with `gen-vel = yes` |
| `GMX004` | ERROR | Deprecated `cutoff-scheme = group` (removed in GROMACS >= 2020) |
| `GMX005` | WARN | Plain `coulombtype = Cut-off` for electrostatics |
| `GMX006` | WARN | `coulombtype = PME` with mismatched `rcoulomb` and `rvdw` |
| `GMX007` | ERROR | Non-positive `dt` or invalid `nsteps` (`< -1` or non-integer) |

### LAMMPS (`in.*`)

| Rule | Severity | Check |
| :--- | :--- | :--- |
| `LMP001` | ERROR | Multiple active time-integration fixes (`nve`/`nvt`/`npt`/`nph`) on overlapping groups |
| `LMP002` | WARN | Large `timestep` relative to `units` (`real > 2.0 fs`, `metal > 0.002 ps`, `si > 2e-15 s`) |
| `LMP003` | WARN | `fix nvt`/`npt` `Tdamp` outside `[10 * dt, 1000 * dt]` |
| `LMP004` | WARN | `run N` (`N > 0`) without a preceding `thermo` output command |
| `LMP005` | WARN | `timestep` or `pair_style` declared before `units` (defaults silently to `lj`) |
| `LMP006` | INFO | `pppm`/`ewald` kspace style with non-periodic boundary and no `kspace_modify slab` |

## Contributing & Security

- See [CONTRIBUTING.md](CONTRIBUTING.md) for local testing and adding new rules.
- See [SECURITY.md](SECURITY.md) for reporting security issues.
- Released under the [MIT License](LICENSE).
