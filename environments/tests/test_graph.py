"""The plant graph as two more tools: what an agent is told, what the tools answer, and what the built-in agents do with them."""
import json
import re

import pytest

pytest.importorskip("rdflib", reason="the graph tools need graph/requirements.txt")
pytest.importorskip("pyshacl", reason="the graph tools need graph/requirements.txt")

from assay_env import agents, cli, graph_tools, plants, tasks, toolkit       # noqa: E402
from assay_env.episode import Episode                                         # noqa: E402
from conftest import text                                                     # noqa: E402

FIRST = {plant: [tasks.task(i, plant) for i in range(len(plants.get(plant).W.FAULTS))] for plant in plants.NAMES}      # one task for each fault, level 1


def with_graph(number, plant="tablets"):
    return Episode(tasks.task(number, plant), graph=True)


def test_nothing_changes_unless_the_graph_is_asked_for():
    plain = Episode(tasks.task(8, "tablets"))
    assert not plain.graph and "graph" not in plain.brief and "plant graph" not in plain.instruction
    assert [t["name"] for t in plain.tools] == [t["name"] for t in plants.get("tablets").SCHEMAS]
    assert plain.call("graph_check", {})["error"].startswith("Unknown tool 'graph_check'. The tools are: process_limits")
    assert "graph" not in plain.transcript("x")


def test_an_agent_is_told_about_both_tools_in_its_plants_words():
    tablets, fasteners = with_graph(8), with_graph(3, "fasteners")
    assert tablets.brief["graph"] == ["graph_check", "graph_ask"] and tablets.transcript("x")["graph"] is True
    names = [t["name"] for t in tablets.tools]
    assert names[-3:] == ["graph_check", "graph_ask", "submit_report"] and names[:-3] == [t["name"] for t in plants.get("tablets").SCHEMAS[:-1]]
    check, ask = tablets.tools[-3], tablets.tools[-2]
    assert set(check["parameters"]["properties"]) == {"batch"} and check["parameters"]["required"] == []
    assert set(ask["parameters"]["properties"]) == {"question", "batch", "parameter", "step", "hours"} and ask["parameters"]["required"] == ["question"]
    assert ask["parameters"]["properties"]["question"]["enum"] == ["trace", "inputs", "where_used", "events_near", "same_conditions", "same_asset", "same_tool_run", "trend", "rejects", "hierarchy"]
    assert set(fasteners.tools[-3]["parameters"]["properties"]) == {"lot"}
    told = tablets.instruction
    assert told.startswith(Episode(tasks.task(8, "tablets")).instruction) and "The plant graph" in told
    assert "Give a batch to see only its own" in told and " lot " not in told.split("The plant graph")[1].replace("bought-in lot", "")
    assert "which lots ran between the same two changes of a tool" in fasteners.instruction
    for question in ask["parameters"]["properties"]["question"]["enum"]:
        assert f"\n    {question} " in told


def test_the_rule_check_is_one_pull_and_shows_its_sources():
    ep = with_graph(8)
    out = ep.call("graph_check", {})
    assert (ep.calls, ep.pulls, ep.tests) == (1, 1, 0) and ep.sources == {"notification", "granulation", "qc"}
    kneading = next(r for r in out["rows"] if r.get("parameter") == "granulation.kneading_s")
    assert kneading == {"rule": "A recorded number is inside its parameter's limits", "severity": "Violation", "step": "Wet granulation", "parameter": "granulation.kneading_s",
                        "what": "Kneading time: 343 to 414 s, limit 180 to 240", "batches": ["B-0353 to B-0363"], "count": 11, "source": "granulation"}
    own = ep.call("graph_check", {"batch": "B-0360"})["rows"]
    assert [r["batch"] for r in own] == ["B-0360"] * 3 and {r["source"] for r in own} == {"granulation", "qc"} and not any("record" in r for r in own)
    assert len(text(out)) < 1000 < len(text(Episode(tasks.task(8, "tablets")).call("station_records", {"station": "granulation", "first": "B-0340", "last": "B-0369"})))


