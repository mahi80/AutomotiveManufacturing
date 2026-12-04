"""The graph as tools for an agent: small answers, lots as runs, and every row naming the record it rests on."""
import json
from datetime import timedelta

import pytest
from rdflib import URIRef

from assay_env import tasks
from assay_env.episode import Episode

from assay_graph import PLANT as P, ask, check, model, tools
from assay_graph.model import number
from conftest import T0, TINY, tiny_records
from test_gate import n, swap


def test_lots_are_given_as_runs_of_neighbours():
    assert tools.runs(["L-0003", "L-0001", "L-0002", "L-0007", "L-0001"]) == ["L-0001 to L-0003", "L-0007"]
    assert tools.runs(["C-13", "L-0009", "C-12", "L-0010", "odd"]) == ["C-12 to C-13", "L-0009 to L-0010", "odd"]
    assert tools.runs([]) == [] and tools.runs(["B-0360"]) == ["B-0360"]


def test_every_kind_of_record_is_told_apart(tiny):
    kinds = {"observation_W-1.make.temp_c": ("step", "make"), "response_W-2.test": ("step", "test"), "observation_M-1.20260105T1000.temp_c": ("sample", "M-1"),
             "observation_R-1.certificate": ("received", "rod"), "asset_G-1": ("instrument", "G-1"), "asset_DIE-1": ("tool", "DIE-1"),
             "lot_W-1": ("lot", "widget"), "equipment_M-1": ("equipment", "M-1"), "extract_tiny-1": ("other", None)}
    for local, expected in kinds.items():
        assert tools.record(tiny, URIRef(n(local))) == expected, local
    assert {tools.record(tiny, e) for e in tiny.subjects(P.eventKind, None)} == {("event", "Planned work"), ("event", "Tool change")}
    assert {tools.record(tiny, r) for r in tiny.subjects(P.rejectedAt, None)} == {("rejects", "make")}


def test_a_rule_broken_the_same_way_on_several_lots_is_one_row(tiny):
    records = tiny_records()
    for lot, temperature in zip(records.lots[1:], (230, 231.5)):
        lot.steps["make"].values["temp_c"] = temperature
    desk = tools.Desk(model.graph(TINY, records))
    (row,) = desk.check()
    assert row == {"rule": "A recorded number is inside its parameter's limits", "severity": "Violation", "step": "Making", "parameter": "make.temp_c",
                   "what": "Temperature: 230 to 231.5 Cel, limit 180 to 220", "lots": ["W-1 to W-2"], "count": 2, "record": ("step", "make")}
    (own,) = desk.check("W-2")
    assert own["what"] == "Temperature: 231.5 Cel, limit 180 to 220" and own["lot"] == "W-2" and "lots" not in own
    assert desk.check("R-1") == [] and tools.Desk(model.graph(TINY, tiny_records())).check() == []


def test_a_late_step_says_how_long_it_waited(tiny):
    swap(tiny, n("response_W-1.test"), P.startedAt, T0 + timedelta(hours=3, minutes=30))       # W-1 was made at T0 + 1 h
    (found,) = check.rules(tiny)
    assert found.detail == "Testing started 2.5 h after Making ended, limit 2 h" and found.node == str(n("response_W-1.test"))
    (row,) = tools.Desk(tiny).check()
    assert row["what"] == found.detail and row["lots"] == ["W-1"] and row["record"] == ("step", "test") and "parameter" not in row


def test_findings_that_are_not_about_a_lot_keep_their_own_rows(tiny):
    swap(tiny, n("observation_M-1.20260105T1000.temp_c"), P.value, number(240))
    swap(tiny, n("asset_G-1"), P.asFound, "Out of tolerance. Adjusted")
    rows = tools.Desk(tiny).check()
    assert [(r["severity"], r["record"]) for r in rows] == [("Violation", ("sample", "M-1")), ("Warning", ("instrument", "G-1"))]
    assert rows[0]["what"] == "Temperature: 240 Cel, limit 180 to 220" and rows[0]["step"] == "Machine M-1" and "lots" not in rows[0]


def test_the_grouped_answer_covers_every_finding(extracts):
    for extract in extracts.values():
        rows = extract.desk.check()
        on_lots = sum(r["count"] for r in rows if "lots" in r)
        assert on_lots == len({(f.shape, f.lot, tools.record(extract.graph, URIRef(f.node)), extract.graph.value(URIRef(f.node), P.ofParameter)) for f in extract.rules if f.lot})
        assert len([r for r in rows if "lots" not in r]) == len([f for f in extract.rules if not f.lot])
        assert all(r["severity"] in ("Violation", "Warning") and r["rule"] and r["what"] and r["record"] for r in rows)


