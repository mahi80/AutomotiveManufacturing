"""The plant graph as two more tools: what an agent is told, what the tools answer, and what the built-in agents do with them."""
import json
import re

import pytest

pytest.importorskip("rdflib", reason="the graph tools need graph/requirements.txt")
pytest.importorskip("pyshacl", reason="the graph tools need graph/requirements.txt")

from assay_env import agents, cli, graph_tools, plants, tasks, toolkit, verify       # noqa: E402
from assay_env.episode import Episode                                         # noqa: E402
from conftest import text                                                     # noqa: E402

FIRST = {plant: tasks.one_of_each(plant) for plant in plants.NAMES}      # one task for each fault, level 1
BOUGHT_IN = {"wrong_steel_grade", "api_out_of_specification"}            # the faults that are a rule broken on what was bought in, not on a lot of the plant's own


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
    assert (ep.calls, ep.pulls, ep.tests) == (1, 1, 0) and ep.sources == {"notification", "granulation", "qc", "drying"}
    kneading = next(r for r in out["rows"] if r.get("parameter") == "granulation.kneading_s")
    assert kneading == {"rule": "A recorded number is inside its parameter's limits", "severity": "Violation", "step": "Wet granulation", "parameter": "granulation.kneading_s",
                        "what": "Kneading time: 343 to 414 s, limit 180 to 240", "batches": ["B-0353 to B-0363"], "count": 11, "source": "granulation"}
    aside = next(r for r in out["rows"] if r.get("parameter") == "drying.inlet_c")          # the excursion that has nothing to do with the fault
    assert aside["batches"] == ["B-0357 to B-0366"] and aside["source"] == "drying" and aside["what"] == "Inlet air temperature: 66 to 68 Cel, limit 55 to 65"
    assert aside["rule"] == kneading["rule"], "it breaks the same kind of rule as the fault does"
    own = ep.call("graph_check", {"batch": "B-0360"})["rows"]
    assert [r["batch"] for r in own] == ["B-0360"] * 4 and {r["source"] for r in own} == {"granulation", "qc", "drying"} and not any("record" in r for r in own)
    assert len(text(out)) < 1200 < 3000 < len(text(Episode(tasks.task(8, "tablets")).call("station_records", {"station": "granulation", "first": "B-0340", "last": "B-0369"})))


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


def test_a_fault_that_breaks_no_rule_leaves_only_the_excursion():
    ep = with_graph(0, "fasteners")                    # a seam in the wire breaks no rule
    named, truth = ep.brief["complaint"]["lot"], ep.truth()
    (row,) = ep.call("graph_check", {})["rows"]
    assert row["parameter"] == "plating.coating_um" and row["source"] == "plating" and row["lots"] == ["L-0435 to L-0440"] and row["count"] == len(truth["unrelated"]["lots"])
    assert row["what"] == "Coating thickness: 12.1 to 12.5 um, limit 8 to 12"
    (own,) = ep.call("graph_check", {"lot": named})["rows"]
    assert own["lot"] == named == "L-0440" and own["parameter"] == "plating.coating_um"
    sound = ep.brief["lots"]["first"]
    assert ep.call("graph_check", {"lot": sound}) == {"rows": [], "note": "No record of this lot breaks a rule."}
    assert ep.call("graph_ask", {"question": "same_conditions", "lot": named}) == {"rows": [], "note": "Nothing found."}


def test_a_plant_where_nothing_breaks_a_rule_says_so(monkeypatch):
    class Clean:
        check = staticmethod(lambda lot=None: [])
    monkeypatch.setattr(graph_tools, "desk", lambda task: Clean)
    assert with_graph(0, "fasteners").call("graph_check", {}) == {"rows": [], "note": "No record breaks a rule."}


def test_where_a_finding_stands_in_the_answer_says_nothing_about_it():
    """The excursion is neither always the first finding the lot in the brief shares nor always the last."""
    places = set()
    for plant in plants.NAMES:
        kit = plants.get(plant)
        for task in FIRST[plant][1:5]:
            ep = Episode(task, graph=True)
            aside = "{source}.{value}".format(**ep.truth()["unrelated"])
            rows = ep.call("graph_check", {})["rows"]
            shared = [r.get("parameter", r["rule"]) for r in rows if ep.brief["complaint"]["lot"] in agents.flagged([r], kit.UNIT[1], kit.W) and r["count"] > 1]
            assert aside in shared and aside in kit.UNRELATED and len(shared) >= 2
            places.add("first" if shared[0] == aside else "last" if shared[-1] == aside else "between")
    assert {"first", "last"} <= places


def test_the_plain_agents_score_the_same_with_the_graph_on_offer():
    for plant in plants.NAMES:
        for task in FIRST[plant][:4]:
            for name in ("scripted", "shortcut", "hold_everything"):
                assert agents.play(name, Episode(task)) == agents.play(name, Episode(task, graph=True)), (task.id, name)


GUESSERS = [name for name in agents.WITH_GRAPH if name != "graph_solver"]


