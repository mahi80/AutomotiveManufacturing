import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from assay_graph import build, check, model, tools                             # noqa: E402
from assay_graph.model import Description, Equipment, Event, Instrument, Lot, Material, Notice, Parameter as P, Records, Sample, Segment, Step, Tool   # noqa: E402

T0 = datetime(2026, 1, 5, 6, 0)

# A plant small enough to read in one look: two steps, two lots, one of everything else.
TINY = Description(
    plant="tiny", site="Tiny plant", product="widget",
    equipment=(Equipment("hall", "Hall", "Area"), Equipment("line", "Line", "ProductionLine", "hall"),
               Equipment("M-1", "Machine M-1", "WorkCell", "line"), Equipment("T-1", "Test bench T-1", "WorkCell", "line"),
               Equipment("stores", "Stores", "Area"), Equipment("store", "Store", "StorageZone", "stores")),
    segments=(Segment("make", "Making", "M-1", (P("temp_c", "Temperature", "Cel", limits=(180, 220)), P("check", "Guard check", kind="check", expected="Done"))),
              Segment("test", "Testing", "T-1", (P("strength_n", "Strength", "N", "test", limits=(50, None)),))),
    materials=(Material("widget", "Widgets"), Material("rod", "Steel rod", (P("certificate", "Certificate", kind="check", expected="Checked"),))),
    waits=(("make", "test", 2.0),),
)


def tiny_records() -> Records:
    def lot(name, hour, temp=200, strength=60, wait=1.0):
        made = T0 + timedelta(hours=hour)
        tested = made + timedelta(hours=wait)
        return Lot(name, "widget", derived_from=["R-1"], made_for="Customer A", status="Shipped", shipped=("Customer A", tested + timedelta(hours=3)),
                   steps={"make": Step(made, {"temp_c": temp, "check": "Done"}, started=made - timedelta(minutes=30), consumed=["R-1"], assets=["DIE-1"]),
                          "test": Step(tested + timedelta(minutes=20), {"strength_n": strength}, started=tested, assets=["G-1"])},
                   rejects={"make": {"Burr": 3, "Crack": 0}})
    return Records(
        name="tiny-1", as_of=T0 + timedelta(days=2),
        lots=[Lot("R-1", "rod", supplier="Supplier S", received=T0 - timedelta(days=1), values={"certificate": "Checked"}), lot("W-1", 1), lot("W-2", 3)],
        rules={"make": "Hold the temperature", "test": "Test every lot"},
        tools=[Tool("DIE-1", "Die", "M-1", 1000.0, "{parts}")],
        instruments=[Instrument("G-1", "Force gauge", ["test"], T0 + timedelta(days=30), interval_days=90, last=T0 - timedelta(days=60), as_found="Within tolerance", on="T-1")],
        events=[Event("Planned work", T0 + timedelta(hours=2), "Guard adjusted", equipment="M-1", started=T0 + timedelta(hours=1, minutes=30)),
                Event("Tool change", T0 + timedelta(hours=5), "Die changed", equipment="M-1", asset="DIE-1", usage=900.0)],
        samples=[Sample("M-1", "make", T0 + timedelta(hours=4), {"temp_c": 190})],          # a check of the machine itself, between lots
        parties={"Customer A": "Customer", "Supplier S": "Supplier"},
        notice=Notice("Customer complaint", "Customer A", "W-2", T0 + timedelta(days=2), "Two widgets broke"),
    )


@pytest.fixture
def tiny():
    """A fresh graph of the tiny plant, safe to change."""
    return model.graph(TINY, tiny_records())


class Extract:
    """One real extract with its checks, worked out once and shared by every test that reads it."""

    def __init__(self, plant, task=None):
        self.plant, self.task = plant, task
        self.description, self.records = build.records(plant, task)
        self.graph = model.graph(self.description, self.records)
        self._structure = self._rules = self._desk = None

    @property
    def structure(self):
        if self._structure is None:
            self._structure = check.structure(self.graph)
        return self._structure

    @property
    def rules(self):
        if self._rules is None:
            self._rules = check.rules(self.graph)
        return self._rules

    @property
    def desk(self):
        """The extract as an agent's tools see it."""
        if self._desk is None:
            self._desk = tools.Desk(self.graph, self.rules)
        return self._desk


@pytest.fixture(scope="session")
def tablets():
    return Extract("tablets", 8)             # kneading beyond the validated time, level 2


@pytest.fixture(scope="session")
def fasteners():
    return Extract("fasteners", 3)           # a thread-rolling die run past its life


@pytest.fixture(scope="session")
def moulding():
    return Extract("moulding")               # the run the twin shows


@pytest.fixture(scope="session")
def extracts(tablets, fasteners, moulding):
    return {"tablets": tablets, "fasteners": fasteners, "moulding": moulding}
