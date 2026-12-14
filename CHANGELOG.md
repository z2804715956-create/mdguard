# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-14

### Added
- Static linter for GROMACS `.mdp` files (`GMX001`–`GMX007`) with comment stripping and key normalization.
- Static linter for LAMMPS input scripts (`LMP001`–`LMP006`) with `&` line continuation and `unfix` tracking.
- Multi-run `log.lammps` analyzer computing mean, std, 5-block SEM, half-split drift warnings, and `NaN`/`Inf` checks.
- GROMACS `.xvg` parser and statistical summarizer with `--skip` equilibration trimming.
- `mdguard` CLI (`lint`, `log`, `xvg`) supporting `--strict`, `--format`, and `--json`.
