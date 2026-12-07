"""From records to graph: the graph holds what an agent's tools show, all of it and no more."""
from datetime import datetime

import pytest
from rdflib import Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF

from assay_env import tasks
from assay_env.episode import Episode
from sim import moulding as moulding_sim
from sim.core import clock

from assay_graph import PLANT as P, build, model
from assay_graph.reading import ask, episode, ranges
from conftest import TINY, tiny_records

HIDDEN = ("truth", "affected", "tolerated", "decisive", "root_cause", "assay_true", "latent_cracks", "at_customer", "unrelated")      # names only the simulator's answer key uses


def count(g, cls) -> int:
    return len(set(g.subjects(RDF.type, P[cls])))


def node(g, cls, identifier):
    (found,) = [s for s in g.subjects(DCTERMS.identifier, Literal(identifier)) if (s, RDF.type, P[cls]) in g]
    return found


def test_the_plant_clock_reads_back():
    for moment in (datetime(2026, 1, 5, 0, 0), datetime(2026, 1, 3, 9, 55), datetime(2025, 12, 14, 9, 52), datetime(2026, 1, 27, 8, 30)):
        assert model.when(clock(moment)) == moment
    with pytest.raises(ValueError):
        model.when("yesterday")


def test_the_limits_page_reads_ranges_and_one_sided_limits():
    limits, rules = model.limits_page([{"step": "a", "rule": "R", "limits": {"x": [1, 2], "y_max": 3, "z_min": 4}}, {"step": "b", "rule": "Q"}])
    assert limits == {"a": {"x": (1, 2), "y": (None, 3), "z": (4, None)}, "b": {}} and rules == {"a": "R", "b": "Q"}


@pytest.mark.parametrize("plant", build.IN_ENVIRONMENT)
def test_every_value_a_tool_shows_is_in_the_graph(plant, extracts):
    """Read the tools again, row by row, and look each value up in the graph."""
    extract = extracts[plant]
    g, ep = extract.graph, episode(tasks.task(extract.task, plant))
    lot_key = "lot" if plant == "fasteners" else "batch"
    named = {"lot", "batch", "at", "machine", "gauge", "plated_at", "bake_start", "equipment", "press", "instrument", "balance", "punch_set", "drug_substance_lot"}
    rows = values = rejects = 0
    for first, last in ranges(ep):
        for step in ep.kit.W.STATIONS:
            for row in ask(ep, "station_records", station=step, first=first, last=last):
                rows += 1
                response = node(g, "SegmentResponse", f"{row[lot_key]}.{step}")
                assert g.value(response, P.at).toPython() == model.when(row.get("at") or row["bake_start"])
                for key, shown in row.items():
                    if key not in named:
                        values += 1
                        obs = node(g, "Observation", f"{row[lot_key]}.{step}.{key}")
                        assert g.value(obs, P.about) == response
                        stored = g.value(obs, P.value)
                        assert (float(stored) == shown) if stored is not None else (str(g.value(obs, P.text)) == shown), (row, key)
        for step in (["wire", *ep.kit.W.STATIONS] if plant == "fasteners" else ["compression", "coating", "packing"]):
            for row in ask(ep, "reject_counts", station=step, first=first, last=last):
                for reason, shown in row["rejected"].items():
                    rejects += 1
                    assert g.value(node(g, "RejectCount", f"{row[lot_key]}.{step}.{reason}"), P["count"]).toPython() == shown
    assert rows == count(g, "SegmentResponse") and rejects == count(g, "RejectCount") and values > 1000
    lot_values = sum(len([v for v in lot.values.values() if v not in (None, "")]) for lot in extract.records.lots)
    samples = sum(len([v for v in s.values.values() if v not in (None, "")]) for s in extract.records.samples)
    assert count(g, "Observation") == values + lot_values + samples


def test_the_fastener_graph_has_the_whole_genealogy_and_the_logs(fasteners):
    g, ep = fasteners.graph, episode(tasks.task(3, "fasteners"))
    coils = ask(ep, "incoming_inspection")
    assert count(g, "MaterialLot") == 191 + len(coils) + len({c["heat"] for c in coils})
    bolt, coil = node(g, "MaterialLot", "L-0412"), node(g, "MaterialLot", coils[0]["coil"])
    assert g.value(g.value(bolt, P.derivedFrom), P.derivedFrom) is not None                       # bolt lot, coil, heat
    assert str(g.value(g.value(coil, P.derivedFrom), DCTERMS.identifier)) == coils[0]["heat"]
    assert count(g, "Event") == len(ask(ep, "maintenance_log")) + len(ask(ep, "tooling_log"))
    assert count(g, "Instrument") == len(ask(ep, "calibration_log")) == 6 and count(g, "Tool") == 2
    assert count(g, "TimingRule") == 1 and count(g, "Notification") == 1 and count(g, "Extract") == 1
    shipped = sum(1 for first, last in ranges(ep) for row in ask(ep, "lots", first=first, last=last) if row["shipped_to"])
    assert count(g, "Shipment") == shipped > 100


