# Contributing to mdguard

Thank you for contributing to `mdguard`!

## Development Setup

```bash
git clone https://github.com/z2804715956-create/mdguard.git
cd mdguard
python -m pip install -e ".[dev]"
pytest -v
```

## Adding a New Lint Rule

1. Open an issue using the **New Lint Rule** template (or comment on an existing issue) with the target engine (`GROMACS` or `LAMMPS`), physical rationale, and minimal reproducing input.
2. Assign the next sequential rule ID (`GMX008`, `LMP007`, etc.) in `src/mdguard/mdp.py` or `src/mdguard/lammps.py`.
3. Add positive (triggers rule) and negative (valid input does not trigger) unit tests under `tests/`.
4. Document the rule in the `README.md` rule reference table and add an entry to `CHANGELOG.md`.

## Pull Request Checklist

- Zero third-party runtime dependencies added to `src/mdguard/`.
- All tests pass with `pytest -v`.
- Clear docstrings and type annotations on new public functions.
