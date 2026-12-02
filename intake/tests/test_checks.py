from intake import checks


def failed(kind, data):
    return [c["name"] for c in checks.run(kind, data) if not c["ok"] and c["level"] == "fail"]


def noted(kind, data):
    return [c["name"] for c in checks.run(kind, data) if not c["ok"] and c["level"] == "note"]


def test_incoming_inspection_readings_against_limits_verdict_and_decision():
    row = {"characteristic": "Diameter", "lower": 8.95, "upper": 9.05, "values": [9.0, 9.06], "result": "OK"}
    assert failed("incoming_inspection", {"decision": "Accepted", "readings": [row]}) == ["verdict agrees with the readings", "decision agrees with the readings"]
    assert failed("incoming_inspection", {"decision": "Rejected", "readings": [{**row, "result": "Not OK"}]}) == []
    assert failed("incoming_inspection", {"decision": "Accepted", "readings": [{**row, "values": [9.0, 9.05]}]}) == []
    assert failed("incoming_inspection", {"decision": "Accepted", "readings": [{"lower": None, "upper": 600, "values": [601], "result": "OK"}]}) != []
    assert failed("incoming_inspection", {"readings": [{**row, "lower": 9.05, "upper": 8.95, "values": []}]}) == ["limits in order"]
    assert noted("incoming_inspection", {"readings": []}) == ["decision recorded"]


def test_supplier_request_dates_and_closure():
    base = {"date_issued": "2026-05-06", "reply_due": "2026-05-20", "closed_on": "2026-07-02", "root_cause": "x", "corrective_action": "y", "accepted": True}
    assert failed("supplier_car", base) == []
    assert failed("supplier_car", {**base, "reply_due": "2026-05-01"}) == ["reply date after issue"]
    assert failed("supplier_car", {**base, "root_cause": None}) == ["closed with cause and action"]
    assert failed("supplier_car", {**base, "accepted": False}) == ["closed only when accepted"]
    assert failed("supplier_car", {"date_issued": "2026-05-06"}) == []


def test_nonconformance_customer_told_when_shipped():
    assert failed("nonconformance", {"shipped": True}) == ["customer told when product had shipped"]
    assert failed("nonconformance", {"shipped": True, "customer_told": "Customer B, 7 Jan"}) == []
    assert failed("nonconformance", {"shipped": False}) == []
    assert failed("nonconformance", {"closed_by": "Quality head"}) == ["closed with a cause"]
    assert noted("nonconformance", {"decision": "Sort"}) == ["instruction for sorting or rework"]


def test_reject_record_counts_add_up():
    good = {"checked": 900, "rejected": 59, "by_defect": {"Short shot": 17, "Burn mark": 27, "Flash": 12, "Other": 3}, "by_position": {"1": 5, "2": 7, "3": 33, "4": 14}}
    assert failed("defect_log", good) == []
    assert failed("defect_log", {**good, "rejected": 60}) == ["rejects by defect add up", "rejects by position add up"]
    assert failed("defect_log", {"checked": 10, "rejected": 11}) == ["rejects not more than checked"]


def test_warranty_return_dates_in_order_and_notes():
    base = {"received_on": "2026-03-09", "analysed_on": "2026-03-11", "reply_sent_on": "2026-03-13", "result": "Fault confirmed", "eight_d_no": "8D-1", "safety_effect": True, "lot": "L-1"}
    assert failed("warranty_return", base) == [] and noted("warranty_return", base) == []
    assert failed("warranty_return", {**base, "analysed_on": "2026-03-01"}) == ["analysed after receipt"]
    assert noted("warranty_return", {**base, "eight_d_no": None, "lot": None}) == ["confirmed fault has an 8D", "safety effect has a lot"]


def test_eight_d_closure_needs_causes_verification_and_finished_actions():
    base = {"opened_on": "2026-01-08", "containment_confirmed_on": "2026-01-09", "closed_on": "2026-04-13", "root_cause": "a", "escape_cause": "b", "corrective_actions": "c",
            "verification": "d", "actions": [{"due": "2026-01-30", "done": "2026-01-28"}]}
    assert failed("eight_d", base) == []
    assert failed("eight_d", {**base, "verification": None}) == ["closed with causes and verification"]
    assert failed("eight_d", {**base, "actions": [{"due": "2026-01-30", "done": None}]}) == ["no open action at closure"]
    assert failed("eight_d", {**base, "actions": [{"due": "2026-01-30", "done": "2026-05-01"}]}) == ["no open action at closure"]
    assert noted("eight_d", {**base, "actions": [{"due": "2026-01-30", "done": "2026-02-02"}]}) == ["actions done by their due date"]
    assert failed("eight_d", {"opened_on": "2026-01-08", "closed_on": "2026-01-01", "root_cause": "a", "escape_cause": "b", "corrective_actions": "c", "verification": "d"}) == ["closed after opening"]
    assert failed("eight_d", {"opened_on": "2026-01-08"}) == []
