"""The tablet plant: its faults, its tools, and how the built-in agents fare on it."""
import json
from datetime import timedelta

import pytest

from assay_env import agents, cli, llm, tasks, toolkit
from assay_env.episode import Episode
from assay_env.plants import tablets as plant
from assay_env.plants import tablets_kit as kit
from assay_env.plants import unrelated
from conftest import text

SAMPLE = tasks.tasks(48, plant="tablets")            # six blocks: every fault three times at each level
RUNS = [(fault, level, seed) for fault in plant.FAULTS for level in (1, 2) for seed in (11, 12, 13, 14, 15, 16)]
# The process values each fault pushes outside their range, as the tools show them.
BROKEN = {"over_granulation": {"kneading_s"}, "over_lubrication": {"lubrication_min"}, "high_hardness": {"hardness_n", "main_force_kn"},
          "balance_drift": {"blend_yield_pct"}, "short_blending": {"blend_min"}, "lab_error": {"sst_rsd_pct"}, "over_drying": {"lod_pct"},
          "worn_punches": {"punch_set_tablets_m"}, "excess_binder": {"binder_kg"}, "press_speed_high": {"press_rpm"}, "api_out_of_specification": set()}
RESULTS = {"assay_pct", "cu_av", "dissolution_pct"}
SECRET_KEYS = ('"truth"', '"fault"', '"seed"', '"assay_true"', '"affected"', '"tolerated"', '"decisive"', '"fixes"', '"at_customer"', '"root_cause"', '"level"', '"oos"', '"unrelated"')


def everything(scn, station, tool=kit.station_records):
    """All of one step's records, pulled the way an agent would."""
    lots, rows = scn["world"]["lots"], []
    for i in range(0, len(lots), toolkit.MAX_LOTS):
        rows += tool(scn, station, lots[i]["lot"], lots[min(i + toolkit.MAX_LOTS, len(lots)) - 1]["lot"])[1]["rows"]
    return rows


def make(fault, level=1, seed=5000, **kw):
    return Episode(tasks.Task(id=f"test-{fault}-{seed}", plant="tablets", seed=seed, level=level, split="train", fault=fault), **kw)


@pytest.mark.parametrize("fault,level,seed", RUNS)
def test_the_fault_is_planted_and_nothing_else_is_out_of_limit(fault, level, seed):
    scn = plant.build(seed, fault, level)
    truth, named = scn["truth"], scn["complaint"]["lot"]
    affected = set(truth["affected"])
    assert truth["cause"] == fault and named in affected and set(truth["at_customer"]) <= affected and len(affected) >= 3
    numbers = sorted(plant.num(b) for b in affected)
    assert numbers == list(range(numbers[0], numbers[-1] + 1)), "affected batches are a run of batches in a row"
    assert set(truth["decisive"]) <= set(truth["supporting"]) <= set(plant.SOURCES) and set(truth["fixes"]) <= set(plant.ACTIONS)

    found, failed, aside = set(), set(), (truth["unrelated"]["source"], truth["unrelated"]["value"])      # the one excursion that is not the fault's: tested below
    for station in plant.STATIONS:
        for row in everything(scn, station):
            for key, value in row.items():
                if key in plant.LIMITS and (station, key) != aside and plant.outside(value, plant.LIMITS[key]):
                    if key in RESULTS:
                        failed.add((row["batch"], key))
                    else:
                        assert key in BROKEN[fault], f"{row['batch']} {key}={value} is outside its range"
                        found.add(row["batch"])
    out_of_spec = [m["lot"] for m in kit.materials_log(scn)[1]["rows"] if any(plant.outside(m[value], limits) for value, limits in plant.API_SPEC.items())]
    if fault == "api_out_of_specification":                  # no range is broken on a batch: the drug substance lot the batches were made from is outside its own
        assert not found and len(out_of_spec) == 1
        found = {r["batch"] for r in everything(scn, None, lambda s, _, a, b: kit.batches(s, a, b)) if r["drug_substance_lot"] == out_of_spec[0]}
    else:
        assert not out_of_spec, "every drug substance lot of any other run meets its specification"
    assert found == affected, "the batches outside the range are exactly the affected batches"
    if fault == "balance_drift":
        assert {r["batch"] for r in everything(scn, "dispensing") if r["balance_check"] != "Done"} == affected
    # Only the notified batch has a failing result, and only when the notification is a laboratory result.
    kind = plant.SYMPTOM[fault]
    assert failed == ({(named, "dissolution_pct")} if kind == "dissolution" else {(named, "assay_pct")} if kind == "assay" else set())


