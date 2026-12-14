"""Unit tests for GROMACS .mdp parsing and linting."""

from mdguard import Severity, lint_mdp, parse_mdp


def test_parse_mdp_normalizes_keys_and_strips_comments() -> None:
    text = """
    ; Production MD settings
    integrator = md ; leap-frog
    cutoff_scheme = Verlet
    dt = 0.002 ; ps
    """
    parsed = parse_mdp(text)
    assert parsed["integrator"] == ("md", 3)
    assert parsed["cutoff-scheme"] == ("Verlet", 4)
    assert parsed["dt"] == ("0.002", 5)


def test_valid_mdp_has_no_findings() -> None:
    text = """
    integrator = md
    dt = 0.002
    nsteps = 50000
    cutoff-scheme = Verlet
    coulombtype = PME
    rcoulomb = 1.2
    rvdw = 1.2
    constraints = h-bonds
    tcoupl = V-rescale
    pcoupl = Parrinello-Rahman
    gen-vel = no
    """
    assert lint_mdp(text) == []


def test_nsteps_minus_one_is_allowed() -> None:
    text = """
    integrator = md
    dt = 0.001
    nsteps = -1
    cutoff-scheme = Verlet
    coulombtype = PME
    """
    assert lint_mdp(text) == []


def test_mdp_rules_gmx001_to_gmx007() -> None:
    text = """
    integrator = md
    dt = 0.002
    nsteps = -5
    cutoff-scheme = group
    coulombtype = Cut-off
    tcoupl = berendsen
    pcoupl = Parrinello-Rahman
    gen_vel = yes
    """
    findings = lint_mdp(text, path="bad.mdp")
    by_id = {f.rule_id: f for f in findings}
    assert by_id["GMX001"].severity == Severity.ERROR
    assert by_id["GMX002"].severity == Severity.WARN
    assert by_id["GMX003"].severity == Severity.WARN
    assert by_id["GMX004"].severity == Severity.ERROR
    assert by_id["GMX005"].severity == Severity.WARN
    assert by_id["GMX007"].severity == Severity.ERROR
    assert all(f.file == "bad.mdp" for f in findings)


def test_mdp_gmx006_and_invalid_dt() -> None:
    text = """
    integrator = steep
    dt = -0.001
    coulombtype = PME
    rcoulomb = 1.0
    rvdw = 1.2
    """
    findings = lint_mdp(text)
    ids = {f.rule_id for f in findings}
    assert "GMX006" in ids
    assert "GMX007" in ids