@pytest.fixture(scope="module")
def first_block():
    """The graph agents on one task for each of the 22 faults, played once: {fault: (the solver's episode, its score, {guesser: its score})}."""
    played = {}
    for plant in plants.NAMES:
        for task in FIRST[plant]:
            ep = Episode(task, graph=True)
            played[task.fault] = (ep, agents.play("graph_solver", ep), {name: agents.play(name, Episode(task, graph=True)) for name in GUESSERS})
    return played


def test_one_solver_works_both_plants_wherever_a_rule_is_broken(first_block):
    """The same function, no list of where to look. It stops only where no rule is broken: a seam in the wire."""
    assert len(first_block) == 22
    for fault, (ep, score, _) in first_block.items():
        if fault == "wire_seam":
            assert score["total"] == 0 and ep.report["evidence"] == [] and ep.calls == 2
        else:
            assert score["total"] == 100 and score["solved"] and ep.steps[0]["tool"] == "graph_check", (fault, score)
            assert set(ep.kit.W.EVIDENCE[fault][0]) <= set(ep.report["evidence"])
            assert ep.calls <= (6 if fault in BOUGHT_IN else 3), "the check, what explains it, the report"


def test_a_rule_broken_on_what_was_bought_in_is_followed_to_the_lots_made_from_it(first_block):
    """The finding names coils or a drug substance lot, and no lot of the plant's own. The solver asks the graph where each was used."""
    for fault, bought, source in (("wrong_steel_grade", "C-", "incoming"), ("api_out_of_specification", "API-", "materials")):
        ep, score, guesses = first_block[fault]
        kit, truth = ep.kit, ep.truth()
        found = [row for row in ep.steps[0]["result"]["rows"] if row.get("parameter") in kit.RECEIVED]
        assert found and all(row["source"] == source and run.startswith(bought) for row in found for run in row[kit.UNIT[1]])
        assert not agents.flagged(found, kit.UNIT[1], kit.W), "so holding what the graph flags holds none of the fault's lots"
        asked = [step for step in ep.steps if step["tool"] == "graph_ask"]
        assert asked and all(step["args"]["question"] == "where_used" and step["args"][kit.UNIT[0]].startswith(bought) for step in asked)
        made = agents.flagged([row for step in asked for row in step["result"]["rows"]], kit.UNIT[1], kit.W)
        assert made == set(truth["affected"]) == set(ep.report["hold_lots"]) and ep.pulls <= 5
        assert all(guess["total"] == 0 and len(guess["missed"]) >= 5 for guess in guesses.values()), "and every guesser misses lots of the fault's: it holds at most those the excursion happens to share"
    assert agents.each(["L-0354 to L-0356", "C-212", "API-0465 to API-0466"]) == ["L-0354", "L-0355", "L-0356", "C-212", "API-0465", "API-0466"]


def test_the_solvers_table_is_the_reference_solvers_checks_by_value():
    for plant in plants.NAMES:
        kit = plants.get(plant)
        assert {cause for cause, _ in (kit.FINDINGS | kit.RECEIVED).values()} == set(kit.W.FAULTS) - kit.NO_RULE and not set(kit.FINDINGS) & set(kit.RECEIVED)
        assert {cause for cause, _ in kit.RECEIVED.values()} == BOUGHT_IN & set(kit.W.FAULTS)
        assert all(station in kit.W.STATIONS and set(logs) <= set(kit.LOGS) for (station, _), (_, logs) in ((key.split("."), hit) for key, hit in kit.FINDINGS.items()))
        assert all({kit.GRAPH["received"], *cite} == kit.W.EVIDENCE[cause][0] for cause, cite in kit.RECEIVED.values()), "the finding's own record and the one cited with it are what the report must cite"
        named = {v for value in kit.GRAPH.values() for v in (value.values() if isinstance(value, dict) else [value])}
        assert named <= set(kit.W.SOURCES) and graph_tools.source(kit, "step", kit.W.STATIONS[0]) == kit.W.STATIONS[0]
        assert graph_tools.source(kit, "step", "dispatch") is None and graph_tools.source(kit, "other", None) is None


def test_a_guesser_gets_no_hold_from_the_graph_without_reading_it(first_block):
    """The guessers are shortcut with one more call: the same guess from the wording, and the graph asked which lots to hold.

    When the fault was the only thing in a plant that broke a rule, holding what the graph flagged was the right hold, and the
    guess became a full solution wherever the likeliest cause was the true one. Now the lot in the brief breaks two rules and
    one has nothing to do with the fault, so a guesser that does not read which is which holds sound lots and solves nothing.
    The same goes for limit_sweep, which does without the graph what hold_flagged does with it.
    """
    assert GUESSERS == ["hold_flagged", "hold_shared", "hold_one", "hold_central", "hold_informed"] and agents.BLIND == ("hold_flagged", "hold_shared")
    for fault, (ep, _, guesses) in first_block.items():
        for name in agents.BLIND:
            assert not guesses[name]["solved"] and len(guesses[name]["needless"]) > verify.SPARE, (fault, name, guesses[name])
        for name in agents.GUESSERS:
            assert not agents.play(name, Episode(ep.task))["solved"], (fault, name)


