import pytest

from assay_env.verify import SOLVED_AT, SPARE, WEIGHTS, verify

TRUTH = {"cause": "bake_delay", "affected": ["L-0409", "L-0410", "L-0411", "L-0412"], "at_customer": ["L-0409", "L-0410"], "tolerated": ["L-0408"],
         "fixes": ["a", "b", "c"], "decisive": ["oven", "maintenance"], "supporting": ["oven", "maintenance", "plating", "test:fracture_analysis"]}
USED = {"pulls": 4, "tests": 0, "sources": {"complaint", "oven", "maintenance", "plating", "furnace", "tooling"}}
PERFECT = {"cause": "bake_delay", "evidence": ["oven", "maintenance"], "hold_lots": list(TRUTH["affected"]), "actions": ["a", "b", "c"]}


def score(used=None, **change):
    return verify(TRUTH, {**PERFECT, **change}, {**USED, **(used or {})})


def parts(s):
    return [s[k] for k in WEIGHTS]


def test_a_complete_report_scores_100():
    s = score()
    assert parts(s) == [40, 15, 20, 15, 10] and s["total"] == 100 and s["reward"] == 1.0 and s["solved"]
    assert sum(WEIGHTS.values()) == 100 and not (s["missed"] or s["needless"] or s["wrong_actions"] or s["weak_evidence"])


def test_no_report_scores_nothing():
    s = verify(TRUTH, None, USED)
    assert s["total"] == 0 and not s["solved"] and s["missed"] == TRUTH["affected"] and s["note"] == "No report was handed in"


def test_a_wrong_cause_loses_cause_evidence_and_efficiency_but_not_the_lots_held():
    s = score(cause="temper_low")
    assert parts(s) == [0, 0, 20, 15, 0] and not s["solved"]


def test_the_right_cause_earns_nothing_until_it_is_shown():
    assert parts(score(evidence=[])) == [0, 0, 20, 15, 0]
    assert parts(score(evidence=["complaint", "lots", "control_plan"])) == [0, 0, 20, 15, 0]
    half = score(evidence=["oven"])                                          # the breach, but not why it happened
    assert parts(half) == [20, 8, 20, 15, 10] and half["solved"] is False
    assert parts(score(evidence=["oven", "maintenance", "complaint", "lots"])) == [40, 15, 20, 15, 10]


def test_a_source_counts_only_if_it_was_pulled():
    s = score(used={"sources": {"complaint", "oven"}})
    assert s["root"] == 20 and s["evidence"] == 4 and s["weak_evidence"] == ["maintenance"]
    assert parts(score(used={"sources": {"complaint"}})) == [0, 0, 20, 15, 0]


def test_citing_what_does_not_bear_on_the_cause_costs_evidence_points():
    assert score(evidence=["oven", "maintenance", "plating"])["evidence"] == 15       # also supports it
    padded = score(evidence=["oven", "maintenance", "furnace"])
    assert padded["root"] == 40 and padded["evidence"] == 10 and padded["weak_evidence"] == ["furnace"]
    assert score(evidence=["oven", "maintenance", "furnace", "tooling"])["evidence"] == 8
    for extra in ("furnace", "tooling", "chemistry"):
        assert score(evidence=["oven", "maintenance", extra])["total"] < 100


def test_a_lot_left_at_a_customer_costs_far_more_than_one_left_in_the_store():
    at_customer, in_store = score(hold_lots=TRUTH["affected"][1:]), score(hold_lots=TRUTH["affected"][:3])
    assert at_customer["containment"] == 12 and at_customer["missed"] == ["L-0409"] and not at_customer["solved"]
    assert in_store["containment"] == 15 and in_store["total"] == 95 and not in_store["solved"], "a lot missed in the store ships next"
    assert score(hold_lots=[])["containment"] == 0


def test_holding_lots_for_no_reason_costs_a_point_each_except_lots_worth_holding():
    assert score(hold_lots=TRUTH["affected"] + ["L-0408"])["containment"] == 20
    wide = score(hold_lots=TRUTH["affected"] + ["L-0408", "L-0413", "L-0414", "L-0415"])
    assert wide["containment"] == 17 and wide["needless"] == ["L-0413", "L-0414", "L-0415"]
    assert score(hold_lots=[f"L-{n:04d}" for n in range(330, 521)])["containment"] == 0


def test_wrong_actions_cost_and_picking_everything_earns_nothing():
    assert score(actions=["a"])["action"] == 5 and score(actions=["a", "b"])["action"] == 10
    assert score(actions=["a", "b", "c", "x"])["action"] == 10 and score(actions=["a", "x", "y", "z"])["action"] == 0
    assert score(actions=[])["action"] == 0 and score(actions=["x"])["wrong_actions"] == ["x"]


@pytest.mark.parametrize("pulls,tests,points", [(0, 0, 10), (6, 0, 10), (7, 0, 9), (9, 0, 9), (10, 0, 8), (15, 0, 7), (4, 1, 8), (4, 3, 4), (30, 2, 0), (4, 9, 0)])
def test_pulls_and_tests_cost_efficiency(pulls, tests, points):
    assert score(used={"pulls": pulls, "tests": tests})["efficiency"] == points


def test_solved_needs_the_cause_every_affected_lot_and_a_sound_report():
    assert score(actions=[], evidence=["oven", "maintenance"])["solved"]                     # 85: cause, proof and containment
    assert score(hold_lots=TRUTH["affected"] + ["L-0413"])["solved"], "one lot too many is still solved"
    assert not score(hold_lots=TRUTH["at_customer"])["solved"], "the customer is safe but two affected lots are still in the store"
    thin = score(actions=[], evidence=["oven"])                                              # every lot held, cause half shown, no actions
    assert thin["total"] < 80 and not thin["solved"]
    assert not score(cause="temper_low")["solved"]


def test_a_hold_far_wider_than_the_fault_is_not_a_solution():
    """Recalling every lot misses none. With no limit on lots held for no reason, that counted as solved at exactly the pass mark."""
    spare = [f"L-{n:04d}" for n in range(413, 413 + SPARE)]
    assert SPARE == 2 and score(hold_lots=TRUTH["affected"] + spare)["solved"], "a lot either side of the run is a careful hold"
    assert score(hold_lots=TRUTH["affected"] + ["L-0408"] + spare)["solved"], "a lot worth holding does not count against it"
    one_more = score(hold_lots=TRUTH["affected"] + spare + ["L-0420"])
    assert one_more["total"] == 97 and len(one_more["needless"]) == SPARE + 1 and not one_more["solved"]
    everything = score(hold_lots=[f"L-{n:04d}" for n in range(330, 521)])
    assert parts(everything) == [40, 15, 0, 15, 10] and everything["total"] == SOLVED_AT and not everything["missed"] and not everything["solved"]
