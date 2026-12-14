# Quality investigation on SAP and Ignition

A proof-carrying investigation desk: it turns a plant's own quality records into an evidence-backed root
cause, the lots to hold, and an 8D draft that the plant's quality engineer approves. It sits beside SAP
and Ignition and reads from them; it never writes to them.

**Status, honestly:** this is the build skeleton. The core trust pieces run and are tested on a small
simulated plant (evidence ledger + checker, AST query validator, read-only sandbox, the LangGraph
investigation loop, best-of-K selection, grader). Nothing is connected to a real SAP system or Ignition
gateway. No AI model has been scored yet. The SAP pack lists standard tables; usage is confirmed per plant.

## How a case flows

```
complaint / warranty claim / NCR
  -> intake        resolve the case, trace the lot's genealogy, open the evidence ledger
  -> frame         3-6 competing hypotheses (one per station passed, incoming material, + LLM-proposed)
  -> plan          most discriminating test first (stations where the failing lot breached a limit)
  -> execute       run a typed read-only tool, write observations to the ledger, confirm/eliminate
       (loop until one cause is confirmed or the budget ends)
  -> verify        deterministic checker re-fetches every cited record; failures go back to plan
  -> scope         every lot that shares the confirmed condition, held or shipped, and the rule used
  -> draft         8D sections; every critical statement cites ledger claim ids
  -> approve       human interrupt: approve / edit / reject, written to a hash-chained log
```

The LLM proposes hypotheses and wording. It never computes an answer from memory and never sits in the
trust path: what is true is decided by the records and the checker.

## Repository layout

| Path | What it holds | Plan section |
|---|---|---|
| `packs/sap_quality/tables.yaml` | Standard SAP tables and fields we read (QMEL, QMFE, QMUR, QMSM, QALS, QAVE, QAMR, MCH1, MCHA, CHVW, AFKO, AFPO, MSEG, LIKP, LIPS, MARA, EQUI, warranty PNWTYH/PNWTYV) mapped to business names. Built once, reused at every plant | 4.2 |
| `packs/sap_quality/joins.yaml` | Standard joins: notification → defect → cause, lot → batch, order → batch, batch → delivery, batch where-used | 4.2 |
| `packs/ignition/tags.yaml` | How an Ignition UDT maps to a machine, its signals, limits and SAP equipment (phase 2) | 4.7 |
| `plants/<plant>/config.yaml` | Only what differs per plant: notification types, code catalogs, Z fields, lot link. Proposed by the discovery scan, approved by the quality engineer | 4.2 |
| `ontology/classes.yaml` | ISA-95-style classes and relations; the ontology is the data model | 4.3 |
| `src/qinv/ingest/` | `landing.py` file exports into staging (pilot 1) · `odata.py` read-only OData / CDS (later) · `ignition.py` tag history and alarms (phase 2). Never direct HANA SQL | 4.2 |
| `src/qinv/discovery/scan.py` | Fill rates, distinct values, Z fields, join hit rates: replaces "send us your data model" | 4.2 |
| `src/qinv/semantic/r2rml.py` | YAML → R2RML for Ontop (SPARQL → SQL over staging) | 4.3 |
| `src/qinv/query/` | `validator.py` AST checks with sqlglot / rdflib (SELECT/ASK only, allowed tables, LIMIT) · `sandbox.py` read-only run with row limit and timeout | 4.3 |
| `src/qinv/ledger/` | Evidence model `{claim_id → record_type, record_id, field, value}` and the deterministic checker | 4.1 |
| `src/qinv/agent/` | `state.py`, `graph.py` (LangGraph), `nodes/investigate.py`, `tools/records.py` (resolve_case, trace_genealogy, get_process_window, compare_lots, compute_scope, find_similar_cases) | 4.4 |
| `src/qinv/grpo/select.py` | Run-time best-of-K: K candidate queries, verifiable reward, group-relative advantage, good-query library | 4.4 |
| `train/grpo/` | Phase 2: SFT then GRPO training of our own small model, rewarded by the grader | 4.5 |
| `src/qinv/report/eightd.py` | 8D draft with cited statements | 4.4 |
| `src/qinv/api/app.py` | FastAPI: open case, decide; append-only hash-chained approval log | 4.6 |
| `bench/grader.py` | Cause match, lot F1, scope recall, evidence validity, reward. Same grader for Gate 0, blind replay, CI and training | 5 |
| `tests/` | A simulated fastener plant with a hidden oven fault; the graph must find it and scope all 8 lots | 5 |

## Build order, tied to the gates

| When | Build | Proves |
|---|---|---|
| Weeks 1-4 | Ledger + checker, validator, sandbox, investigation graph on simulated cases (done in skeleton); generate the 660-case bench into the same staging shape | Gate 0 set-up |
| Weeks 5-8 | Plug 2-3 rented models into `frame` and query generation; run the bench, record cases solved and cost per case | Gate 0: ≥60% solved |
| Weeks 6-12 | File-export intake for SAP reports and Excel; discovery scan; plant config approval screen; Quality X-ray report | Gate 1: ≥80% fields map without custom code |
| Months 4-6 | 8D review screen, approval log, blind replay of ≥30 closed cases per plant in CI | Gate 2: ≥70% top cause match, no unsupported critical claim |
| Months 7-9 | Read-only OData / CDS connector for the first paying SAP plant | Gate 3 |
| Phase 2 | Ignition adapter + 3D twin feed; catalog (DataHub Core) + lineage; SFT then GRPO on consented, verified traces | Gate 4 and beyond |

## What comes from earlier work

The CTO has built this path before: YAML → OWL / SHACL / R2RML, Ontop, a LangGraph pipeline, best-of-K
query selection and an SAP table dictionary. This repo rebuilds those ideas from scratch. No code is
copied from earlier projects until ownership is settled with counsel.

## Run

```bash
pip install -e ".[dev]"
pytest -q
```