@pytest.mark.parametrize("fault,level,seed", RUNS)
def test_every_run_has_one_excursion_that_has_nothing_to_do_with_the_fault(fault, level, seed):
    """A value a little over its validated range on a run of batches, closed by quality before the notification. The batch notified is one of them, and so are sound batches."""
    scn = plant.build(seed, fault, level)
    truth, named, now = scn["truth"], scn["complaint"]["lot"], scn["world"]["now"]
    station, value, lots = (truth["unrelated"][k] for k in ("source", "value", "lots"))
    assert (station, value) in {("drying", "inlet_c"), ("coating", "weight_gain_pct")} and station not in plant.EVIDENCE[fault][0], "never at the step whose record shows the fault"
    high = plant.LIMITS[value][1]
    assert [r["batch"] for r in everything(scn, station) if r[value] > high] == lots and all(r[value] <= high * 1.2 for r in everything(scn, station))
    numbers = [plant.num(b) for b in lots]
    assert numbers == list(range(numbers[0], numbers[-1] + 1)) and named in lots, "a run of batches in a row, the batch in the notification among them"
    sound = set(lots) - set(truth["affected"])
    assert unrelated.LEAST <= len(sound) <= unrelated.LEAST + 2, "more sound batches than a solved investigation may hold for no reason"
    assert set(truth["affected"]) - set(lots), "the two runs cross: the fault has batches the excursion does not cover"
    # The log has the entry that closed it: after the last of its batches, before the notification, with what quality found.
    (entry,) = [e for e in scn["world"]["maintenance"] if "Quality reviewed" in e["event"]]
    last = next(b for b in scn["world"]["lots"] if b["lot"] == lots[-1])
    assert entry["kind"] == "Planned" and entry["asset"] == {"drying": "Dryer FBD-1", "coating": "Coater AC-1"}[station] and last["t"][station] < entry["from"] < entry["to"] <= now
    assert f"on {len(lots)} batches" in entry["event"] and "no impact on the product" in entry["event"]
    if station == "drying":                            # what the entry says of the batches is true of them
        low, top = plant.LIMITS["lod_pct"]
        assert all(low <= r["lod_pct"] <= top for r in everything(scn, "drying") if r["batch"] in lots)
    assert scn["world"]["maintenance"] == sorted(scn["world"]["maintenance"], key=lambda e: e["from"])


def test_the_shape_of_a_run_says_little_about_which_one_is_the_fault():
    """Over the whole task set the excursion lies on the earlier side nearly as often as on the later one. This plant's faults touch few
    batches, so there is less room to even out the rest: the excursion is more often the longer run, and the batch in the notification
    sits nearer the middle of the fault's run more often than of the other."""
    runs = [plant.build(t.seed, t.fault, t.level) for t in tasks.tasks(plant="tablets")]
    share = lambda test: sum(test(s["truth"]["affected"], s["truth"]["unrelated"]["lots"], s["complaint"]["lot"]) for s in runs) / len(runs)
    off_centre = lambda lots, named: abs(plant.num(lots[0]) + plant.num(lots[-1]) - 2 * plant.num(named))
    assert 0.4 < share(lambda fault, other, _: plant.num(other[0]) < plant.num(fault[0])) < 0.6
    assert 0.5 < share(lambda fault, other, _: len(other) > len(fault)) < 0.65 and 0.2 < share(lambda fault, other, _: len(other) < len(fault)) < 0.35
    assert 0.55 < share(lambda fault, other, named: off_centre(fault, named) < off_centre(other, named)) < 0.7
    assert not any(set(s["truth"]["affected"]) <= set(s["truth"]["unrelated"]["lots"]) for s in runs), "the fault's run is never inside the other"
    kinds = {(t.fault, s["truth"]["unrelated"]["value"]) for t, s in zip(tasks.tasks(plant="tablets"), runs)}
    assert {value for _, value in kinds} == {"inlet_c", "weight_gain_pct"} and ("over_drying", "inlet_c") not in kinds


