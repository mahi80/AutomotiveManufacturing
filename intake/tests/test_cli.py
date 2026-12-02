import json

import pytest
from conftest import ROOT

from intake.cli import main
from intake.records import TYPES, json_schemas


def test_the_schemas_in_the_repository_are_the_ones_the_code_gives():
    for name, schema in json_schemas().items():
        assert json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8")) == schema, f"run: python -m intake schemas --out schemas ({name})"
    assert {p.name for p in (ROOT / "schemas").glob("*.json")} == {f"{name}.schema.json" for name in TYPES}


def test_the_demo_command_reads_both_plants(tmp_path, capsys):
    assert main(["demo", "--out", str(tmp_path / "demo")]) == 0
    printed = capsys.readouterr().out
    assert "DEMO-1: 6 files" in printed and "DEMO-2: 9 files" in printed and "3  needs review" in printed
    assert (tmp_path / "demo" / "DEMO-2" / "production" / "NCR-26-007.pdf").exists()
    assert len(list((tmp_path / "demo" / "data" / "originals").rglob("*.*"))) == 14              # every original kept once, the copy not twice


def test_a_wrong_folder_or_code_book_stops_with_a_sentence(tmp_path):
    with pytest.raises(SystemExit, match="No such folder"):
        main(["run", str(tmp_path / "nowhere"), "--plant", "DEMO-1", "--profile", str(ROOT / "profiles" / "kit.yaml"), "--codebook", str(ROOT / "codebooks" / "demo-1.yaml"), "--db", "memory://"])
    with pytest.raises(SystemExit, match="code book is for plant DEMO-1"):
        main(["run", str(tmp_path), "--plant", "DEMO-9", "--profile", str(ROOT / "profiles" / "kit.yaml"), "--codebook", str(ROOT / "codebooks" / "demo-1.yaml"), "--db", "memory://"])
    with pytest.raises(SystemExit, match="empty at every start"):
        main(["serve", "--db", "memory://"])