def test_a_question_shows_the_log_it_rests_on_and_writes_times_as_the_plant_does():
    ep = with_graph(8)
    (event,) = ep.call("graph_ask", {"question": "events_near", "batch": "B-0360"})["rows"]
    assert event["source"] == "equipment" and (event["stepAt"], event["from"], event["to"], event["open"]) == ("Day 21 01:00", "Day 18 14:00", "Day 22 01:40", True)
    assert "equipment" in ep.sources and ep.pulls == 1
    (shared,) = ep.call("graph_ask", {"question": "same_conditions", "batch": "B-0360"})["rows"]
    assert shared["batches"] == ["B-0353 to B-0363"] and shared["count"] == 11 and shared["sent_out"] == 2 and shared["source"] == "equipment"
    trace = ep.call("graph_ask", {"question": "trace", "batch": "B-0360"})["rows"]
    assert {r["source"] for r in trace} == set(plants.get("tablets").W.STATIONS) and trace[0]["at"] == "Day 20 23:30"
    fasteners = with_graph(3, "fasteners")
    dies = fasteners.call("graph_ask", {"question": "same_tool_run", "lot": "L-0417"})["rows"][1]
    assert dies["lots"] == ["L-0354 to L-0418"] and dies["changedAfter"] == "Day 1 23:33" and dies["source"] == "tooling" and fasteners.sources == {"complaint", "tooling"}
    gauge = next(r for r in fasteners.call("graph_check", {})["rows"] if r["source"] == "calibration")
    assert gauge["what"].endswith("calibration due Day −11 10:20; as found: not recorded")
    for ep in (ep, fasteners):
        answers = text([step["result"] for step in ep.steps])
        assert not re.search(r"\d{4}-\d\d-\d\d", answers), "a date slipped through in the graph's own form"


def test_every_question_answers_in_both_plants():
    for plant, lot, parameter, step in (("tablets", "B-0360", "granulation.kneading_s", "compression"), ("fasteners", "L-0417", "rolling.pitch_dia_mm", "rolling")):
        ep, one = with_graph(8 if plant == "tablets" else 3, plant), plants.get(plant).UNIT[0]
        for question in ep.tools[-2]["parameters"]["properties"]["question"]["enum"]:
            out = ep.call("graph_ask", {"question": question, **({} if question == "hierarchy" else {one: lot}), **({"parameter": parameter} if question == "trend" else {}),
                                        **({"step": step} if question == "rejects" else {})})
            assert "error" not in out and (out["rows"] or out["note"] == "Nothing found."), (plant, question)
            assert {row["source"] for row in out["rows"] if "source" in row} <= set(ep.kit.W.SOURCES)
        assert ep.pulls == 10 and ep.calls == 10


@pytest.mark.parametrize("args, error", [
    ({"question": "trace"}, "trace needs: batch. Missing: batch."),
    ({"question": "trace", "batch": "B-9999"}, "There is no batch B-9999 in the records."),
    ({"question": "why", "batch": "B-0360"}, "Unknown question 'why'. The questions are: trace, inputs"),
    ({"question": "events_near", "batch": "B-0360", "hours": "12"}, "hours must be a whole number."),
    ({"question": "events_near", "batch": "B-0360", "hours": True}, "hours must be a whole number."),
    ({"batch": "B-0360"}, "graph_ask takes: question, batch, parameter, step, hours. Missing: question."),
    ({"question": "trace", "lot": "B-0360"}, "graph_ask takes: question, batch, parameter, step, hours. Not known: lot."),
    ({"question": "rejects", "batch": "B-0360", "step": "drying"}, "No rejects are recorded at 'drying'."),
])
def test_a_call_the_graph_cannot_answer_comes_back_as_an_error(args, error):
    ep = with_graph(8)
    assert ep.call("graph_ask", args)["error"].startswith(error)
    assert ep.sources == {"notification"} and ep.pulls == 0 and ep.calls == 1