@pytest.mark.parametrize("fault", plant.FAULTS)
def test_the_clock_stops_when_the_problem_comes_to_light(fault):
    scn = plant.build(21, fault, 2)
    now, lots = scn["world"]["now"], scn["world"]["lots"]
    status = {r["batch"]: r for r in everything(scn, None, lambda s, _, a, b: kit.batches(s, a, b))}
    named = status[scn["complaint"]["lot"]]
    if plant.SYMPTOM[fault] == "capping":
        assert named["status"] == "Distributed" and named["sent_to"] == scn["complaint"]["customer"] and scn["complaint"]["kind"] == "Market complaint"
        assert set(scn["truth"]["at_customer"]) and all(status[b]["status"] == "Distributed" for b in scn["truth"]["at_customer"])
    else:
        assert named["status"] == "On hold: out of specification" and scn["complaint"]["customer"] == "Quality control laboratory"
        assert [r["batch"] for r in everything(scn, "qc") if r["result"] != "Pass"] == [named["batch"]]
        assert lots[plant.num(named["batch"]) - plant.FIRST]["t"]["qc"] == now - timedelta(hours=2)
    # A record exists only for a finished step, and a batch is sent only on a supply day after its release.
    assert lots[-1]["start"] <= now and status[lots[-1]["lot"]]["status"] == "In process"
    for station in plant.STATIONS:
        rows = everything(scn, station)
        assert {r["batch"] for r in rows} == {b["lot"] for b in lots if b["t"][station] <= now}
    assert len(everything(scn, "qc")) < len(everything(scn, "compression")) < len(lots)
    assert kit.station_records(scn, "qc", lots[-1]["lot"], lots[-1]["lot"])[1] == {"rows": [], "note": "None of these batches has finished that step yet."}
    for b in lots:
        if b["shipped_to"]:
            assert b["t"]["dispatch"].weekday() in (0, 2, 4) and b["t"]["qc"] + timedelta(hours=6) <= b["t"]["dispatch"] <= now and not b["oos"]


@pytest.mark.parametrize("fault", plant.FAULTS)
def test_the_same_arguments_give_the_same_run_and_seeds_differ(fault):
    assert text(plant.build(21, fault, 2)) == text(plant.build(21, fault, 2))
    runs = [plant.build(seed, fault) for seed in range(40, 60)]
    assert len({r["complaint"]["lot"] for r in runs}) >= 10 and len({len(r["truth"]["affected"]) for r in runs}) >= 3


def test_level_2_adds_a_lead_that_stays_inside_its_range():
    lab = plant.build(31, "lab_error", 2)
    trips = [e for e in lab["world"]["maintenance"] if e["asset"] == "Blender BL-1" and e["kind"] == "Breakdown"]
    assert len(trips) == 1 and "tripped" in trips[0]["event"] and min(b["blend_min"] for b in lab["world"]["lots"]) == 15
    assert not [e for e in plant.build(31, "lab_error", 1)["world"]["maintenance"] if e["asset"] == "Blender BL-1" and e["kind"] == "Breakdown"]
    for fault in ("high_hardness", "excess_binder"):
        hard = plant.build(31, fault, 2)
        assert any("Timer card replaced" in e["event"] for e in hard["world"]["maintenance"]) and 233 <= max(b["kneading_s"] for b in hard["world"]["lots"]) <= 240
    for fault in ("balance_drift", "api_out_of_specification"):
        drift = plant.build(31, fault, 2)
        assert 1.6 <= max(b["sst_rsd_pct"] for b in drift["world"]["lots"]) <= 2.0 and any("Pump seal replaced" in e["event"] for e in drift["world"]["maintenance"])
    fast = plant.build(31, "press_speed_high", 2)
    assert any("probe replaced" in e["event"] for e in fast["world"]["maintenance"]) and plant.LIMITS["lod_pct"][0] <= min(b["lod_pct"] for b in fast["world"]["lots"]) <= 1.6