def test_the_rule_check_of_a_tablet_task_is_four_rows(tablets):
    truth = Episode(tasks.task(8, "tablets"))._scn["truth"]
    rows = tablets.desk.check()
    by_value = {r["parameter"]: r for r in rows}
    assert len(rows) == 4 == len(by_value) and len(json.dumps(rows)) < 1300
    kneading = by_value["granulation.kneading_s"]
    assert kneading["lots"] == [f"{truth['affected'][0]} to {truth['affected'][-1]}"] and kneading["count"] == len(truth["affected"]) == 11
    assert kneading["what"] == "Kneading time: 343 to 414 s, limit 180 to 240" and kneading["record"] == ("step", "granulation")
    aside = by_value["drying.inlet_c"]                                     # the excursion every run has: its lots cross the fault's
    assert aside["lots"] == [f"{truth['unrelated']['lots'][0]} to {truth['unrelated']['lots'][-1]}"] == ["B-0357 to B-0366"] and aside["record"] == ("step", "drying")
    assert aside["what"] == "Inlet air temperature: 66 to 68 Cel, limit 55 to 65" and aside["rule"] == kneading["rule"]
    assert sorted(r["parameter"] for r in tablets.desk.check("B-0360")) == ["drying.inlet_c", "granulation.kneading_s", "qc.dissolution_pct", "qc.result"]


def test_the_rule_check_of_a_fastener_task_names_the_log_entries(fasteners):
    rows = fasteners.desk.check()
    on_lots, rest = rows[:3], rows[3:]                                     # findings on lots come first
    assert sorted(r["parameter"] for r in on_lots) == ["plating.coating_um", "rolling.die_life_pct", "rolling.pitch_dia_mm"] and all("lots" in r for r in on_lots)
    assert sorted(r["record"] for r in rest) == [("event", "Tool change"), ("instrument", "TG-2")] and not any("lots" in r for r in rest)
    pitch = next(r for r in rows if r.get("parameter") == "rolling.pitch_dia_mm")
    assert pitch["lots"] == ["L-0410 to L-0418"] and pitch["record"] == ("step", "rolling")
    assert "108 against a limit of 90 %" in next(r for r in rest if r["record"] == ("event", "Tool change"))["what"]


def test_where_a_finding_stands_in_the_answer_says_nothing_about_it():
    """Two rules broken on the same lots. Which of the two comes first changes from extract to extract and follows nothing in the records."""
    first = []
    for k in range(12):
        records = tiny_records()
        records.name = f"tiny-{k}"
        for lot in records.lots[1:]:
            lot.steps["make"].values.update(temp_c=230, check="Not done")
        graph = model.graph(TINY, records)
        rows, again = tools.Desk(graph).check(), tools.Desk(graph).check()
        assert rows == again and sorted(r["parameter"] for r in rows) == ["make.check", "make.temp_c"]
        own = tools.Desk(graph).check("W-1")
        assert sorted(r["parameter"] for r in own) == ["make.check", "make.temp_c"]
        first.append((rows[0]["parameter"], own[0]["parameter"]))
    assert 3 <= sum(a == "make.check" for a, _ in first) <= 9 and 3 <= sum(b == "make.check" for _, b in first) <= 9


QUESTIONS = {"tablets": {"parameter": "granulation.kneading_s", "step": "compression"}, "fasteners": {"parameter": "rolling.pitch_dia_mm", "step": "rolling"},
             "moulding": {"parameter": "camera.rejects_pct", "step": "camera"}}
# Where nothing is the right answer: see test_ask.py.
NOTHING = {("fasteners", "same_conditions"), ("moulding", "same_conditions"), ("moulding", "events_near"), ("tablets", "same_tool_run"), ("moulding", "same_tool_run")}


def test_every_question_gives_rows_an_agent_can_read(extracts):
    assert set(tools.QUESTIONS) == set(ask.names())
    for extract in extracts.values():
        lot = extract.records.notice.lot
        for question, needs in tools.QUESTIONS.items():
            given = {need: lot if need == "lot" else QUESTIONS[extract.plant][need] for need in needs}
            if question == "where_used":
                given["lot"] = extract.desk.ask("inputs", lot=lot)[0]["input"]
            rows = extract.desk.ask(question, **given)
            assert bool(rows) != ((extract.plant, question) in NOTHING), (extract.plant, question)
            assert all(isinstance(r["record"], tuple) and len(r["record"]) == 2 for r in rows)
            assert len(rows) <= tools.WINDOW and len(json.dumps(rows, default=str)) < 8000, (extract.plant, question, len(rows))


