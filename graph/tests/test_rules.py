"""The plant's rules as shapes: each fires on the record that breaks it, and on real tasks they find what the simulator planted."""
from datetime import timedelta

import pytest
from rdflib import URIRef

from assay_env import tasks
from assay_env.episode import Episode
from sim import moulding as moulding_sim

from dataclasses import replace

from assay_graph import PLANT as P, build, check, model, tools
from assay_graph.model import Lot, Material, Parameter
from assay_graph.model import limits_page, number
from assay_graph.reading import ask, episode, ranges
from conftest import T0, TINY, tiny_records
from test_gate import drop, n, put, swap

TEMP_1, CHECK_1, STRENGTH_1 = (URIRef(n(f"observation_W-1.{x}")) for x in ("make.temp_c", "make.check", "test.strength_n"))
TEST_1, MADE_1 = T0 + timedelta(hours=2), T0 + timedelta(hours=1)          # when W-1's test starts in the tiny plant, and when its making ends


def test_a_sound_plant_breaks_no_rule(tiny):
    assert check.rules(tiny) == []


BREACH = {
    "a value above its upper limit": (lambda g: swap(g, TEMP_1, P.value, number(220.1)), {"WithinLimits"}),
    "a value below its lower limit": (lambda g: swap(g, TEMP_1, P.value, number(179.9)), {"WithinLimits"}),
    "a value below a limit that has no upper side": (lambda g: swap(g, STRENGTH_1, P.value, number(49)), {"WithinLimits"}),
    "a check with the wrong answer": (lambda g: swap(g, CHECK_1, P.text, "Not done"), {"ExpectedAnswer"}),
    "a check on a bought-in lot with the wrong answer": (lambda g: swap(g, n("observation_R-1.certificate"), P.text, "Missing"), {"ExpectedAnswer"}),
    "a tool changed after its usage limit": (lambda g: swap(g, n("event_002"), P.usageAtEvent, number(1000.5)), {"ToolLife"}),
    "an instrument past its calibration date": (lambda g: swap(g, n("asset_G-1"), P.calibrationDue, T0 + timedelta(days=1)), {"CalibrationInDate"}),
    "an instrument found out of tolerance": (lambda g: swap(g, n("asset_G-1"), P.asFound, "Read 4% high. Out of tolerance. Adjusted"), {"FoundInTolerance"}),
    "a step started later than its timing rule allows": (lambda g: swap(g, n("response_W-1.test"), P.startedAt, MADE_1 + timedelta(hours=2, minutes=1)), {"WaitBetweenSteps"}),
    "a change made without approval": (lambda g: put(g, n("event_001"), P.approved, False), {"ChangeApproved"}),
}

WITHIN = {
    "a value exactly on its upper limit": lambda g: swap(g, TEMP_1, P.value, number(220)),
    "a value exactly on its lower limit": lambda g: swap(g, STRENGTH_1, P.value, number(50)),
    "a tool changed exactly at its usage limit": lambda g: swap(g, n("event_002"), P.usageAtEvent, number(1000)),
    "a step started exactly when its timing rule runs out": lambda g: swap(g, n("response_W-1.test"), P.startedAt, MADE_1 + timedelta(hours=2)),
    "a change made with approval": lambda g: put(g, n("event_001"), P.approved, True),
    "an instrument with no record of how it was found": lambda g: drop(g, n("asset_G-1"), P.asFound),
    "a parameter with no limits": lambda g: (drop(g, n("parameter_make.temp_c"), P.lowerLimit), drop(g, n("parameter_make.temp_c"), P.upperLimit), swap(g, TEMP_1, P.value, number(999))),
}


@pytest.mark.parametrize("case", BREACH)
def test_a_rule_fires_on_the_record_that_breaks_it(tiny, case):
    break_it, expected = BREACH[case]
    break_it(tiny)
    found = check.rules(tiny)
    assert {f.shape for f in found} == expected and len(found) == 1, [f.line() for f in found]
    assert found[0].severity == ("Warning" if expected == {"FoundInTolerance"} else "Violation")


@pytest.mark.parametrize("case", WITHIN)
def test_a_rule_does_not_fire_on_the_limit_itself(tiny, case):
    WITHIN[case](tiny)
    assert check.rules(tiny) == []


def test_no_shape_holds_a_number(tiny):
    """Limits are data. Changing one in the graph changes what the same shapes report."""
    assert check.rules(tiny) == []
    swap(tiny, n("parameter_make.temp_c"), P.upperLimit, number(199))
    assert sorted(f.subject for f in check.rules(tiny)) == ["W-1.make.temp_c", "W-2.make.temp_c"]
    records = tiny_records()
    records.limits = {"make": {"temp_c": (150, 190)}}                       # a plant's own page of limits wins over the description
    assert [f.detail for f in check.rules(model.graph(TINY, records))] == ["Temperature: 200 Cel, limit 150 to 190"] * 2