def test_a_task_with_no_broken_rule_says_so():
    ep = with_graph(0, "fasteners")                    # a seam in the wire breaks no rule
    assert ep.call("graph_check", {}) == {"rows": [], "note": "No record breaks a rule."}
    assert ep.call("graph_check", {"lot": ep.brief["complaint"]["lot"]}) == {"rows": [], "note": "No record of this lot breaks a rule."}
    assert ep.call("graph_ask", {"question": "same_conditions", "lot": ep.brief["complaint"]["lot"]}) == {"rows": [], "note": "Nothing found."}


def test_the_plain_agents_score_the_same_with_the_graph_on_offer():
    for plant in plants.NAMES:
        for task in FIRST[plant][:4]:
            for name in ("scripted", "shortcut", "hold_everything"):
                assert agents.play(name, Episode(task)) == agents.play(name, Episode(task, graph=True)), (task.id, name)


@pytest.fixture(scope="module")
def first_block():
    """Both graph agents on one task for each of the 15 faults, played once: {fault: (the solver's episode, its score, the guesser's score)}."""
    played = {}
    for plant in plants.NAMES:
        for task in FIRST[plant]:
            ep = Episode(task, graph=True)
            played[task.fault] = (ep, agents.play("graph_solver", ep), agents.play("hold_flagged", Episode(task, graph=True)))
    return played


def test_one_solver_works_both_plants_wherever_a_rule_is_broken(first_block):
    """The same function, no list of where to look. It stops only where no rule is broken: a seam in the wire."""
    assert len(first_block) == 15
    for fault, (ep, score, _) in first_block.items():
        if fault == "wire_seam":
            assert score["total"] == 0 and ep.report["evidence"] == [] and ep.calls == 2
        else:
            assert score["total"] == 100 and score["solved"] and ep.calls <= 3 and ep.steps[0]["tool"] == "graph_check", (fault, score)
            assert set(ep.kit.W.EVIDENCE[fault][0]) <= set(ep.report["evidence"])


def test_the_solvers_table_is_the_reference_solvers_checks_by_value():
    for plant in plants.NAMES:
        kit = plants.get(plant)
        assert {cause for cause, _ in kit.FINDINGS.values()} == set(kit.W.FAULTS) - {"wire_seam"}
        assert all(station in kit.W.STATIONS and set(logs) <= set(kit.LOGS) for (station, _), (_, logs) in ((key.split("."), hit) for key, hit in kit.FINDINGS.items()))
        named = {v for value in kit.GRAPH.values() for v in (value.values() if isinstance(value, dict) else [value])}
        assert named <= set(kit.W.SOURCES) and graph_tools.source(kit, "step", kit.W.STATIONS[0]) == kit.W.STATIONS[0]
        assert graph_tools.source(kit, "step", "dispatch") is None and graph_tools.source(kit, "other", None) is None


def test_a_guesser_with_the_graph_solves_what_it_could_not_before(first_block):
    """What the graph changes for the worse. hold_flagged is shortcut with one more call: the same guess, and the graph asked
    which lots to hold. Holding what the graph flags is right containment, so the guess is a full solution wherever the likeliest
    cause is the true one and a rule is broken. Without the graph the same guess solves nothing: it cannot tell which lots to hold."""
    solved = {fault for fault, (_, _, guess) in first_block.items() if guess["solved"]}
    likeliest = {cause for plant in plants.NAMES for cause in plants.get(plant).PRIOR.values()}
    assert solved == likeliest - {"wire_seam"} == {"bake_delay", "thread_die_worn", "bath_drift", "over_lubrication", "balance_drift", "worn_punches"}
    for fault, (ep, _, guess) in first_block.items():
        plain = agents.play("shortcut", Episode(ep.task))
        assert not plain["solved"] and guess["total"] >= plain["total"]
        assert guess["total"] == (100 if fault in solved else 80 if fault == "wire_seam" else 20), (fault, guess)


