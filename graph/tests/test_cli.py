"""The commands."""
from rdflib import Graph

from assay_graph import ROOT, build, cli


def run(capsys, *args):
    code = cli.main(list(args))
    return code, capsys.readouterr().out


def test_ontology(capsys):
    code, out = run(capsys, "ontology")
    assert code == 0 and "31 classes, 31 relations, 34 properties" in out and "Segment response, in operations performance" in out


def test_check_reports_the_gate_and_the_rules(capsys):
    code, out = run(capsys, "check", "--plant", "moulding")
    assert code == 0 and "Data-quality gate: passed" in out and "Plant rules: 8 records break a rule" in out
    assert "A tool is changed or serviced before its usage limit" in out and "M-2235 · Camera check" in out


def test_trace_and_contain_default_to_the_lot_in_the_notification(capsys):
    code, out = run(capsys, "trace", "--plant", "tablets", "--task", "8")
    assert code == 0 and "Lot B-0360" in out and "Kneading time" in out and "API-0468" in out
    code, out = run(capsys, "contain", "--plant", "tablets", "--task", "8")
    assert code == 0 and "Timer card fault" in out and out.count("Wet granulation  2026-01-2") == 11 and "PS-11" in out


def test_contain_lists_the_lots_made_on_the_same_dies(capsys):
    code, out = run(capsys, "contain", "--plant", "fasteners", "--task", "3")
    assert code == 0 and "Lot L-0417" in out
    (dies,) = [line.split() for line in out.splitlines() if line.strip().startswith("Thread-rolling dies")]
    assert dies[-9:] == ["Thread", "rolling", "65", "L-0354", "L-0418", "65", "2026-01-05", "23:33", "108"]


def test_build_writes_turtle_that_reads_back(capsys, tmp_path):
    target = tmp_path / "moulding.ttl"
    code, out = run(capsys, "build", "--plant", "moulding", "--out", str(target))
    assert code == 0 and "triples written" in out
    assert len(Graph().parse(target)) == len(build.extract("moulding"))


def test_build_can_write_one_lots_story(capsys, tmp_path):
    target = tmp_path / "lot.ttl"
    code, out = run(capsys, "build", "--plant", "tablets", "--task", "8", "--lot", "B-0360", "--out", str(target))
    assert code == 0 and target.read_text(encoding="utf-8") == (ROOT / "examples" / "tablets-0008-B-0360.ttl").read_text(encoding="utf-8")


def test_a_request_that_cannot_be_met_is_explained(capsys):
    assert cli.main(["build", "--plant", "moulding", "--lot", "B-0360"]) == 2
    assert capsys.readouterr().err == "Cannot do that: There is no lot B-0360 in this extract.\n"
    assert cli.main(["check", "--plant", "moulding", "--task", "3"]) == 2
    assert "It has one run: leave the task out." in capsys.readouterr().err


def test_gate_over_extracts(capsys):
    code, out = run(capsys, "gate", "--plant", "moulding")
    assert code == 0 and "1 of 1 extracts passed the data-quality gate." in out


def test_the_example_file_is_what_the_code_writes_today():
    example = ROOT / "examples" / "tablets-0008-B-0360.ttl"
    assert example.read_text(encoding="utf-8") == build.turtle(build.about(build.extract("tablets", 8), "B-0360"))
