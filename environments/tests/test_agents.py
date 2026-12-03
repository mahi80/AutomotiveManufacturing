from assay_env import agents, cli, tasks
from assay_env.plants import fasteners as plant
from assay_env.plants import fasteners_kit
from assay_env.episode import Episode
from conftest import SAMPLE, solve


def test_the_whole_task_set_passes_the_gate():
    passed, rows, failed = cli.gate(tasks.tasks())
    r = {row["agent"]: row for row in rows}
    assert passed and not failed
    assert r["oracle"]["mean"] == 100 and r["oracle"]["solved"] == 210
    assert r["scripted"]["solved"] == 210 and r["scripted"]["lowest"] >= 98
    assert all(r[name]["solved"] == 0 for name in list(agents.CHEATS) + ["shortcut", "random"])
    assert r["noop"]["mean"] == r["guess"]["mean"] == 0 and r["random"]["mean"] < 2
    assert 35 < r["shortcut"]["mean"] < 55, "reading nothing earns part marks on the causes it happens to name, and never solves"
    assert r["log_chaser"]["level_1"] - r["log_chaser"]["level_2"] > 20, "level 2 misleads an agent that trusts the first striking log entry"
    assert set(r["scripted"]["by_fault"]) == set(plant.FAULTS) and min(r["scripted"]["by_fault"].values()) >= 98


def test_the_reference_solver_works_from_the_tools_alone(episode):
    assert not getattr(agents.scripted, "sees_truth", False) and agents.oracle.sees_truth
    for t in SAMPLE[:14]:
        ep = Episode(t)
        s = solve(ep)
        assert s["solved"] and ep.pulls <= 6 and ep.tests <= 1 and ep.report["hold_lots"] == sorted(ep.truth()["affected"])
        assert all("error" not in step["result"] for step in ep.steps)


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
    monkeypatch.setattr(fasteners_kit, "PRIOR", {"delayed": "temper_low", "head": "heading_die_worn", "torque": "furnace_dip", "coating": "bath_drift"})
    rows = cli.run(["shortcut", "guess_likely", "hold_everything", "flood"], SAMPLE)
    assert [r["solved"] for r in rows] == [0, 0, 0, 0] and rows[0]["mean"] > 30
