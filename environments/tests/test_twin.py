"""The 3D twin's data: the web app must show what the simulators make, and the tablet story must hold together."""
import json
import re
from pathlib import Path

import pytest

from assay_env.plants import tablets as env_tablets      # importing assay_env puts twin/sim on the import path
from sim import core, export, fasteners, moulding, tablets

PLANTS = {"fasteners": fasteners, "moulding": moulding, "tablets": tablets}
DATA = Path(export.OUT)
WEB = DATA.parents[2]


def on_disk(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def world():
    return tablets.simulate()


@pytest.fixture(scope="module")
def snap(world):
    return tablets.snapshot(world)


# ---------- all three plants ----------

@pytest.mark.parametrize("name", PLANTS)
def test_the_web_app_shows_what_the_simulator_makes(name):
    module = PLANTS[name]
    world = module.simulate()
    snap = module.snapshot(world)
    export.check(module, world, snap)
    assert json.loads(json.dumps(snap, ensure_ascii=False)) == on_disk(name), "the web data is stale: run python -m sim.export in twin/sim"


@pytest.mark.parametrize("name", PLANTS)
def test_every_station_has_a_place_on_the_floor_and_a_machine(name):
    ids = [s["id"] for s in on_disk(name)["stations"]]
    layout = (WEB / "lib" / "plants" / "index.ts").read_text(encoding="utf-8")
    block = layout[layout.index(f'build("{name}"'):]
    block = block[:re.search(r'build\("|PLANT_LIST', block[10:]).start() + 10]
    machines = re.search(r"_MACHINES: Record<string, \(\) => ReactElement> = \{(.*?)\};", (WEB / "components" / "machines" / f"{name}.tsx").read_text(encoding="utf-8"), re.S)
    assert machines, "the machine list was not found"
    for station in ids:
        assert re.search(rf"\b{station}: \{{", block), f"{name}: no floor position for {station}"
        assert re.search(rf"\b{station}\b", machines.group(1)), f"{name}: no machine for {station}"


# ---------- the tablet plant's story ----------

def test_one_batch_fails_its_test_and_eleven_share_the_cause(world):
    truth, lots = world["truth"], {b["lot"]: b for b in world["lots"]}
    assert truth["cause"] == "over_granulation" and len(truth["affected"]) == 11
    low, high = tablets.LIMITS["kneading_s"]
    for b in lots.values():
        assert (b["kneading_s"] > high) == (b["lot"] in truth["affected"])            # the batch record shows it, and only on these batches
    failed = [b["lot"] for b in lots.values() if b["dissolution_pct"] < 80]
    assert failed == [world["complaints"][0]["lot"]] and failed[0] in truth["affected"]    # the laboratory catches one of them
    assert all(tablets.LIMITS["assay_pct"][0] <= b["assay_pct"] <= tablets.LIMITS["assay_pct"][1] for b in lots.values())
    assert tablets.rule_breaches(world) and [r["batch"] for r in tablets.rule_breaches(world)] == truth["affected"]


def test_the_affected_batches_are_spread_from_depot_to_laboratory(world):
    truth, lots = world["truth"], {b["lot"]: b for b in world["lots"]}
    where = [lots[lot]["status"] for lot in truth["affected"]]
    assert truth["at_customer"] == [lot for lot in truth["affected"] if lots[lot]["status"] == "Distributed"]
    assert len(truth["at_customer"]) == 4 and where.count("Released, in warehouse") == 3 and where.count("Under test") == 3
    assert where.count("On hold: out of specification") == 1
    assert all(lots[lot]["shipped_to"] for lot in truth["at_customer"])


def test_a_clean_plant_has_nothing_to_find():
    clean = tablets.simulate(fault="none")
    assert clean["truth"]["cause"] is None and not clean["truth"]["affected"] and not clean["complaints"]
    assert not tablets.rule_breaches(clean)
    with pytest.raises(ValueError):
        tablets.simulate(fault="worn_punches")              # the twin tells one story; the other faults live in the environment


def test_records_do_not_give_the_answer_away(world):
    out = json.dumps(tablets.records(world), ensure_ascii=False)
    for word in ("over_granulation", '"truth"', '"affected"', '"fault"', '"assay_true"', '"oos"', '"fixes"'):
        assert word not in out
    assert '"truth"' in json.dumps(tablets.records(world, include_truth=True))


def test_the_twin_flags_the_right_station_at_each_moment(snap):
    by_id = {s["id"]: s for s in snap["stations"]}
    assert list(by_id) == [s["id"] for s in tablets.STATIONS] and set(tablets.STEPS) < set(by_id) and snap["vision"] is None
    assert [m["night"] for m in snap["moments"]] == [False, True, False]
    flagged = [[sid for sid, s in by_id.items() if s["live"][m]] for m in range(3)]
    assert flagged == [[], ["granulation"], ["qc"]]
    assert [bool(by_id["granulation"]["alert"][m]) for m in range(3)] == [False, True, True] and by_id["qc"]["alert"][2]
    assert [bool(s["fpy"][0] is not None) for s in by_id.values()] == [sid in tablets.COUNTED for sid in by_id]
    risk = [by_id["granulation"]["fmea"]["s"] * o * by_id["granulation"]["fmea"]["d"] for o in by_id["granulation"]["fmea"]["o"]]
    assert risk[0] < risk[1] == risk[2] and risk[1] == max(s["fmea"]["s"] * s["fmea"]["o"][1] * s["fmea"]["d"] for s in by_id.values())
    assert snap["marks"][0] is None and [snap["marks"][m]["count"] for m in (1, 2)] == [4, 3]


def test_labels_in_the_scene_stay_short(snap):
    for s in snap["stations"]:
        assert len(s.get("tag", s["name"])) <= 16, f"{s['name']}: give it a shorter tag, long labels overlap on a phone"
        assert len(s.get("tag", "")) < len(s["name"])
        assert all(len(t["text"]) <= 20 for t in s["live"] if t)


def test_the_replayed_investigation_is_scored_by_the_scorer(world, snap):
    truth = world["truth"]
    run = {**tablets.EXAMPLE_RUN, "held": [lot for lot in truth["affected"] if lot != "B-0354"]}
    scored = core.score_run(truth, run)
    rows = snap["agent"]["score"]
    assert [r["got"] for r in rows] == [scored[k] for k in ("root", "evidence", "containment", "action", "efficiency")]
    assert sum(r["got"] for r in rows) == scored["total"] < 100 and scored["missed"] == ["B-0354"]
    assert {step["station"] for step in snap["agent"]["steps"]} <= {s["id"] for s in snap["stations"]}
    held = [row for row in snap["capa"]["containment"]["rows"] if row[-1] == "Held"]
    assert len(held) == 10 and len(snap["capa"]["containment"]["rows"]) == 11


def test_the_twin_and_the_environment_tell_the_same_story(world):
    truth = world["truth"]
    assert truth["cause"] in env_tablets.FAULTS
    assert truth["fixes"] == tablets.STORY_FIXES == env_tablets.FIXES["over_granulation"]
    decisive, _ = env_tablets.EVIDENCE["over_granulation"]
    assert decisive <= set(truth["supporting"])
    assert env_tablets.STATIONS is tablets.STEPS and tablets.LIMITS.items() <= env_tablets.LIMITS.items()        # one simulator under both
    assert set(env_tablets.LIMITS) - set(tablets.LIMITS) == {"binder_kg", "press_rpm"}, "the environment adds two ranges for faults the twin does not show"
    page = {row["step"]: row for row in env_tablets.PROCESS_LIMITS}
    assert [row for row in env_tablets.PROCESS_LIMITS if row["step"] in ("dispensing", "drying", "blending", "coating", "qc", "release")] == [
        row for row in tablets.PROCESS_LIMITS if row["step"] in ("dispensing", "drying", "blending", "coating", "qc", "release")]
    assert "binder_kg" not in next(row for row in tablets.PROCESS_LIMITS if row["step"] == "granulation")["limits"], "and leaves the twin's own page as it was"
    assert page["granulation"]["limits"]["kneading_s"] == [180, 240] and page["compression"]["limits"]["hardness_n"] == [80, 140] and "materials" in page


# ---------- the simulator's web service ----------

def test_the_service_serves_the_tablet_plant(world):
    testclient = pytest.importorskip("fastapi.testclient", reason="the web service needs fastapi; see twin/sim/requirements.txt")
    from sim.api import app
    client = testclient.TestClient(app, raise_server_exceptions=False)
    assert client.get("/health").json()["plants"] == list(PLANTS)
    records = client.get("/plants/tablets/records")
    assert records.status_code == 200 and "over_granulation" not in records.text and len(records.json()["batches"]) == len(world["lots"])
    assert len(client.get("/plants/tablets/breaches").json()) == 11
    assert client.get("/plants/tablets/twin").json() == on_disk("tablets")
    truth = world["truth"]
    perfect = {"cause": truth["cause"], "cited": truth["supporting"], "held": truth["affected"], "actions": truth["fixes"], "pulls": 6, "tests": 0}
    assert client.post("/plants/tablets/score", json=perfect).json()["total"] == 100
    assert client.post("/plants/tablets/score?fault=none", json=perfect).status_code == 400
    assert client.get("/plants/tablets/records?fault=worn_punches").status_code == 400
    assert [client.get(f"/plants/nowhere/{what}").status_code for what in ("records", "breaches", "twin")] == [404, 404, 404]
