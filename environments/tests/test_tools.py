import pytest

from assay_env import tasks, toolkit
from assay_env.plants import fasteners as plant
from assay_env.plants import fasteners_kit as tools
from assay_env.episode import Episode
from conftest import SAMPLE, text

SECRET_KEYS = ('"truth"', '"fault"', '"seed"', '"latent_cracks"', '"affected"', '"tolerated"', '"decisive"', '"fixes"', '"at_customer"', '"root_cause"', '"level"', '"unrelated"')


def pull_everything(ep):
    first, last = ep.brief["lots"]["first"], ep.brief["lots"]["last"]
    out = [ep.call(name) for name in ("control_plan", "maintenance_log", "tooling_log", "calibration_log", "chemistry_log", "incoming_inspection")]
    for a in range(plant.num(first), plant.num(last) + 1, toolkit.MAX_LOTS):
        span = {"first": plant.name(a), "last": plant.name(min(a + toolkit.MAX_LOTS - 1, plant.num(last)))}
        out.append(ep.call("lots", span))
        out += [ep.call("station_records", {"station": s, **span}) for s in plant.STATIONS]
        out += [ep.call("reject_counts", {"station": s, **span}) for s in ["wire"] + plant.STATIONS]
    out += [ep.call("order_test", {"test": t, "lot": ep.brief["complaint"]["lot"]}) for t in plant.TESTS]
    return out


@pytest.mark.parametrize("task", SAMPLE[:14], ids=lambda t: f"{t.fault}-{t.level}")
def test_nothing_an_agent_can_read_gives_the_answer_away(task):
    ep = Episode(task, max_calls=500)
    seen = text([ep.brief, ep.instruction, ep.tools, pull_everything(ep)])
    assert not [k for k in SECRET_KEYS if k in seen]
    assert plant.ROOT[task.fault] not in seen
    assert all("error" not in step["result"] for step in ep.steps)
    assert "fault" not in task.public() and task.fault not in text(task.public())


def test_two_causes_of_one_complaint_read_the_same_at_the_start(episode):
    """An agent cannot tell bake delay from low tempering by the brief: only the lot, customer and count differ."""
    a, b = episode("bake_delay").brief, episode("temper_low").brief
    assert set(a) == set(b) and a["causes"] == b["causes"] and a["actions"] == b["actions"]
    strip = lambda issue: issue.split(" of ")[1]
    assert strip(a["complaint"]["issue"]) == strip(b["complaint"]["issue"])
    assert strip(episode("thread_die_worn").brief["complaint"]["issue"]) == strip(episode("furnace_dip").brief["complaint"]["issue"])


def test_a_query_returns_forty_lots_at_most_and_says_where_to_go_on(episode):
    ep = episode()
    out = ep.call("station_records", {"station": "oven", "first": "L-0330", "last": "L-0520"})
    assert len(out["rows"]) == 40 and "L-0370" in out["note"]
    assert "note" not in ep.call("lots", {"first": "L-0400", "last": "L-0439"})
    assert len(ep.call("reject_counts", {"station": "wire", "first": "L-0410", "last": "L-0400"})["rows"]) == 11      # either order
    assert ep.pulls == 3 and ep.sources == {"complaint", "oven", "lots", "rejects"}


def test_a_wrong_call_is_explained_and_costs_a_call_but_not_a_pull(episode):
    ep = episode()
    wrong = [("station_records", {"station": "packing", "first": "L-0400", "last": "L-0410"}, "stations are"),
             ("station_records", {"station": "oven"}, "Missing: first, last"), ("lots", {"first": "L-0900", "last": "L-0950"}, "Lots run from L-0330"),
             ("lots", {"first": "abc", "last": "def"}, "Give lot numbers"), ("maintenance_log", {"asset": "oven"}, "Not known: asset"),
             ("read_truth", {}, "Unknown tool"), ("order_test", {"test": "x_ray", "lot": "L-0400"}, "tests are"),
             ("order_test", {"test": "metallography", "lot": "L-0999"}, "No retained bolts"), ("lots", {"first": 400, "last": 410}, "must be text")]
    for name, args, expect in wrong:
        assert expect in ep.call(name, args)["error"]
    assert ep.calls == len(wrong) and ep.pulls == 0 and ep.tests == 0 and not ep.done
    assert "error" in ep.call("lots", None)                                                 # no arguments at all


def test_the_call_limit_closes_the_investigation_without_a_report(episode):
    ep = episode(max_calls=3)
    for _ in range(2):
        assert "closed" not in ep.call("maintenance_log")
    assert "closed" in ep.call("maintenance_log") and ep.done and ep.report is None
    assert ep.call("maintenance_log") == {"error": "The investigation is closed."} and ep.calls == 3
    assert ep.result()["total"] == 0 and ep.result()["note"] == "No report was handed in"


