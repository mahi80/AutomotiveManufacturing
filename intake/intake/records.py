"""The standard records: what a plant's file is turned into, whatever it looked like when it arrived.

Each record type mirrors a format of the management system kit in qms-kit/, so the kit's own workbooks
are the first test files. A column or label that a plant has and the record lacks is kept with the record,
in its extras.

This slice has two record types for each family:

    supplier     incoming_inspection (F-47), supplier_car (F-48)
    in_process   nonconformance (F-18), defect_log (F-78)
    warranty     warranty_return (F-52), eight_d (F-21)
"""
from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass
from typing import Any, Optional

from pydantic import BaseModel, Field

REVIEW_BELOW = 0.8          # a field read with less confidence than this sends the record to a person


# ---------------------------------------------------------------------------------------------- rows
class Reading(BaseModel):
    """One characteristic that was measured or judged."""
    characteristic: Optional[str] = None
    special: Optional[str] = None
    lower: Optional[float] = None
    upper: Optional[float] = None
    unit: Optional[str] = None
    method: Optional[str] = None
    values: list[float] = Field(default_factory=list)
    result: Optional[str] = None
    remark: Optional[str] = None


class Action(BaseModel):
    """One action of a corrective action plan."""
    step: Optional[str] = None
    action: Optional[str] = None
    cause: Optional[str] = None
    owner: Optional[str] = None
    due: Optional[dt.date] = None
    done: Optional[dt.date] = None
    evidence: Optional[str] = None


# ---------------------------------------------------------------------------------------------- supplier
class IncomingInspection(BaseModel):
    """The check of one delivery of purchased material or parts."""
    report_no: Optional[str] = None
    date: Optional[dt.date] = None
    supplier: Optional[str] = None
    material: Optional[str] = None
    supplier_lot: Optional[str] = None
    quantity_received: Optional[str] = None
    order_no: Optional[str] = None
    our_lot: Optional[str] = None
    certificate: Optional[str] = None
    decision: Optional[str] = None
    decided_by: Optional[str] = None
    readings: list[Reading] = Field(default_factory=list)


class SupplierCar(BaseModel):
    """A corrective action request to a supplier, with the supplier's answer."""
    request_no: Optional[str] = None
    date_issued: Optional[dt.date] = None
    supplier: Optional[str] = None
    material: Optional[str] = None
    supplier_lot: Optional[str] = None
    quantity_affected: Optional[str] = None
    found_at: Optional[str] = None
    problem: Optional[str] = None
    requirement: Optional[str] = None
    effect: Optional[str] = None
    lot_decision: Optional[str] = None
    reply_due: Optional[dt.date] = None
    containment: Optional[str] = None
    root_cause: Optional[str] = None
    why_not_detected: Optional[str] = None
    corrective_action: Optional[str] = None
    accepted: Optional[bool] = None
    reviewed_by: Optional[str] = None
    closed_on: Optional[dt.date] = None


# ---------------------------------------------------------------------------------------------- in process
class Nonconformance(BaseModel):
    """One nonconformity found in the plant or reported back to it."""
    report_no: Optional[str] = None
    date: Optional[dt.date] = None
    shift: Optional[str] = None
    raised_by: Optional[str] = None
    found_at: Optional[str] = None
    part: Optional[str] = None
    lot: Optional[str] = None
    station: Optional[str] = None
    quantity_affected: Optional[str] = None
    requirement: Optional[str] = None
    defect: Optional[str] = None
    how_found: Optional[str] = None
    containment: Optional[str] = None
    shipped: Optional[bool] = None
    customer_told: Optional[str] = None
    decision: Optional[str] = None
    decided_by: Optional[str] = None
    instruction: Optional[str] = None
    quantity_accepted: Optional[int] = None
    quantity_scrapped: Optional[int] = None
    cause: Optional[str] = None
    corrective_action_ref: Optional[str] = None
    closed_by: Optional[str] = None


class DefectLog(BaseModel):
    """Rejects of one lot or one period at one station, by kind of defect and, where known, by position."""
    date: Optional[dt.date] = None
    shift: Optional[str] = None
    station: Optional[str] = None
    part: Optional[str] = None
    lot: Optional[str] = None
    checked: Optional[int] = None
    rejected: Optional[int] = None
    by_defect: dict[str, int] = Field(default_factory=dict)
    by_position: dict[str, int] = Field(default_factory=dict)
    remark: Optional[str] = None