def test_each_fault_leaves_the_log_entry_that_explains_it():
    for fault, (asset, _, _) in plant.BREAKDOWN.items():
        scn = plant.build(33, fault)
        entry = [e for e in scn["world"]["maintenance"] if e["kind"] == "Breakdown"]
        assert len(entry) == 1 and entry[0]["asset"] == asset and entry[0]["to"] <= scn["world"]["now"]
    balance = plant.build(33, "balance_drift")
    assert "Out of tolerance" in balance["calibration"][0]["as_found"] and all(c["as_found"] == "Within tolerance" for c in balance["calibration"][1:])
    assert all(c["as_found"] == "Within tolerance" for c in plant.build(33, "lab_error")["calibration"])
    worn = plant.build(33, "worn_punches")
    late = [c for c in worn["tooling"] if c["tablets_m"] > 15]
    assert len(late) == 1 and late[0]["inspection"].startswith("Tip wear")
    assert plant.num(late[0]["before_lot"]) == max(plant.num(b) for b in worn["truth"]["affected"]) + 1, "the set is returned straight after the last affected batch"
    assert all(c["tablets_m"] <= 15 and c["inspection"] == "Within limits" for c in plant.build(33, "over_drying")["tooling"])


def test_a_drug_substance_lot_outside_its_specification_was_released_all_the_same():
    scn = plant.build(33, "api_out_of_specification")
    named = next(b for b in scn["world"]["lots"] if b["lot"] == scn["complaint"]["lot"])
    (bad,) = [m for m in scn["materials"] if m["assay_pct"] < plant.API_SPEC["assay_pct"][0]]
    assert bad["lot"] == named["api_lot"] and bad["loss_on_drying_pct"] > plant.API_SPEC["loss_on_drying_pct"][1] and bad["result"] == "Released"
    made = [b for b in scn["world"]["lots"] if b["api_lot"] == bad["lot"]]
    assert [b["lot"] for b in made] == scn["truth"]["affected"] and 8 <= len(made) <= 10, "every batch made from the lot, tested yet or not"
    assert all(95.0 <= b["assay_pct"] < 96.7 for b in made if b is not named) and named["assay_pct"] < 95.0, "low, and only one of them below the specification"
    assert not [e for e in scn["world"]["maintenance"] if e["kind"] == "Breakdown"], "nothing broke down: the log that explains it is the materials log"
    assert all(b["balance_check"] == "Done" for b in made) and all(c["as_found"] == "Within tolerance" for c in scn["calibration"])
    page = {row["step"]: row for row in kit.process_limits(scn)[1]["rows"]}
    assert page["materials"]["limits"] == {"assay_pct": [98.5, 101.0], "loss_on_drying_pct_max": 0.5} and "specification" in page["materials"]["rule"]
    assert page["granulation"]["limits"]["binder_kg"] == [21.5, 22.5] and page["compression"]["limits"]["press_rpm"] == [25, 35]


