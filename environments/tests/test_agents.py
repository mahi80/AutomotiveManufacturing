from assay_env import agents, cli, tasks
from assay_env.plants import fasteners as plant
from assay_env.plants import fasteners_kit
from assay_env.episode import Episode
from conftest import SAMPLE, solve


def test_the_whole_task_set_passes_the_gate():
    passed, rows, failed = cli.gate(tasks.tasks())
    r = {row["agent"]: row for row in rows}
    assert passed and not failed
    assert r["oracle"]["mean"] == 100 and r["oracle"]["solved"] == 330
    assert r["scripted"]["solved"] == 330 and r["scripted"]["lowest"] >= 98
    assert all(r[name]["solved"] == 0 for name in [*agents.CHEATS, *agents.GUESSERS, "random"]) and agents.GUESSERS == ("shortcut", "recall_all", "limit_sweep")
    assert r["noop"]["mean"] == r["guess"]["mean"] == 0 and r["random"]["mean"] < 2
    assert 25 < r["recall_all"]["mean"] <= r["shortcut"]["mean"] < 35, "reading nothing earns part marks on the causes it happens to name, and never solves"
    assert r["shortcut"]["mean"] < r["limit_sweep"]["mean"] < 50, "holding what is outside a limit holds the fault's lots and sound ones too"
    assert r["log_chaser"]["level_1"] - r["log_chaser"]["level_2"] > 20, "level 2 misleads an agent that trusts the first striking log entry"
    assert set(r["scripted"]["by_fault"]) == set(plant.FAULTS) and min(r["scripted"]["by_fault"].values()) >= 98


def test_a_guess_from_the_wording_earns_nothing_where_the_cause_is_an_added_one():
    """Each kind of complaint has more causes than it had. The likeliest one is still right as often as before on the first set, and never on the tasks added."""
    first, added = tasks.tasks()[:210], tasks.tasks()[210:]
    was, now = cli.run(["shortcut"], first)[0], cli.run(["shortcut"], added)[0]
    assert was["mean"] > 45 and now["mean"] < 1 and now["solved"] == 0 and len(added) == 120
    kinds = [plant.SYMPTOM[fault] for fault in plant.FAULTS]
    assert {kind: kinds.count(kind) for kind in kinds} == {"delayed": 3, "torque": 3, "head": 3, "coating": 2}, "how many causes each kind of complaint has"
    assert set(fasteners_kit.PRIOR.values()) <= set(plant.FAULTS) - set(plant.ADDED)


def test_the_reference_solver_works_from_the_tools_alone(episode):
    assert not getattr(agents.scripted, "sees_truth", False) and agents.oracle.sees_truth
    for t in SAMPLE[:14] + tasks.one_of_each()[-len(plant.ADDED):] + tasks.tasks()[-len(plant.ADDED):]:       # every fault at each level
        ep = Episode(t)
        s = solve(ep)
        assert s["solved"] and ep.pulls <= 6 and ep.tests <= 1 and ep.report["hold_lots"] == sorted(ep.truth()["affected"])
        assert all("error" not in step["result"] for step in ep.steps)
        assert set(plant.EVIDENCE[t.fault][0]) <= set(ep.report["evidence"]) and (s["total"] == 100 or t.fault == "wire_seam")
    assert {t.fault for t in tasks.one_of_each()} == set(plant.FAULTS) and {t.level for t in tasks.one_of_each()} == {1}


def test_a_stations_records_are_pulled_once_however_many_values_are_checked(episode):
    """Two causes of one complaint can show at one station. The solver reads that station once."""
    for fault, pulled in (("bake_cold", ["station_records", "maintenance_log"]), ("plating_current_low", ["station_records", "maintenance_log"]),
                          ("bath_drift", ["station_records", "chemistry_log"])):
        ep = episode(fault, seed=1210)
        assert solve(ep)["total"] == 100 and [step["tool"] for step in ep.steps[:-1]] == pulled


def test_the_wrong_steel_grade_is_found_by_where_the_lot_came_from(episode):
    """No limit is broken on any lot. The solver goes from the lot to its coil, finds the coil was released without its certificate check, and holds what was made from such coils."""
    ep = episode("wrong_steel_grade", seed=1211)
    score = solve(ep)
    assert score["total"] == 100 and score["solved"] and ep.report["evidence"] == ["incoming", "inspection"]
    assert [(step["tool"], step["args"].get("station")) for step in ep.steps] == [("station_records", "rolling"), ("station_records", "furnace"), ("lots", None),
                                                                                  ("incoming_inspection", None), ("station_records", "inspection"), ("submit_report", None)]
    sound = episode("furnace_dip", seed=1211)             # the same complaint from another cause never reaches the wire
    assert solve(sound)["total"] == 100 and "incoming_inspection" not in [step["tool"] for step in sound.steps]