def test_a_bought_in_lot_is_checked_against_the_specification_the_records_give():
    """What a lot of bought-in material must meet comes with the records, as a step's limits do. The same shape reports it."""
    plant = replace(TINY, materials=(*TINY.materials[:1], Material("rod", "Steel rod", (*TINY.materials[1].parameters, Parameter("carbon_pct", "Carbon", "%", "test")))))
    records = tiny_records()
    records.lots[0] = Lot("R-1", "rod", supplier="Supplier S", received=T0 - timedelta(days=1), values={"certificate": "Checked", "carbon_pct": 0.35})
    assert check.rules(model.graph(plant, records)) == [], "no specification given, nothing to break"
    records.received_to = {"rod": {"carbon_pct": (0.32, 0.39)}}
    assert check.rules(model.graph(plant, records)) == []
    records.received_to = {"rod": {"carbon_pct": (0.36, 0.39)}}
    g = model.graph(plant, records)
    (found,) = check.rules(g)
    assert (found.shape, found.lot, found.step, found.detail) == ("WithinLimits", "R-1", None, "Carbon: 0.35 %, limit 0.36 to 0.39")
    desk = tools.Desk(g, [found])
    (row,) = desk.check()
    assert row["lots"] == ["R-1"] and row["parameter"] == "rod.carbon_pct" and row["record"] == ("received", "rod")
    (made,) = desk.ask("where_used", lot="R-1")
    assert made["lots"] == ["W-1 to W-2"] and made["count"] == 2, "and the graph says which lots were made from it"


# ---------- real tasks ----------

def outside_limits(task) -> set:
    """Every station value outside its limits, worked out from the tools' rows without the graph."""
    ep = episode(task)
    page = ask(ep, "control_plan" if task.plant == "fasteners" else "process_limits")
    limits, _ = limits_page(page, "station" if task.plant == "fasteners" else "step")
    found = set()
    for first, last in ranges(ep):
        for step in ep.kit.W.STATIONS:
            for row in ask(ep, "station_records", station=step, first=first, last=last):
                for key, (low, high) in limits.get(step, {}).items():
                    value = row.get(key)
                    if value is not None and ((low is not None and value < low) or (high is not None and value > high)):
                        found.add(f"{row.get('lot') or row['batch']}.{step}.{key}")
    return found


def test_the_limit_rule_agrees_with_a_plain_check_of_the_tools_rows(tablets, fasteners):
    for extract in (tablets, fasteners):
        by_shape = {f.subject for f in extract.rules if f.shape == "WithinLimits"}
        die_life = {s for s in by_shape if s.endswith(".die_life_pct")}                    # this limit is in the control plan's words, not its limits table
        plain = outside_limits(tasks.task(extract.task, extract.plant))
        assert plain and by_shape - die_life == plain


def test_the_tablet_task_shows_the_kneading_fault(tablets):
    truth = Episode(tasks.task(8, "tablets"))._scn["truth"]
    kneading = [f for f in tablets.rules if f.subject.endswith(".granulation.kneading_s")]
    assert truth["cause"] == "over_granulation" and [f.lot for f in kneading] == truth["affected"] and len(kneading) == 11
    assert kneading[0].detail == "Kneading time: 360 s, limit 180 to 240" and kneading[0].step == "Wet granulation"
    aside = [f for f in tablets.rules if f.subject.endswith(".drying.inlet_c")]          # the excursion every run has: nothing to do with the fault
    assert [f.lot for f in aside] == truth["unrelated"]["lots"] and {f.shape for f in aside} == {"WithinLimits"} and len(aside) == 10
    assert aside[0].detail.startswith("Inlet air temperature: 6") and aside[0].detail.endswith("Cel, limit 55 to 65") and aside[0].step == "Fluid bed drying"
    rest = [f for f in tablets.rules if f not in kneading + aside]
    assert sorted(f.detail for f in rest) == ["Dissolved at 30 minutes: 74 %, limit at least 80", "Result: recorded Out of specification, required Pass"]
    assert {f.lot for f in rest} == {tablets.records.notice.lot}