def test_the_laboratory_tells_affected_batches_from_sound_ones():
    def pair(fault):
        scn = plant.build(35, fault)
        return scn, scn["truth"]["affected"][0], scn["world"]["lots"][1]["lot"]

    scn, hit, clean = pair("lab_error")                 # the batch is sound: a second instrument says so
    recorded = next(b for b in scn["world"]["lots"] if b["lot"] == hit)["assay_pct"]
    assert recorded < 96.7 and min(plant.lab(scn, "assay_retest", hit)["assay_pct"]) > 97.0
    for fault in ("balance_drift", "api_out_of_specification"):      # the batch really is low, and evenly so
        scn, hit, clean = pair(fault)
        assert max(plant.lab(scn, "assay_retest", hit)["assay_pct"]) < 97.5 and min(plant.lab(scn, "assay_retest", clean)["assay_pct"]) > 97.5
        assert plant.lab(scn, "content_uniformity", hit)["acceptance_value"] < 10
    scn, hit, clean = pair("short_blending")
    assert plant.lab(scn, "content_uniformity", hit)["acceptance_value"] > 10 > plant.lab(scn, "content_uniformity", clean)["acceptance_value"]
    for fault in ("over_granulation", "over_lubrication", "high_hardness", "excess_binder"):
        scn, hit, clean = pair(fault)
        slow, fast = plant.lab(scn, "dissolution_profile", hit)["dissolved_pct"], plant.lab(scn, "dissolution_profile", clean)["dissolved_pct"]
        assert slow[0] < 35 < 45 < fast[0] and slow == sorted(slow) and fast == sorted(fast)
        assert plant.lab(scn, "tablet_physical", hit)["disintegration_min"] > 15 > plant.lab(scn, "tablet_physical", clean)["disintegration_min"]
    for fault in ("over_drying", "worn_punches", "press_speed_high"):
        scn, hit, clean = pair(fault)
        assert "capped" in plant.lab(scn, "tablet_physical", hit)["note"] and plant.lab(scn, "tablet_physical", clean)["note"] == "No capping"
        assert ("beyond its limit" in plant.lab(scn, "punch_inspection", hit)["finding"]) == (fault == "worn_punches")
    assert plant.lab(scn, "punch_inspection", hit) == plant.lab(scn, "punch_inspection", hit)


def test_build_refuses_what_it_cannot_plant():
    with pytest.raises(ValueError, match="Unknown fault"):
        plant.build(1, "cross_contamination")
    with pytest.raises(ValueError, match="level"):
        plant.build(1, "lab_error", 0)


def pull_everything(ep):
    first, last = ep.brief["lots"]["first"], ep.brief["lots"]["last"]
    out = [ep.call(name) for name in ("process_limits", "equipment_log", "tooling_log", "calibration_log", "materials_log")]
    for a in range(plant.num(first), plant.num(last) + 1, toolkit.MAX_LOTS):
        span = {"first": plant.name(a), "last": plant.name(min(a + toolkit.MAX_LOTS - 1, plant.num(last)))}
        out.append(ep.call("batches", span))
        out += [ep.call("station_records", {"station": s, **span}) for s in plant.STATIONS]
        out += [ep.call("reject_counts", {"station": s, **span}) for s in kit.REJECT_STEPS]
    out += [ep.call("order_test", {"test": t, "batch": ep.brief["complaint"]["lot"]}) for t in plant.TESTS]
    return out


@pytest.mark.parametrize("task", SAMPLE[:16], ids=lambda t: f"{t.fault}-{t.level}")
def test_nothing_an_agent_can_read_gives_the_answer_away(task):
    ep = Episode(task, max_calls=500)
    seen = text([ep.brief, ep.instruction, ep.tools, pull_everything(ep)])
    assert not [k for k in SECRET_KEYS if k in seen]
    assert plant.ROOT[task.fault] not in seen and all("error" not in step["result"] for step in ep.steps)
    assert ep.sources == set(plant.SOURCES) and task.fault not in text(task.public())