def test_a_report_is_checked_before_it_is_taken(episode):
    ep = episode()
    good = {"cause": "bake_delay", "evidence": ["oven"], "hold_lots": ["L-0409 to L-0411", "L-0420"], "actions": ["alarm_on_wait"]}
    for change, expect in (({"cause": "gremlins"}, "Unknown cause"), ({"evidence": ["oven", "rumour"]}, "Not known in evidence: rumour"),
                           ({"actions": ["pray"]}, "Not known in actions"), ({"evidence": plant.SOURCES[:6]}, "at most 5 in evidence"),
                           ({"actions": list(plant.ACTIONS)[:5]}, "at most 4 in actions"), ({"hold_lots": ["the bad ones"]}, "Cannot read"),
                           ({"hold_lots": ["L-0500 to L-0600"]}, "is not a lot of this plant"), ({"hold_lots": ["L-0001 to L-9999"]}, "Cannot read")):
        assert expect in ep.call("submit_report", {**good, **change})["error"]
        assert not ep.done
    assert ep.call("submit_report", good) == {"received": True, "note": "Report received. The investigation is closed."}
    assert ep.done and ep.report["hold_lots"] == ["L-0409", "L-0410", "L-0411", "L-0420"]
    assert "score" not in text(ep.steps[-1]["result"]) and "total" not in text(ep.steps[-1]["result"])


def test_the_tool_list_is_valid_for_a_model(episode):
    names = [t["name"] for t in episode().tools]
    assert len(names) == len(set(names)) == 11 and names[-1] == "submit_report"
    for t in tools.SCHEMAS:
        spec = t["parameters"]
        assert spec["type"] == "object" and set(spec["required"]) <= set(spec["properties"]) and t["description"]
    assert set(tools.RUN) == set(names) - {"submit_report"}


def test_the_task_list_is_balanced_and_keeps_a_held_out_part():
    all_tasks = tasks.tasks()
    assert len(all_tasks) == 330 == len({t.id for t in all_tasks}) == len({t.seed for t in all_tasks})
    for level in (1, 2):
        for fault in plant.FAULTS:
            assert sum(t.fault == fault and t.level == level for t in all_tasks) == 15
            assert sum(t.fault == fault and t.split == "held_out" for t in all_tasks) == 6
    held = tasks.tasks(split="held_out")
    assert len(held) == 66 and {t.fault for t in held} == set(plant.FAULTS) and {t.level for t in held} == {1, 2}
    assert [t.fault for t in all_tasks[:7]] != [t.fault for t in all_tasks[7:14]], "the order of faults changes from block to block"
    assert tasks.task(5) == tasks.task(5) and [t.id for t in tasks.pick("0-2,9")] == ["fasteners-0000", "fasteners-0001", "fasteners-0002", "fasteners-0009"]


def test_a_task_number_never_changes_what_it_stands_for():
    """The set as first built comes first, with the faults, seeds and levels it had. Faults added since have their own blocks after it."""
    all_tasks = tasks.tasks()
    first, added = all_tasks[:210], all_tasks[210:]
    assert {t.fault for t in first} == set(plant.FAULTS) - set(plant.ADDED) and {t.fault for t in added} == set(plant.ADDED) and len(plant.ADDED) == 4
    assert [(t.id, t.fault, t.seed, t.level, t.split) for t in (first[0], first[3], first[8], first[209])] == [
        ("fasteners-0000", "wire_seam", 1000, 1, "train"), ("fasteners-0003", "thread_die_worn", 1003, 1, "train"),
        ("fasteners-0008", "wire_seam", 1008, 2, "train"), ("fasteners-0209", "furnace_dip", 1209, 2, "held_out")]
    assert (added[0].id, added[0].seed, added[0].level, added[0].split) == ("fasteners-0210", 1210, 1, "train") and added[-1].split == "held_out"
    assert [(t.id, t.fault, t.seed, t.level) for t in tasks.tasks(9, plant="tablets")[-1:]] == [("tablets-0008", "over_granulation", 5008, 2)]
    # The runs behind those numbers are the same too. What the added faults need recorded reads as normal on every lot of an older fault.
    scn = plant.build(1003, "thread_die_worn", 1)
    assert (scn["complaint"]["lot"], scn["truth"]["affected"][0], scn["truth"]["affected"][-1], scn["truth"]["unrelated"]["lots"][0]) == ("L-0417", "L-0410", "L-0418", "L-0415")
    assert all(plant.LIMITS[key][0] < l[key] < plant.LIMITS[key][1] for l in scn["world"]["lots"] for key in plant.NORMAL) and set(plant.NORMAL) == {"quench_oil_c", "current_a", "bake_c"}
    # Past the default set come more blocks, of every fault.
    more = [tasks.task(i) for i in range(330, 341)]
    assert {t.fault for t in more} == set(plant.FAULTS) and {t.level for t in more} == {1} and tasks.task(341).level == 2