def test_the_answer_key_is_not_in_what_the_graph_tools_say():
    for plant in plants.NAMES:
        for task in FIRST[plant][-2:]:
            ep, one = Episode(task, graph=True), plants.get(plant).UNIT[0]
            lot = ep.brief["complaint"]["lot"]
            said = text([ep.call("graph_check", {}), *(ep.call("graph_ask", {"question": q, one: lot}) for q in ("trace", "inputs", "events_near", "same_conditions", "same_asset", "same_tool_run"))])
            for word in (*ep.kit.W.CAUSES, "affected", "tolerated", "decisive", "truth", ep.truth()["root_cause"]):
                assert word not in said, (task.id, word)


def test_whole_numbers_are_checked_like_other_arguments():
    spec = {"t": toolkit.tool("t", "x", {"n": {"type": "integer"}})}
    toolkit.check(spec, "t", {"n": 3})
    for wrong in ("3", 3.0, True, None):
        with pytest.raises(toolkit.ToolError, match="n must be a whole number"):
            toolkit.check(spec, "t", {"n": wrong})


def test_without_the_graph_package_the_environment_says_what_to_install(monkeypatch, capsys):
    def missing():
        raise graph_tools.Unavailable("The graph tools need rdflib and pySHACL (No module named 'rdflib'). Install them with: pip install -r graph/requirements.txt")
    monkeypatch.setattr(graph_tools, "_package", missing)
    with pytest.raises(graph_tools.Unavailable, match="pip install -r graph/requirements.txt"):
        Episode(tasks.task(8, "tablets"), graph=True)
    assert Episode(tasks.task(8, "tablets")).call("process_limits", {})["rows"], "the plain environment needs nothing installed"
    assert cli.main(["brief", "--plant", "tablets", "--graph"]) == 2 and "Stopped: The graph tools need rdflib and pySHACL" in capsys.readouterr().err


def test_the_commands_take_the_graph(tmp_path, capsys):
    assert cli.main(["brief", "--plant", "tablets", "--task", "8", "--graph"]) == 0
    out = capsys.readouterr().out
    assert "The plant graph" in out and "graph_ask(question, batch, parameter, step, hours)" in out and out.rstrip().splitlines()[-1].startswith("  submit_report(")
    assert cli.main(["run", "--plant", "tablets", "--agent", "graph_solver", "--tasks", "8"]) == 2
    assert "Stopped: graph_solver works with the plant graph: add --graph" in capsys.readouterr().err
    assert cli.main(["run", "--plant", "tablets", "--agent", "graph_solver,scripted", "--tasks", "8", "--graph", "--out", str(tmp_path)]) == 0
    assert "graph_solver" in capsys.readouterr().out
    saved = json.loads((tmp_path / "graph_solver+graph" / "tablets-0008.json").read_text(encoding="utf-8"))
    assert saved["graph"] is True and [s["tool"] for s in saved["steps"]] == ["graph_check", "equipment_log", "submit_report"] and saved["score"]["total"] == 100
    assert (tmp_path / "scripted+graph" / "tablets-0008.json").exists()


def test_the_graph_command_sets_a_solver_and_a_guesser_side_by_side(capsys):
    assert cli.main(["graph", "--plant", "tablets", "--tasks", "0-1"]) == 0            # a laboratory error, and worn punches
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == ["agent", "tools", "tasks", "mean", "solved", "calls", "characters", "read"]
    rows = {line.split()[0]: line.split()[1:] for line in lines[1:5]}
    assert rows["scripted"][:5] == ["plain", "2", "100", "2/2", "3.5"] and rows["graph_solver"][:6] == ["with", "graph", "2", "100", "2/2", "2.5"]
    assert rows["shortcut"][:4] == ["plain", "2", "40", "0/2"] and rows["hold_flagged"][:5] == ["with", "graph", "2", "60", "1/2"]
    read = {name: int(row[-1].replace(",", "")) for name, row in rows.items()}
    assert read["graph_solver"] * 5 < read["scripted"]
    assert lines[6].startswith("mean by fault") and lines[8].split()[0] == "graph_solver"
