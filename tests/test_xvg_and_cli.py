"""Unit tests for GROMACS .xvg analysis and CLI exit codes."""

import json
from pathlib import Path

from mdguard import analyze_xvg
from mdguard.cli import main


def test_analyze_xvg_metadata_skip_and_sem() -> None:
    data_lines = "\n".join(f"{i * 2.0:.1f} {100.0 + i:.2f} {200.0 + 2 * i:.2f}" for i in range(20))
    xvg_text = f"""
    # GROMACS energy output
    @    title "System Energy"
    @    xaxis  label "Time (ps)"
    @    yaxis  label "(kJ/mol)"
    @ s0 legend "Potential"
    @ s1 legend "Total Energy"
    {data_lines}
    """
    res = analyze_xvg(xvg_text, skip_fraction=0.5)
    assert res.title == "System Energy"
    assert res.legends == ["Potential", "Total Energy"]
    assert res.discarded_points == 10
    assert res.n_points == 10
    assert res.stats["Potential"].sem is not None
    assert res.stats["Potential"].min == 110.0
    assert res.stats["Potential"].max == 119.0


def test_cli_lint_log_xvg_exit_codes_and_json(tmp_path: Path, capsys) -> None:
    bad_mdp = tmp_path / "md.mdp"
    bad_mdp.write_text("integrator = md\ndt = 0.002\ncutoff-scheme = group\n", encoding="utf-8")

    code = main(["lint", str(bad_mdp), "--json"])
    assert code == 1
    out = json.loads(capsys.readouterr().out)
    rule_ids = {item["rule_id"] for item in out["findings"]}
    assert {"GMX001", "GMX004"}.issubset(rule_ids)

    warn_mdp = tmp_path / "warn.mdp"
    warn_mdp.write_text("integrator = md\ndt = 0.001\ntcoupl = berendsen\n", encoding="utf-8")
    assert main(["lint", str(warn_mdp)]) == 0
    assert main(["lint", str(warn_mdp), "--strict"]) == 1
    capsys.readouterr()

    log_file = tmp_path / "log.lammps"
    log_file.write_text("Step Temp\n0 300.0\n100 301.0\nLoop time of 0.1\n", encoding="utf-8")
    assert main(["log", str(log_file), "--json"]) == 0
    log_out = json.loads(capsys.readouterr().out)
    assert len(log_out["runs"]) == 1

    xvg_file = tmp_path / "energy.xvg"
    xvg_file.write_text('@ s0 legend "Temp"\n0.0 300.0\n1.0 302.0\n', encoding="utf-8")
    assert main(["xvg", str(xvg_file), "--json"]) == 0
    xvg_out = json.loads(capsys.readouterr().out)
    assert xvg_out["stats"]["Temp"]["mean"] == 301.0

    assert main(["lint", str(tmp_path / "missing.mdp")]) == 2