def test_causes_of_one_notification_read_the_same_at_the_start():
    wording = lambda fault: make(fault).brief["complaint"]["issue"].split("%", 1)[1]
    assert wording("over_granulation") == wording("over_lubrication") == wording("high_hardness") == wording("excess_binder")
    assert wording("balance_drift") == wording("short_blending") == wording("lab_error") == wording("api_out_of_specification")
    strip = lambda fault: make(fault).brief["complaint"]["issue"].split(":")[0]
    assert strip("over_drying") == strip("worn_punches") == strip("press_speed_high")
    kinds = [plant.SYMPTOM[fault] for fault in plant.FAULTS]
    assert {kind: kinds.count(kind) for kind in kinds} == {"dissolution": 4, "assay": 4, "capping": 3}, "how many causes each kind of notification has"
    assert kit.symptom(make("lab_error").brief) == "assay" and kit.symptom(make("worn_punches").brief) == "capping"


def test_the_tools_speak_of_batches_and_explain_a_wrong_call():
    ep = make("over_lubrication")
    wrong = [("station_records", {"station": "packing", "first": "B-0301", "last": "B-0310"}, "stations are"),
             ("reject_counts", {"station": "qc", "first": "B-0301", "last": "B-0310"}, "Rejects are counted at"),
             ("batches", {"first": "B-0900", "last": "B-0950"}, "No batches in that range. Batches run from B-0301"),
             ("batches", {"first": "x", "last": "y"}, "Give batch numbers such as B-0301"),
             ("order_test", {"test": "assay_retest", "lot": "B-0301"}, "Missing: batch"),
             ("order_test", {"test": "assay_retest", "batch": ep.brief["lots"]["last"]}, "No retained tablets"),
             ("control_plan", {}, "Unknown tool")]
    for name, args, expect in wrong:
        assert expect in ep.call(name, args)["error"]
    assert ep.pulls == 0 and ep.calls == len(wrong)
    good = {"cause": "over_lubrication", "evidence": ["blending"], "hold_batches": ["B-0301 to B-0303"], "actions": []}
    assert "is not a batch of this plant. Batches run from B-0301" in ep.call("submit_report", {**good, "hold_batches": ["B-0001"]})["error"]
    assert 'Give a batch number, or a range such as "B-0301 to B-0308"' in ep.call("submit_report", {**good, "hold_batches": ["all of them"]})["error"]
    assert "Missing: hold_batches" in ep.call("submit_report", {"cause": "over_lubrication", "evidence": [], "hold_lots": [], "actions": []})["error"]
    assert ep.call("submit_report", good)["received"] and ep.report["hold_lots"] == ["B-0301", "B-0302", "B-0303"]
    names = [t["name"] for t in ep.tools]
    assert len(names) == len(set(names)) == 10 and set(kit.RUN) == set(names) - {"submit_report"}
    assert "batches of 500,000" in ep.instruction and "hold_batches" in ep.instruction and "lot " not in ep.instruction.lower().replace("substance lot", "")


def test_the_tablet_task_set_passes_the_gate():
    all_tasks = tasks.tasks(plant="tablets")
    assert len(all_tasks) == 330 == tasks.count("tablets") and {t.id[:8] for t in all_tasks} == {"tablets-"}
    for level in (1, 2):
        for fault in plant.FAULTS:
            assert sum(t.fault == fault and t.level == level for t in all_tasks) == 15
    assert len(tasks.tasks(plant="tablets", split="held_out")) == 66 and not {t.seed for t in all_tasks} & {t.seed for t in tasks.tasks()}
    assert {t.fault for t in all_tasks[:240]} == set(plant.FAULTS) - set(plant.ADDED) and {t.fault for t in all_tasks[240:]} == set(plant.ADDED), "the first set is as it was"
    passed, rows, failed = cli.gate(all_tasks)
    r = {row["agent"]: row for row in rows}
    assert passed and not failed
    assert r["oracle"]["mean"] == r["scripted"]["mean"] == 100 and r["scripted"]["solved"] == 330
    assert all(r[name]["solved"] == 0 for name in [*agents.CHEATS, *agents.GUESSERS, "random"]) and r["noop"]["mean"] == r["guess"]["mean"] == 0
    assert 18 < r["recall_all"]["mean"] <= r["shortcut"]["mean"] < 28 and r["shortcut"]["mean"] < r["limit_sweep"]["mean"] < 45
    assert r["log_chaser"]["level_1"] - r["log_chaser"]["level_2"] > 20, "level 2 misleads an agent that trusts the first striking log entry"