def test_a_run_is_repeatable_and_agents_can_be_written_by_hand(episode):
    a, b = Episode(SAMPLE[3]), Episode(SAMPLE[3])
    assert agents.play("random", a) == agents.play("random", b) and a.steps == b.steps
    assert agents.play("random", Episode(SAMPLE[3]), seed=1) is not None

    def by_hand(brief, rng, truth=None):
        rows = (yield "station_records", {"station": "oven", **agents.around(brief)})["rows"]
        late = [r["lot"] for r in rows if r["wait_h"] > 4]
        yield "maintenance_log", {}
        yield "submit_report", {"cause": "bake_delay", "evidence": ["oven", "maintenance"], "hold_lots": late, "actions": plant.FIXES["bake_delay"]}

    assert agents.play(by_hand, episode("bake_delay", seed=77))["total"] == 100
    assert agents.play(by_hand, episode("temper_low", seed=77))["root"] == 0


def test_an_agent_that_walks_away_scores_nothing(episode):
    def leaves(brief, rng, truth=None):
        yield "maintenance_log", {}

    ep = episode()
    assert agents.play(leaves, ep)["total"] == 0 and ep.report is None and ep.calls == 1


def test_a_transcript_holds_the_run_and_its_score(episode):
    ep = episode("bath_drift", level=2)
    solve(ep)
    t = ep.transcript("scripted")
    assert t["agent"] == "scripted" and t["score"]["total"] == 100 and t["used"] == {"calls": 3, "pulls": 2, "tests": 0}
    assert [s["tool"] for s in t["steps"]] == ["station_records", "chemistry_log", "submit_report"] and "fault" not in t["task"]


def test_no_guess_at_the_cause_solves_a_task_without_reading(monkeypatch):
    """Whichever cause a shortcut favours for each complaint, holding one lot or every lot never solves a task."""
    guessers = ["shortcut", "recall_all", "limit_sweep", "guess_likely", "hold_everything", "flood"]
    monkeypatch.setattr(fasteners_kit, "PRIOR", {"delayed": "temper_low", "head": "heading_die_worn", "torque": "furnace_dip", "coating": "bath_drift"})
    rows = cli.run(guessers, SAMPLE)
    assert [r["solved"] for r in rows] == [0, 0, 0, 0, 0, 0] and rows[0]["mean"] > 30
    monkeypatch.setattr(fasteners_kit, "PRIOR", {"delayed": "bake_cold", "head": "quench_crack", "torque": "wrong_steel_grade", "coating": "plating_current_low"})      # or the added causes
    rows = cli.run(guessers, tasks.tasks()[210:238])
    assert [r["solved"] for r in rows] == [0, 0, 0, 0, 0, 0] and rows[0]["mean"] > 30


def test_naming_the_likeliest_cause_and_recalling_every_lot_is_not_a_solution(episode):
    """The guess is right here, its records are pulled and cited, and no affected lot is missed. It scores the pass mark and is not solved."""
    ep = episode("bake_delay")
    score = agents.play("recall_all", ep)
    assert score["root"] == 40 and score["evidence"] == 15 and score["containment"] == 0 and score["total"] == 80
    assert not score["missed"] and len(score["needless"]) > 150 and not score["solved"]
    assert agents.play("recall_all", episode("temper_low"))["total"] == 0, "and when the guess is wrong it earns nothing"


def test_holding_every_lot_outside_a_limit_holds_sound_lots_too(episode):
    """The guess is right here and no affected lot is missed. But the lot complained about is outside two limits, and one of them
    has nothing to do with the fault: the lots that share it are held for no reason, and the task is not solved."""
    ep = episode("bake_delay")
    score, truth = agents.play("limit_sweep", ep), ep.truth()
    sound = set(truth["unrelated"]["lots"]) - set(truth["affected"])
    assert score["root"] == 40 and not score["missed"] and set(score["needless"]) == sound and len(sound) >= 3 and not score["solved"]
    assert score["total"] == 99 - len(sound) and ep.pulls == 7, "six stations and the log: one pull over the free six"
    assert set(ep.report["hold_lots"]) == set(truth["affected"]) | set(truth["unrelated"]["lots"])
