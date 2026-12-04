import json

from assay_env import agents, cli, tasks, verify
from assay_env.plants import fasteners as plant
from assay_env.episode import Episode


def test_the_task_list_is_written_without_the_answers(tmp_path, capsys):
    out = tmp_path / "tasks.jsonl"
    assert cli.main(["tasks", "--count", "14", "--out", str(out)]) == 0
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(rows) == 14 and set(rows[0]) == {"id", "plant", "seed", "level", "split"}
    assert not any(fault in out.read_text() for fault in plant.FAULTS)
    assert cli.main(["tasks", "--count", "2"]) == 0 and capsys.readouterr().out.count("\n") == 3


def test_brief_shows_the_instruction_and_the_tools(capsys):
    assert cli.main(["brief", "--task", "1"]) == 0
    out = capsys.readouterr().out
    assert "A customer has complained." in out and "submit_report(cause, evidence, hold_lots, actions)" in out and "station_records(station, first, last)" in out
    assert tasks.task(1).fault in out, "the cause is on the list of causes, like every other"
    assert plant.ROOT[tasks.task(1).fault] not in out


def test_run_prints_a_table_and_saves_each_run(tmp_path, capsys):
    assert cli.main(["run", "--agent", "scripted,shortcut", "--tasks", "0-6", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "scripted" in out and "7/7" in out and "mean by fault" in out
    saved = json.loads((tmp_path / "scripted" / "fasteners-0003.json").read_text(encoding="utf-8"))
    assert saved["score"]["solved"] and saved["steps"][-1]["tool"] == "submit_report" and saved["instruction"].startswith("You are the quality engineer")
    assert len(list((tmp_path / "shortcut").glob("*.json"))) == 7
    assert cli.main(["run", "--agent", "wizard"]) == 2 and "Stopped: Unknown agent 'wizard'" in capsys.readouterr().err


def test_the_gate_passes_and_names_what_fails(capsys, monkeypatch):
    assert cli.main(["gate", "--tasks", "0-13"]) == 0 and "Gate passed." in capsys.readouterr().out
    monkeypatch.setitem(agents.ALL, "hold_everything", agents.oracle)            # as if a cheat had found a way through
    assert cli.main(["gate", "--tasks", "0-13"]) == 1
    assert "hold_everything: none solves a task" in capsys.readouterr().out
    monkeypatch.setitem(agents.ALL, "scripted", agents.shortcut)                 # as if a task could no longer be solved
    assert "scripted: mean 95 or more" in "\n".join(cli.gate(tasks.pick("0-13"))[2])


def test_the_gate_catches_a_scorer_that_lets_a_recall_of_everything_pass(capsys, monkeypatch):
    monkeypatch.setattr(verify, "SPARE", 10 ** 6)                                # as the scorer was: any hold that missed nothing would do
    assert cli.main(["gate", "--tasks", "0-13"]) == 1
    out = capsys.readouterr().out
    assert "recall_all: solves no task" in out and "shortcut: solves no task" not in out


def test_model_runs_an_endpoint_and_saves_the_conversation(tmp_path, capsys, stand_in, endpoint):
    for i in range(3):
        stand_in.knows(Episode(tasks.task(i)))
    assert cli.main(["model", "--url", endpoint, "--model", "lab/stand-in", "--tasks", "0-2", "--out", str(tmp_path), "--temperature", "0"]) == 0
    out = capsys.readouterr().out
    assert out.count("solved") >= 3 and "report handed in" in out and "lab/stand-in" in out
    saved = json.loads((tmp_path / "lab_stand-in" / "fasteners-0001.json").read_text(encoding="utf-8"))
    assert saved["model_run"]["model"] == "lab/stand-in" and saved["model_run"]["messages"][0]["role"] == "system" and saved["score"]["solved"]
    assert stand_in.requests[0]["body"]["temperature"] == 0 and stand_in.requests[0]["body"]["max_tokens"] == 2000
    assert cli.main(["model", "--url", "http://127.0.0.1:9/v1", "--model", "m", "--tasks", "0", "--key-env", "NO_SUCH_KEY_VAR"]) == 2
    assert "NO_SUCH_KEY_VAR is not set" in capsys.readouterr().err