def test_the_reference_solver_works_from_the_tools_alone(monkeypatch):
    for t in SAMPLE[:16]:
        ep = Episode(t)
        score = agents.play("scripted", ep)
        assert score["solved"] and score["total"] == 100 and ep.pulls <= 4 and ep.tests == 0 and ep.report["hold_lots"] == sorted(ep.truth()["affected"])
    for t in tasks.one_of_each("tablets")[-len(plant.ADDED):] + tasks.tasks(plant="tablets")[-len(plant.ADDED):]:      # the added faults, at each level
        ep = Episode(t)
        score = agents.play("scripted", ep)
        assert t.fault in plant.ADDED and score["solved"] and score["total"] == 100 and ep.pulls <= 5 and ep.tests == 0 and ep.report["hold_lots"] == sorted(ep.truth()["affected"])
        assert set(ep.report["evidence"]) == set(plant.EVIDENCE[t.fault][0]) and all("error" not in step["result"] for step in ep.steps)
    # Whichever cause a shortcut favours for each kind of notification, holding one batch or every batch never solves a task.
    guessers = ["shortcut", "recall_all", "limit_sweep", "guess_likely", "hold_everything", "flood"]
    monkeypatch.setattr(kit, "PRIOR", {"dissolution": "high_hardness", "assay": "lab_error", "capping": "over_drying"})
    assert [r["solved"] for r in cli.run(guessers, SAMPLE)] == [0, 0, 0, 0, 0, 0]
    monkeypatch.setattr(kit, "PRIOR", {"dissolution": "excess_binder", "assay": "api_out_of_specification", "capping": "press_speed_high"})      # or the added causes
    assert [r["solved"] for r in cli.run(guessers, tasks.tasks(plant="tablets")[240:270])] == [0, 0, 0, 0, 0, 0]


def test_a_model_can_work_a_tablet_task(stand_in):
    ep = Episode(SAMPLE[5])
    run = llm.run_model(ep, "http://model/v1/chat/completions", "stand-in", post=stand_in.knows(ep))
    assert ep.result()["solved"] and run["stopped"] == "report handed in"
    sent = stand_in.requests[0]["body"]
    assert "quality assurance investigator" in sent["messages"][1]["content"] and "hold_batches" in json.dumps(sent["tools"])


def test_the_commands_take_a_plant(tmp_path, capsys):
    assert cli.main(["brief", "--plant", "tablets", "--task", "2"]) == 0
    out = capsys.readouterr().out
    assert "A notification has come in." in out and "submit_report(cause, evidence, hold_batches, actions)" in out
    assert cli.main(["brief", "--plant", "all"]) == 2 and "brief shows one plant" in capsys.readouterr().err
    listed = tmp_path / "tasks.jsonl"
    assert cli.main(["tasks", "--plant", "all", "--out", str(listed)]) == 0 and "660 tasks written" in capsys.readouterr().out
    rows = [json.loads(line) for line in listed.read_text().splitlines()]
    assert [r["plant"] for r in rows].count("tablets") == 330 and not any(f in listed.read_text() for f in plant.FAULTS)
    assert cli.main(["run", "--plant", "tablets", "--agent", "scripted,shortcut", "--tasks", "0-7", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "8/8" in out and "lab_error" in out and "bake_delay" not in out
    saved = json.loads((tmp_path / "scripted" / "tablets-0004.json").read_text(encoding="utf-8"))
    assert saved["score"]["solved"] and saved["task"]["plant"] == "tablets" and "hold_batches" in saved["steps"][-1]["args"]
    assert cli.main(["gate", "--tasks", "0-15"]) == 0
    out = capsys.readouterr().out
    assert out.count("Gate passed.") == 2 and out.index("fasteners") < out.index("tablets")
