"""Shared set-up: the two demo plants, written once and read into a database in memory."""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intake import pipeline, samples  # noqa: E402
from intake.store import Store  # noqa: E402

PLANTS = {"DEMO-1": ("profiles/kit.yaml", "codebooks/demo-1.yaml"), "DEMO-2": ("profiles/demo-2.yaml", "codebooks/demo-2.yaml")}


# Set ASSAY_INTAKE_TEST_DB=mongodb://localhost:27017 to run every test against a real MongoDB instead of the one in memory.
# Each store then gets a database of its own, which is dropped when the test session ends.
SERVER = os.environ.get("ASSAY_INTAKE_TEST_DB", "").rstrip("/")
_made: list[Store] = []


def new_store(folder: Path) -> Store:
    store = Store(f"{SERVER}/assay_intake_test_{uuid.uuid4().hex[:10]}" if SERVER else "memory://", folder / "data")
    _made.append(store)
    return store


def load(inboxes: dict, folder: Path) -> Store:
    store = new_store(folder)
    for plant, (profile, codebook) in PLANTS.items():
        pipeline.run(inboxes[plant], plant, ROOT / profile, ROOT / codebook, store)
    return store


@pytest.fixture(scope="session", autouse=True)
def _drop_test_databases():
    yield
    if SERVER:
        for store in _made:
            store.client.drop_database(store.db.name)


@pytest.fixture(scope="session")
def inboxes(tmp_path_factory) -> dict:
    return samples.write(tmp_path_factory.mktemp("inbox"))


@pytest.fixture(scope="session")
def world() -> dict:
    """The simulated fastener plant the DEMO-2 files were written from: the independent source the tests compare with."""
    return samples.world()


@pytest.fixture(scope="session")
def loaded(inboxes, tmp_path_factory) -> Store:
    """Both plants read once. For tests that only look."""
    return load(inboxes, tmp_path_factory.mktemp("loaded"))


@pytest.fixture
def fresh(inboxes, tmp_path) -> Store:
    """Both plants read into a store of their own. For tests that change something."""
    return load(inboxes, tmp_path)


def one(store: Store, plant: str, kind: str, **data) -> dict:
    found = [r for r in store.records.find({"plant": plant, "record_type": kind}) if all(r["data"].get(k) == v for k, v in data.items())]
    assert len(found) == 1, f"{len(found)} {kind} records match {data}"
    return found[0]