def test_containment_answers_are_one_row_with_the_lots_as_runs(tablets, fasteners):
    truth = Episode(tasks.task(8, "tablets"))._scn["truth"]
    (row,) = tablets.desk.ask("same_conditions", lot="B-0360")
    assert row["lots"] == ["B-0353 to B-0363"] and row["count"] == 11 and row["sent_out"] == len(truth["at_customer"]) == 2
    assert row["status"] == {"Distributed": 2, "Released, in warehouse": 5, "On hold: out of specification": 1, "Under test": 3}
    assert row["record"] == ("event", "Breakdown") and row["what"].startswith("Timer card fault")
    heading, rolling = fasteners.desk.ask("same_tool_run", lot="L-0417")
    assert rolling["lots"] == ["L-0354 to L-0418"] and rolling["usageAtChange"] == 108 and rolling["record"] == ("event", "Tool change") and heading["count"] == 34
    (gauge,) = fasteners.desk.ask("same_asset", lot="L-0417")
    assert gauge["asset"] == "TG-2" and gauge["count"] == 175 and gauge["record"] == ("lot", None)
    coils, bolts = fasteners.desk.ask("where_used", lot="H-7729")
    assert bolts["count"] == 60 and "L-0414 to L-0419" in bolts["lots"] and coils["count"] == 10


def test_a_question_about_one_value_shows_the_lots_around_the_one_asked_about(fasteners, tablets):
    rows = fasteners.desk.ask("trend", lot="L-0417", parameter="rolling.pitch_dia_mm")
    assert [r["lot"] for r in rows] == [f"L-{i:04d}" for i in range(397, 437)] and [r["lot"] for r in rows if r["outside"]] == [f"L-{i:04d}" for i in range(410, 419)]
    assert {r["record"] for r in rows} == {("step", "rolling")}
    first = fasteners.desk.ask("trend", lot="L-0330", parameter="rolling.pitch_dia_mm")
    last = fasteners.desk.ask("trend", lot="L-0520", parameter="rolling.pitch_dia_mm")
    assert first[0]["lot"] == "L-0330" and len(first) == len(last) == 40 and last[-1]["lot"] > "L-0500"
    rejected = tablets.desk.ask("rejects", lot="B-0360", step="compression")
    assert len(rejected) == 40 and rejected[-1]["lot"] == "B-0367" and set(rejected[0]["rejected"]) == {"Black spot", "Capping", "Sticking or picking", "Weight out of limit"}
    assert {r["record"] for r in rejected} == {("rejects", "compression")}


def test_trace_and_events_name_the_step_and_the_log(tablets):
    rows = tablets.desk.ask("trace", lot="B-0360")
    assert [r["parameter"] for r in rows if r.get("outside")] == ["Kneading time", "Inlet air temperature", "Dissolved at 30 minutes", "Result"]
    assert {r["record"] for r in rows} == {("step", s) for s in ("dispensing", "granulation", "drying", "blending", "compression", "coating", "qc")}
    assert "sequence" not in rows[0] and "stepId" not in rows[0]
    (event,) = tablets.desk.ask("events_near", lot="B-0360")
    assert event["record"] == ("event", "Breakdown") and event["open"] is True
    assert tablets.desk.ask("events_near", lot="B-0352", hours=0) == [] and len(tablets.desk.ask("events_near", lot="B-0352", hours=24 * 30)) >= 1


@pytest.mark.parametrize("given, message", [
    ({"question": "why"}, "Unknown question 'why'. The questions are: trace, inputs, where_used"),
    ({"question": "trace"}, "trace needs: lot. Missing: lot."),
    ({"question": "trend", "lot": "B-0360"}, "trend needs: parameter, lot. Missing: parameter."),
    ({"question": "trace", "lot": "B-9999"}, "There is no lot B-9999 in the records."),
    ({"question": "trend", "lot": "B-0360", "parameter": "qc.colour"}, "No numbers are recorded for 'qc.colour'. Values are named step.value, such as blending.blend_min"),
    ({"question": "rejects", "lot": "B-0360", "step": "drying"}, "No rejects are recorded at 'drying'. Rejects are counted at: coating, compression, packing."),
    ({"question": "events_near", "lot": "B-0360", "hours": -1}, "Give hours between 0 and 720."),
])
def test_a_question_that_cannot_be_answered_says_why(tablets, given, message):
    with pytest.raises(ValueError) as refused:
        tablets.desk.ask(**given)
    assert str(refused.value).startswith(message)
    with pytest.raises(ValueError, match="There is no lot B-9999"):
        tablets.desk.check("B-9999")
