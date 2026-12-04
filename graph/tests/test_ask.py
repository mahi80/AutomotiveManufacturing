"""The questions in queries/: each runs on every plant, and on known tasks gives the known answer."""
from datetime import timedelta

from assay_env import tasks
from assay_env.episode import Episode

from assay_graph import ask


# Where nothing is the right answer. No breakdown or planned work was open while the fastener and moulding lots ran,
# and the tablet and moulding records name the tool on each lot, which makes same_asset the question for them.
NOTHING = {("fasteners", "same_conditions"), ("moulding", "same_conditions"), ("moulding", "events_near"), ("tablets", "same_tool_run"), ("moulding", "same_tool_run")}


def test_every_question_runs_on_every_plant(extracts):
    given = {"trace": "lotId", "inputs": "lotId", "events_near": "lotId", "same_conditions": "lotId", "same_asset": "lotId", "same_tool_run": "lotId"}
    for extract in extracts.values():
        lot = extract.records.notice.lot
        for name in ask.names():
            args = {given[name]: lot} if name in given else {}
            if name == "events_near":
                args["window"] = timedelta(hours=12)
            if name == "where_used":
                args["inputId"] = ask.ask(extract.graph, "inputs", lotId=lot)[0]["input"]
            if name == "trend":
                args["parameterId"] = {"tablets": "granulation.kneading_s", "fasteners": "rolling.pitch_dia_mm", "moulding": "camera.rejects_pct"}[extract.plant]
            if name == "rejects":
                args["stepId"] = {"tablets": "compression", "fasteners": "rolling", "moulding": "camera"}[extract.plant]
            assert bool(ask.ask(extract.graph, name, **args)) != ((extract.plant, name) in NOTHING), (extract.plant, name)


def test_one_question_gives_the_containment_list(tablets):
    """Batches granulated while the timer card fault was open are the batches the fault touched."""
    truth = Episode(tasks.task(8, "tablets"))._scn["truth"]
    rows = ask.ask(tablets.graph, "same_conditions", lotId=tablets.records.notice.lot)
    assert [r["lot"] for r in rows] == truth["affected"] and {r["step"] for r in rows} == {"Wet granulation"}
    assert sorted(r["lot"] for r in rows if r.get("sentTo")) == truth["at_customer"]
    where = [r["status"] for r in rows]
    assert (where.count("Distributed"), where.count("Released, in warehouse"), where.count("Under test")) == (2, 5, 3)


def test_the_trace_walks_the_steps_in_order_and_marks_what_is_outside(tablets):
    rows = ask.ask(tablets.graph, "trace", lotId="B-0360")
    steps = list(dict.fromkeys(r["step"] for r in rows))
    assert steps == ["Dispensing", "Wet granulation", "Fluid bed drying", "Blending and lubrication", "Compression", "Film coating", "Release testing"]
    assert sorted(r["parameter"] for r in rows if r["outside"]) == ["Dissolved at 30 minutes", "Inlet air temperature", "Kneading time", "Result"]
    kneading = next(r for r in rows if r["parameter"] == "Kneading time")
    assert (kneading["value"], kneading["unit"], kneading["low"], kneading["high"], kneading["equipment"]) == (343, "s", 180, 240, "Granulator RMG-1")


def test_events_near_finds_the_breakdown(tablets):
    (row,) = ask.ask(tablets.graph, "events_near", lotId="B-0360", window=timedelta(hours=12))
    assert row["kind"] == "Breakdown" and row["equipment"] == "Granulator RMG-1" and row["open"] and row["what"].startswith("Timer card fault")
    assert row["from"] < row["stepAt"] < row["to"]


def test_genealogy_runs_back_to_the_heat_and_forward_again(fasteners):
    g, lot = fasteners.graph, fasteners.records.notice.lot
    inputs = ask.ask(g, "inputs", lotId=lot)
    assert [r["material"].split(",")[0] for r in inputs] == ["Steel heat", "Wire coil"] and inputs[1]["supplier"] == "Wire mill S-02"
    heat, coil = inputs[0]["input"], inputs[1]["input"]
    from_coil = {r["lot"] for r in ask.ask(g, "where_used", inputId=coil)}
    from_heat = {r["lot"] for r in ask.ask(g, "where_used", inputId=heat)}
    assert lot in from_coil < from_heat and coil in from_heat and len(from_coil) < 20 < len(from_heat)


def test_the_same_gauge_measured_every_inspected_lot(fasteners):
    rows = ask.ask(fasteners.graph, "same_asset", lotId=fasteners.records.notice.lot)
    assert {r["asset"] for r in rows} == {"TG-2"} and {r["step"] for r in rows} == {"Final inspection"} and len(rows) > 150


def test_the_die_run_is_the_containment_list_for_a_worn_die(fasteners):
    """The fastener records do not name the die on each lot. The lots rolled between two die changes are found from the tooling log."""
    truth = Episode(tasks.task(3, "fasteners"))._scn["truth"]
    rows = ask.ask(fasteners.graph, "same_tool_run", lotId=fasteners.records.notice.lot)
    assert {r["tool"] for r in rows} == {"heading-die", "rolling-dies"}
    rolling = [r for r in rows if r["tool"] == "rolling-dies"]
    lots = [r["lot"] for r in rolling]
    assert lots == [f"L-{n:04d}" for n in range(354, 419)] and lots[-9:] == truth["affected"] and set(truth["tolerated"]) < set(lots)
    assert {(r["usageAtChange"], r["step"]) for r in rolling} == {(108, "Thread rolling")}                    # the change that ended the run came at 108% of the dies' life
    heading = [r for r in rows if r["tool"] == "heading-die"]
    assert (heading[0]["lot"], heading[-1]["lot"], heading[0]["usageAtChange"]) == ("L-0410", "L-0443", 85)


def test_the_trend_shows_rejects_climbing_as_the_vents_block(moulding):
    rows = ask.ask(moulding.graph, "trend", parameterId="camera.rejects_pct")
    values = [r["value"] for r in rows]
    assert len(rows) == 42 and rows[0]["high"] == 3 and "low" not in rows[0] and max(values) > 10 > 3 > values[0]
    assert [r["at"] for r in rows] == sorted(r["at"] for r in rows)
    cavity = {n: sum(r["value"] for r in ask.ask(moulding.graph, "trend", parameterId=f"camera.cavity_{n}")) for n in (1, 2, 3, 4)}
    assert min(cavity[3], cavity[4]) > max(cavity[1], cavity[2])                               # the blocked vents are on cavities 3 and 4


def test_the_hierarchy_has_five_levels(extracts):
    for extract in extracts.values():
        rows = ask.ask(extract.graph, "hierarchy")
        depth = {r["id"]: r["depth"] for r in rows}
        assert depth["enterprise"] == 1 and depth["site"] == 2 and set(depth.values()) == {1, 2, 3, 4, 5}
        assert len(rows) == len(extract.description.equipment) + 2
        assert all(r["level"] in ("Unit", "WorkCell", "WorkUnit", "StorageUnit") for r in rows if r["depth"] == 5)
