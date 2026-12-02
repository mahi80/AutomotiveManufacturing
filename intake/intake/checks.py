"""Checks on a record after it is read: does it agree with itself?

A failed check means one of two things: the pipeline misread the file, or the plant's own record contradicts itself.
Both need a person, so a failed check sends the record to review. A note is worth knowing and blocks nothing.
"""
from __future__ import annotations

import datetime as dt
from typing import Any, Callable, Iterator, Optional

Check = tuple[str, bool, str, str]          # name, passed, level ("fail" or "note"), what was found


def _date(value: Any) -> Optional[dt.date]:
    return dt.date.fromisoformat(value) if isinstance(value, str) and value else value


def _order(name: str, earlier: Any, later: Any, first: str, second: str, level: str = "fail") -> Iterator[Check]:
    a, b = _date(earlier), _date(later)
    if a and b:
        yield name, a <= b, level, f"{first} {a.isoformat()}, {second} {b.isoformat()}"


def _needs(name: str, when: Any, data: dict, fields: list[str], reason: str, level: str = "fail") -> Iterator[Check]:
    if when:
        missing = [f.replace("_", " ") for f in fields if data.get(f) in (None, "", [])]
        yield name, not missing, level, f"{reason}; missing: {', '.join(missing)}" if missing else reason


def incoming_inspection(d: dict) -> Iterator[Check]:
    out_of_limits = []
    for n, r in enumerate(d.get("readings") or [], 1):
        lower, upper, values = r.get("lower"), r.get("upper"), r.get("values") or []
        if lower is not None and upper is not None:
            yield "limits in order", lower <= upper, "fail", f"row {n}: lower {lower:g}, upper {upper:g}"
        bad = [v for v in values if (lower is not None and v < lower) or (upper is not None and v > upper)]
        if bad:
            out_of_limits.append(n)
            said_ok = str(r.get("result") or "").strip().lower() in ("ok", "pass", "passed", "accepted")
            yield "verdict agrees with the readings", not said_ok, "fail", f"row {n} ({r.get('characteristic')}): {', '.join(f'{v:g}' for v in bad)} outside {lower if lower is not None else ''} to {upper if upper is not None else ''}, verdict '{r.get('result')}'"
    if d.get("readings"):
        accepted = str(d.get("decision") or "").strip().lower().startswith("accept")
        yield "decision agrees with the readings", not (accepted and out_of_limits), "fail", (
            f"accepted with readings outside the limits in row(s) {', '.join(map(str, out_of_limits))}" if out_of_limits else "no reading outside its limits")
    yield from _needs("decision recorded", True, d, ["decision"], "every delivery needs a decision", "note")


def supplier_car(d: dict) -> Iterator[Check]:
    yield from _order("reply date after issue", d.get("date_issued"), d.get("reply_due"), "issued", "reply due")
    yield from _order("closed after issue", d.get("date_issued"), d.get("closed_on"), "issued", "closed")
    yield from _needs("closed with cause and action", d.get("closed_on"), d, ["root_cause", "corrective_action"], "a closed request needs a root cause and a corrective action")
    if d.get("closed_on"):
        yield "closed only when accepted", d.get("accepted") is True, "fail", f"closed on {d['closed_on']}, answer accepted: {d.get('accepted')}"


def nonconformance(d: dict) -> Iterator[Check]:
    yield from _needs("customer told when product had shipped", d.get("shipped") is True, d, ["customer_told"], "nonconforming product had reached a customer")
    yield from _needs("closed with a cause", d.get("closed_by"), d, ["cause"], "a closed report needs a cause or a reference to one")
    decision = str(d.get("decision") or "").lower()
    if any(word in decision for word in ("sort", "rework", "repair")):
        yield from _needs("instruction for sorting or rework", True, d, ["instruction"], f"decision '{d.get('decision')}' needs a written instruction", "note")
    if d.get("quantity_accepted") is not None or d.get("quantity_scrapped") is not None:
        yield "result quantities are not negative", min(d.get("quantity_accepted") or 0, d.get("quantity_scrapped") or 0) >= 0, "fail", f"accepted {d.get('quantity_accepted')}, scrapped {d.get('quantity_scrapped')}"


def defect_log(d: dict) -> Iterator[Check]:
    checked, rejected = d.get("checked"), d.get("rejected")
    if checked is not None and rejected is not None:
        yield "rejects not more than checked", rejected <= checked, "fail", f"{rejected} rejected of {checked} checked"
    for name, field in (("rejects by defect add up", "by_defect"), ("rejects by position add up", "by_position")):
        if d.get(field) and rejected is not None:
            total = sum(d[field].values())
            yield name, total == rejected, "fail", f"{total} in the breakdown, {rejected} in total"


def warranty_return(d: dict) -> Iterator[Check]:
    yield from _order("analysed after receipt", d.get("received_on"), d.get("analysed_on"), "received", "analysed")
    yield from _order("reply after analysis", d.get("analysed_on"), d.get("reply_sent_on"), "analysed", "reply sent")
    confirmed = "confirm" in str(d.get("result") or "").lower()
    yield from _needs("confirmed fault has an 8D", confirmed, d, ["eight_d_no"], "a confirmed fault is worked through an 8D", "note")
    yield from _needs("safety effect has a lot", d.get("safety_effect") is True, d, ["lot"], "a return with a safety effect must be traced to its lot", "note")


def eight_d(d: dict) -> Iterator[Check]:
    yield from _order("containment after opening", d.get("opened_on"), d.get("containment_confirmed_on"), "opened", "containment confirmed")
    yield from _order("closed after opening", d.get("opened_on"), d.get("closed_on"), "opened", "closed")
    yield from _needs("closed with causes and verification", d.get("closed_on"), d, ["root_cause", "escape_cause", "corrective_actions", "verification"],
                      "a closed 8D needs the occurrence cause, the escape cause, the actions and their verification")
    actions = d.get("actions") or []
    if d.get("closed_on") and actions:
        open_ = [str(n) for n, a in enumerate(actions, 1) if not a.get("done")]
        late = [str(n) for n, a in enumerate(actions, 1) if a.get("done") and _date(a["done"]) > _date(d["closed_on"])]
        yield "no open action at closure", not open_ and not late, "fail", (
            f"closed on {d['closed_on']} with action(s) {', '.join(open_ + late)} not done by then" if open_ or late else f"all {len(actions)} actions done before closure")
    overdue = [str(n) for n, a in enumerate(actions, 1) if a.get("due") and a.get("done") and _date(a["done"]) > _date(a["due"])]
    if actions:
        yield "actions done by their due date", not overdue, "note", f"action(s) {', '.join(overdue)} done after the due date" if overdue else "none late"


CHECKS: dict[str, Callable[[dict], Iterator[Check]]] = {
    "incoming_inspection": incoming_inspection, "supplier_car": supplier_car, "nonconformance": nonconformance,
    "defect_log": defect_log, "warranty_return": warranty_return, "eight_d": eight_d,
}


def run(kind: str, data: dict) -> list[dict]:
    """Checks on the plain form of a record (dates as ISO text)."""
    return [{"name": name, "ok": bool(ok), "level": level, "detail": detail} for name, ok, level, detail in CHECKS[kind](data)]
