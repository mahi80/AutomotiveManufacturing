import pytest

from fixtures import TRUTH, build
from bench.grader import grade
from qinv.agent.graph import build_graph
from qinv.grpo.select import QueryLibrary, select_best
from qinv.ledger.checker import check, unsupported
from qinv.ledger.models import Evidence, Ledger
from qinv.query.validator import QueryRejected, validate_sparql, validate_sql


def test_sql_validator_blocks_writes_and_unknown_tables():
    assert "LIMIT" in validate_sql("select * from complaints", {"complaints"}).upper()
    for bad in ["delete from complaints", "select * from complaints; drop table complaints", "select * from secrets"]:
        with pytest.raises(QueryRejected):
            validate_sql(bad, {"complaints"})


def test_sparql_validator():
    validate_sparql("SELECT ?b WHERE { ?b a <https://example.org/quality#Batch> }")
    with pytest.raises(QueryRejected):
        validate_sparql("DELETE WHERE { ?s ?p ?o }")


def test_evidence_checker_catches_wrong_value():
    db = build()
    from qinv.agent.tools.records import fetch_field
    led = Ledger()
    led.add(Evidence(claim_id="ok", claim="", record_type="complaints", record_id="QMEL:300001", field="batch_id", value="B07"))
    led.add(Evidence(claim_id="bad", claim="", record_type="complaints", record_id="QMEL:300001", field="batch_id", value="B99"))
    fails = check(led, lambda rt, rid, f: fetch_field(db, rt, rid, f))
    assert [f["claim_id"] for f in fails] == ["bad"]
    assert unsupported([{"text": "uncited claim", "cites": []}], led) == ["uncited claim"]


def test_investigation_finds_hidden_cause_and_scope():
    db = build()
    g = build_graph()
    cfg = {"configurable": {"thread_id": "t1", "db": db, "auto_approve_for_tests": True}}
    out = g.invoke({"case": {"complaint_id": "CMP-1"}}, cfg)
    score = grade(out, TRUTH)
    assert score["cause_match"] == 1.0
    assert score["lot_f1"] == 1.0
    assert score["evidence_valid"] == 1.0
    assert out["draft"]["D4_root_cause"][0]["cites"], "root cause must cite evidence"


def test_best_of_k_selection():
    db = build()
    gen = lambda k, t: ["delete from complaints", "select batch_id from complaints",
                        "select complaint_id, batch_id from complaints", "select * from nope"][:k]
    best = select_best(gen, db, {"complaint_id", "batch_id"}, k=4)
    assert best.sql.startswith("select complaint_id")
    assert QueryLibrary().add("which batch?", best)


@pytest.mark.parametrize("case", ["300001", "300002", "300003", "300004"])
def test_demo_plant_cases(case):
    from qinv.demo.plant import TRUTH as DEMO_TRUTH
    from qinv.demo.transform import demo_staging
    db = demo_staging()
    out = build_graph().invoke({"case": {"complaint_id": case}},
                               {"configurable": {"thread_id": case, "db": db, "auto_approve_for_tests": True}})
    s = grade(out, DEMO_TRUTH[case])
    assert s["cause_match"] == 1.0, (case, out["findings"])
    assert s["lot_f1"] == 1.0, (case, [l["batch_id"] for l in out["findings"]["scope"]])
    assert s["evidence_valid"] == 1.0
