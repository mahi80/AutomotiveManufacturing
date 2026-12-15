"""Write what the twin shows to the web app, and check the story holds together.

Run:  python -m sim.export
The web app reads web/lib/plants/data/<plant>.json, so every number on screen
comes from a simulator run.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import backhoe, car, core, fasteners, moulding, steel, tablets, tractor

OUT = Path(__file__).resolve().parents[2] / "web" / "lib" / "plants" / "data"


def check(module, world: dict, snap: dict) -> None:
    truth = world["truth"]
    assert truth["affected"], "the fault affected no lots"
    assert world["complaints"] and world["complaints"][0]["lot"] in truth["affected"], "the complaint is not on an affected lot"
    assert len({s["id"] for s in snap["stations"]}) == len(snap["stations"])
    ids = {s["id"] for s in snap["stations"]}
    for claim in snap["claims"]:
        assert {stop["station"] for stop in claim["stops"]} <= ids
    assert {step["station"] for step in snap["agent"]["steps"]} <= ids and snap["capa"]["station"] in ids
    assert sum(r["of"] for r in snap["agent"]["score"]) == 100
    perfect = {"cause": truth["cause"], "cited": truth["supporting"], "held": truth["affected"], "actions": truth["fixes"], "pulls": 6, "tests": 0}
    assert core.score_run(truth, perfect)["total"] == 100, "a perfect run must score 100"
    clean = module.simulate(seed=world["seed"], fault="none")
    assert not clean["truth"]["affected"] and not clean["complaints"], "the plant must be clean when no fault is planted"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for module in (fasteners, moulding, tablets, steel, car, tractor, backhoe):
        world = module.simulate()
        snap = module.snapshot(world)
        check(module, world, snap)
        path = OUT / f"{module.PLANT}.json"
        path.write_text(json.dumps(snap, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        total = sum(r["got"] for r in snap["agent"]["score"])
        print(f"{module.PLANT}: {len(world['truth']['affected'])} affected lots, complaint on {world['complaints'][0]['lot']}, "
              f"example run scores {total}/100 -> {path.relative_to(OUT.parents[3])}")


if __name__ == "__main__":
    main()