# ---------------------------------------------------------------------------------------------- warranty
class WarrantyReturn(BaseModel):
    """One part or claim returned from a customer's plant or from the field."""
    received_on: Optional[dt.date] = None
    customer: Optional[str] = None
    claim_no: Optional[str] = None
    part: Optional[str] = None
    quantity: Optional[int] = None
    vehicle: Optional[str] = None
    fault_reported: Optional[str] = None
    lot: Optional[str] = None
    safety_effect: Optional[bool] = None
    analysed_on: Optional[dt.date] = None
    result: Optional[str] = None
    finding: Optional[str] = None
    eight_d_no: Optional[str] = None
    reply_sent_on: Optional[dt.date] = None


class EightD(BaseModel):
    """One problem worked through the eight disciplines."""
    number: Optional[str] = None
    opened_on: Optional[dt.date] = None
    source: Optional[str] = None
    customer: Optional[str] = None
    part: Optional[str] = None
    team_leader: Optional[str] = None
    problem: Optional[str] = None
    lots: Optional[str] = None
    where_found: Optional[str] = None
    containment: Optional[str] = None
    containment_confirmed_on: Optional[dt.date] = None
    root_cause: Optional[str] = None
    escape_cause: Optional[str] = None
    systemic_cause: Optional[str] = None
    corrective_actions: Optional[str] = None
    verification: Optional[str] = None
    documents_updated: Optional[str] = None
    lesson: Optional[str] = None
    closed_on: Optional[dt.date] = None
    actions: list[Action] = Field(default_factory=list)


# ---------------------------------------------------------------------------------------------- registry
@dataclass(frozen=True)
class RecordType:
    name: str
    family: str                   # supplier, in_process or warranty
    kit_format: str               # the kit format this record mirrors
    model: type[BaseModel]
    key: tuple[str, ...]          # fields that identify one record; empty means the place in the file identifies it
    required: tuple[str, ...]     # fields without which the record goes to review
    rows: Optional[str] = None    # name of the list of rows inside a form, if it has one
    row_model: Optional[type[BaseModel]] = None
    row_key: Optional[str] = None  # a row counts only when this column is filled: a row of the form's table, or of a register


TYPES = {t.name: t for t in [
    RecordType("incoming_inspection", "supplier", "F-47", IncomingInspection, ("report_no",), ("report_no", "date", "supplier", "supplier_lot"),
               rows="readings", row_model=Reading, row_key="characteristic"),
    RecordType("supplier_car", "supplier", "F-48", SupplierCar, ("request_no",), ("request_no", "date_issued", "supplier", "problem")),
    RecordType("nonconformance", "in_process", "F-18", Nonconformance, ("report_no",), ("report_no", "date", "defect", "decision")),
    RecordType("defect_log", "in_process", "F-78", DefectLog, ("date", "station", "lot"), ("lot", "checked", "rejected"), row_key="lot"),
    RecordType("warranty_return", "warranty", "F-52", WarrantyReturn, ("claim_no", "received_on", "lot"), ("received_on", "customer", "fault_reported"),
               row_key="received_on"),
    RecordType("eight_d", "warranty", "F-21", EightD, ("number",), ("number", "opened_on", "problem", "root_cause"),
               rows="actions", row_model=Action, row_key="action"),
]}


def record_id(plant: str, kind: str, data: dict, file_sha: str, place: str) -> str:
    """The same record read twice gets the same id: from its own number where it has one, else from where it stood in the file."""
    key = [str(data.get(k) or "") for k in TYPES[kind].key]
    basis = "|".join(key) if TYPES[kind].key and all(key) else f"{file_sha}|{place}"
    return hashlib.sha1(f"{plant}|{kind}|{basis}".encode()).hexdigest()[:16]


def to_plain(value: Any) -> Any:
    """Dates become ISO text, so that a record is the same in MongoDB, in JSON and on the screen."""
    if isinstance(value, dt.datetime):
        return value.date().isoformat() if value.time() == dt.time(0) else value.isoformat(timespec="minutes")
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: to_plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain(v) for v in value]
    return value


def json_schemas() -> dict[str, dict]:
    """JSON Schema of every record type, for database validators and for anyone who has to produce these records."""
    return {name: t.model.model_json_schema() for name, t in TYPES.items()}