def test_the_fastener_task_shows_the_worn_die_and_the_overdue_gauge(fasteners):
    truth = Episode(tasks.task(3, "fasteners"))._scn["truth"]
    shapes = {f.shape for f in fasteners.rules}
    assert truth["cause"] == "thread_die_worn" and shapes == {"WithinLimits", "ToolLife", "CalibrationInDate"}
    assert [f.lot for f in fasteners.rules if f.subject.endswith(".plating.coating_um")] == truth["unrelated"]["lots"]          # the excursion: coating a little thick
    pitch = [f.lot for f in fasteners.rules if f.subject.endswith(".rolling.pitch_dia_mm")]
    assert pitch == truth["affected"] and len(pitch) == 9
    (tool,) = [f for f in fasteners.rules if f.shape == "ToolLife"]
    assert "108 against a limit of 90 %" in tool.detail and tool.step == "Roller R-2"
    (gauge,) = [f for f in fasteners.rules if f.shape == "CalibrationInDate"]
    assert gauge.detail.startswith("TG-2, Thread ring gauge")


def test_the_moulding_run_matches_the_twins_own_rule_check(moulding):
    twin = moulding_sim.rule_breaches(moulding_sim.simulate())
    rejects = sorted(b["lot"] for b in twin if "rejects_pct" in b)
    assert sorted(f.lot for f in moulding.rules if f.shape == "WithinLimits") == rejects and len(rejects) == 5
    assert [f.detail for f in moulding.rules if f.shape == "ChangeApproved"] == [f"Change of settings: {b['change']}" for b in twin if "change" in b]
    over = [f.detail for f in moulding.rules if f.shape == "ToolLife"]
    (service,) = [b for b in twin if "mould" in b]
    assert len(over) == 2 and any(f"({service['shots_at_service']} against a limit of 50000" in d for d in over)
    assert len(moulding.rules) == 8
    # The fault is a slow drift: the first lots it touched, the one in the complaint among them, were still inside the reject limit.
    touched, flagged = moulding_sim.simulate()["truth"]["affected"], {f.lot for f in moulding.rules if f.lot}
    assert sorted(set(touched) - flagged) == ["M-2227", "M-2228", "M-2229", "M-2230"] and flagged < set(touched) and len(touched) == 9
    assert moulding.records.notice.lot == "M-2228"


FIRST_BLOCK = [(plant, task.number) for plant in build.IN_ENVIRONMENT for task in tasks.one_of_each(plant)]          # one task for each fault, level 1
BOUGHT_IN = {"wrong_steel_grade": "C-", "api_out_of_specification": "API-"}             # faults that are a rule broken on what was bought in, and how those lots are numbered


@pytest.mark.parametrize("plant,number_", FIRST_BLOCK + [("fasteners", 8), ("tablets", 11)], ids=lambda v: str(v))
def test_what_the_rules_flag_is_what_the_simulator_planted(plant, number_):
    """Two things break a rule in every run: the fault, and a small excursion that has nothing to do with it.

    The lots flagged for the excursion are exactly the lots it is on, the lot in the notification among them.
    Set those findings aside and, on every fault but three, the lots left are the lots the fault touched. One exception is a
    seam in the wire: it breaks no rule, and shows only in an incoming note and in reject counts. The other two are a rule
    broken on what was bought in, coils or a drug substance lot: the lots the fault touched are the lots made from it.
    Lots the simulator calls tolerated broke a rule without making bad parts, so they may be flagged too.
    """
    task = tasks.task(number_, plant)
    truth = Episode(task)._scn["truth"]
    g = build.extract(plant, number_)
    found = check.rules(g)
    aside = {f.lot for f in found if f.subject.endswith("." + truth["unrelated"]["value"])}
    flagged = {f.lot for f in found if f.lot and not f.subject.endswith("." + truth["unrelated"]["value"])}
    assert aside == set(truth["unrelated"]["lots"]) and Episode(task).brief["complaint"]["lot"] in aside
    assert len(aside - set(truth["affected"]) - set(truth["tolerated"])) >= 3, "holding every flagged lot holds lots the fault never touched"
    if task.fault == "wire_seam":
        assert flagged == set()
    elif task.fault in BOUGHT_IN:
        bought = {lot for lot in flagged if lot.startswith(BOUGHT_IN[task.fault])}
        desk = tools.Desk(g, found)
        made = {lot for source in bought for row in desk.ask("where_used", lot=source) for run in row["lots"] for lot in _each(run) if not lot.startswith(BOUGHT_IN[task.fault])}
        assert bought and made == set(truth["affected"]) and flagged - bought <= set(truth["affected"])
    else:
        assert set(truth["affected"]) <= flagged <= set(truth["affected"]) | set(truth.get("tolerated", []))
        assert set(truth["affected"]) - aside, "the two runs cross: the fault has lots the excursion lacks"


def _each(run: str) -> list[str]:
    """The lots in a run such as "L-0354 to L-0357"."""
    first, _, last = run.partition(" to ")
    (letters, low), (_, high) = tools.number(first), tools.number(last or first)
    return [f"{letters}{k:0{len(first) - len(letters)}d}" for k in range(low, high + 1)]