def test_what_is_left_to_a_guesser_is_the_guess(first_block):
    """Told which values can never be the fault, a guesser is back where it was: right wherever the likeliest cause is the true one and a rule is broken.

    The gate cannot close that, because nothing is left to tell it from the work except the cause it names, and that is right.
    Picking one of the findings blindly is right only some of the time, and never where the informed guesser is wrong.
    """
    informed = {fault for fault, (_, _, guesses) in first_block.items() if guesses["hold_informed"]["solved"]}
    likeliest = {cause for plant in plants.NAMES for cause in plants.get(plant).PRIOR.values()}
    assert informed == likeliest - {"wire_seam"} == {"bake_delay", "thread_die_worn", "bath_drift", "over_lubrication", "balance_drift", "worn_punches"}
    for fault, (_, _, guesses) in first_block.items():         # a wrong guess still earns the hold, where the graph names the fault's lots
        assert guesses["hold_informed"]["total"] == (100 if fault in informed else 80 if fault == "wire_seam" else 0 if fault in BOUGHT_IN else 20), (fault, guesses["hold_informed"])
    added = {fault for plant in plants.NAMES for fault in plants.get(plant).W.ADDED}
    assert len(added) == 7 and not added & likeliest, "an added cause is never the likeliest one, so no guesser solves a task that has it"
    picked = {name: {fault for fault, (_, _, guesses) in first_block.items() if guesses[name]["solved"]} for name in ("hold_one", "hold_central")}
    assert picked["hold_one"] < informed and picked["hold_central"] < informed and picked["hold_one"] | picked["hold_central"], "one finding picked blindly, or by the shape of its run"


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


def test_the_graph_command_sets_solvers_and_guessers_side_by_side(capsys):
    assert cli.main(["graph", "--plant", "tablets", "--tasks", "0-1"]) == 0            # a laboratory error, and worn punches
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == ["agent", "tools", "tasks", "mean", "solved", "calls", "characters", "read"]
    rows = {line.split()[0]: line.split()[1:] for line in lines[1:11]}
    assert list(rows) == ["scripted", "graph_solver", "shortcut", "recall_all", "limit_sweep", "hold_flagged", "hold_shared", "hold_one", "hold_central", "hold_informed"]
    assert rows["scripted"][:5] == ["plain", "2", "100", "2/2", "3.5"] and rows["graph_solver"][:6] == ["with", "graph", "2", "100", "2/2", "2.5"]
    assert rows["shortcut"][:4] == rows["recall_all"][:4] == ["plain", "2", "40", "0/2"] and rows["limit_sweep"][:5] == ["plain", "2", "56.5", "0/2", "9"]
    assert rows["hold_flagged"][:5] == rows["hold_shared"][:5] == ["with", "graph", "2", "57", "0/2"] and rows["hold_informed"][:5] == ["with", "graph", "2", "60", "1/2"]
    read = {name: int(row[-1].replace(",", "")) for name, row in rows.items()}
    assert read["graph_solver"] * 5 < read["scripted"] < read["limit_sweep"], "the sweep reads every station to hold what one graph call lists"
    assert lines[12].startswith("mean by fault") and lines[14].split()[0] == "graph_solver"
    assert lines[-2] == "Gate with the graph passed."


def test_the_gate_with_the_graph_names_what_fails(capsys, monkeypatch):
    assert cli.main(["gate", "--plant", "tablets", "--tasks", "0-7", "--graph"]) == 0     # one task for each fault
    out = capsys.readouterr().out
    assert "Gate passed." in out and "Gate with the graph passed." in out and "scripted       plain" not in out
    shown = {line.split()[0]: line.split()[4:6] for line in out.splitlines() if " with graph " in line}
    assert shown == {"graph_solver": ["100", "8/8"], "hold_flagged": ["46.8", "0/8"], "hold_shared": ["46.8", "0/8"], "hold_one": ["42.9", "2/8"],
                     "hold_central": ["38.5", "0/8"], "hold_informed": ["50", "3/8"]}
    monkeypatch.setattr(verify, "SPARE", 10 ** 6)                                      # as the scorer was: the guessers' wide hold counts as solved
    assert cli.main(["graph", "--plant", "tablets", "--tasks", "0-1"]) == 1
    out = capsys.readouterr().out
    assert "Gate with the graph failed:" in out and "hold_flagged: solves no task" in out and "hold_shared: solves no task" in out
    monkeypatch.undo()
    monkeypatch.setitem(agents.WITH_GRAPH, "graph_solver", agents.shortcut)             # as if the graph no longer showed the fault
    failed = cli.graph_gate(tasks.pick("0-1", "tablets"), cli.side_by_side(tasks.pick("0-1", "tablets")))
    assert failed == ["graph_solver: solves every task whose fault breaks one of the plant's rules"]