def test_the_tablet_graph_has_the_instruments_tools_and_supplier_results(tablets):
    g, ep = tablets.graph, episode(tasks.task(8, "tablets"))
    balance = node(g, "Instrument", "BAL-02")
    assert str(g.value(balance, P.asFound)) == "Within tolerance" and g.value(balance, P.installedOn) == node(g, "Unit", "BOOTH-1")
    assert g.value(balance, P.lastCalibrated).toPython() < tablets.records.as_of < g.value(balance, P.calibrationDue).toPython()
    dispensing = node(g, "SegmentResponse", "B-0360.dispensing")
    assert g.value(dispensing, P.usedAsset) == balance and g.value(dispensing, P.consumed) == g.value(node(g, "MaterialLot", "B-0360"), P.derivedFrom)
    press = node(g, "SegmentResponse", "B-0360.compression")
    assert (g.value(press, P.usedAsset), RDF.type, P.Tool) in g and float(g.value(g.value(press, P.usedAsset), P.usageLimit)) == 15.0
    materials = ask(ep, "materials_log")
    assert float(g.value(node(g, "Observation", f"{materials[0]['lot']}.assay_pct"), P.value)) == materials[0]["assay_pct"]
    assert str(g.value(node(g, "OperationsSegment", "granulation"), P.rule)) == "Add the validated quantity of binder and knead for the validated time"
    assert g.value(node(g, "OperationsSegment", "qc"), P.sequence).toPython() == 9 and count(g, "OperationsSegment") == 10
    # Receipt is a step with a rule of its own, and the specification a drug substance lot is released against is written on what is recorded about the lot.
    receipt = node(g, "OperationsSegment", "materials")
    assert g.value(receipt, P.sequence).toPython() == 1 and "meet its specification" in str(g.value(receipt, P.rule)) and g.value(receipt, P.doneOn) == node(g, "StorageZone", "materials-store")
    assay, dried = node(g, "ParameterSpecification", "drug-substance.assay_pct"), node(g, "ParameterSpecification", "drug-substance.loss_on_drying_pct")
    assert (float(g.value(assay, P.lowerLimit)), float(g.value(assay, P.upperLimit))) == (98.5, 101.0) and g.value(dried, P.lowerLimit) is None and float(g.value(dried, P.upperLimit)) == 0.5
    assert float(g.value(node(g, "ParameterSpecification", "qc.assay_pct"), P.lowerLimit)) == 95.0, "the tablet's own assay limits are another parameter's"


def test_the_moulding_graph_matches_the_twins_records(moulding):
    g, world = moulding.graph, moulding_sim.simulate()
    records = moulding_sim.records(world)
    assert count(g, "MaterialLot") == len(records["lots"]) + len(records["resins"])
    for lot in world["lots"]:
        shown = g.value(node(g, "Observation", f"{lot['lot']}.camera.rejects_pct"), P.value)
        assert abs(float(shown) - moulding_sim.totals(lot)["reject_pct"]) < 0.0001
    assert count(g, "Event") == len(records["service_log"]) + len(records["setting_changes"])
    mould = node(g, "Tool", "T-118")
    assert float(g.value(mould, P.usageLimit)) == moulding_sim.SERVICE_EVERY and g.value(mould, P.installedOn) == node(g, "WorkCell", "IM-4")
    assert count(g, "SegmentResponse") == 4 * len(records["lots"]) + sum(1 for lot in records["lots"] if lot["inspect"])


@pytest.mark.parametrize("plant", build.IN_ENVIRONMENT)
def test_the_hidden_answer_is_not_in_the_graph(plant):
    """One task for each fault. The graph is written from tool calls alone, so the answer key has no way in; this checks it anyway."""
    W = build.plants.get(plant)
    for task in tasks.one_of_each(plant):
        truth = Episode(task)._scn["truth"]
        text = build.turtle(build.extract(plant, task.number))
        for word in (*Episode(task).kit.W.CAUSES, *HIDDEN, truth["root_cause"]):
            assert word not in text, (task.id, word)
        assert "plant:simulated true" in text
    assert W.DESCRIPTION.plant == plant


def test_the_same_task_gives_the_same_graph():
    first, second = build.extract("tablets", 5), build.extract("tablets", 5)
    assert isomorphic(first, second) and build.turtle(first) == build.turtle(second)
    assert not isomorphic(first, build.extract("tablets", 6))


def test_what_cannot_be_built_says_why():
    records = tiny_records()
    records.lots[1].steps["make"].equipment = "M-9"
    with pytest.raises(KeyError, match="M-9"):
        model.graph(TINY, records)
    with pytest.raises(ValueError, match="one run"):
        build.records("moulding", 3)
    with pytest.raises(ValueError, match="Unknown plant"):
        build.records("bakery")
