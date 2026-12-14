"""Unit tests for LAMMPS input script linting and log.lammps analysis."""

from mdguard import Severity, analyze_lammps_log, lint_lammps


def test_valid_lammps_script_with_unfix_and_continuation() -> None:
    script = """
    units real
    boundary p p p
    pair_style lj/cut 10.0
    timestep 1.0
    thermo 500
    fix 1 all nvt &
        temp 300.0 300.0 100.0
    run 1000
    unfix 1
    fix 2 all npt temp 300.0 300.0 ${tdamp} iso 1.0 1.0 1000.0
    run 1000
    """
    assert lint_lammps(script) == []


def test_lammps_rules_lmp001_to_lmp006() -> None:
    script = """
    pair_style lj/cut/coul/long 10.0
    boundary p p f
    kspace_style pppm 1e-4
    units real
    timestep 4.0
    fix 1 all nve
    fix 2 all nvt temp 300 300 10.0
    run 500
    """
    findings = lint_lammps(script, path="in.bad")
    by_id = {f.rule_id: f for f in findings}
    assert by_id["LMP001"].severity == Severity.ERROR
    assert by_id["LMP002"].severity == Severity.WARN
    assert by_id["LMP003"].severity == Severity.WARN
    assert by_id["LMP004"].severity == Severity.WARN
    assert by_id["LMP005"].severity == Severity.WARN
    assert by_id["LMP006"].severity == Severity.INFO


def test_kspace_slab_suppresses_lmp006() -> None:
    script = """
    units real
    boundary p p f
    kspace_style pppm 1e-4
    kspace_modify slab 3.0
    thermo 100
    timestep 1.0
    fix 1 all nvt temp 300 300 100.0
    run 100
    """
    assert lint_lammps(script) == []


def test_analyze_lammps_log_multi_run_nan_and_drift() -> None:
    rows_run1 = "\n".join(
        f"{i * 100} {300.0 + i * 20.0:.1f} {-1000.0 + i * 5.0:.1f}" for i in range(10)
    )
    log_text = f"""
    LAMMPS (2 Aug 2023)
    Step Temp TotEng
    {rows_run1}
    Loop time of 1.23 on 4 procs

    Step Temp TotEng
    0 300.0 -1000.0
    100 nan -999.0
    Loop time of 0.12 on 4 procs
    """
    runs = analyze_lammps_log(log_text)
    assert len(runs) == 2

    assert runs[0].n_rows == 10
    assert runs[0].stats["Temp"].sem is not None
    assert runs[0].stats["Temp"].drift_pct is not None
    assert any("Temp" in w and "drifted" in w for w in runs[0].warnings)

    assert runs[1].n_rows == 2
    assert any("NaN/Inf" in w for w in runs[1].warnings)
