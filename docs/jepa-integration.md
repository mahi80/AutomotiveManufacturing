# JEPA integration plan (proposed)

This is a future integration plan, not an implemented feature. The standalone model project is [Manufacturing_Jepa](https://github.com/mahi80/Manufacturing_Jepa).

## Why consider it

The platform already has engineering / PLM workflows (ECO impact, BOM comparison, drawing checks, GD&T-related material-wastage checks, cited engineering search and design-review gates), plus document intake and a plant twin. A representation-learning service could improve candidate discovery across these records.

## Recommended first use cases

1. Similar engineering drawing / part retrieval across formats and title-block variations.
2. Revision-family and region retrieval to help engineers find comparable pages and prior review evidence.
3. ECO impact candidate discovery across drawings, BOMs, process plans, FMEA, control plans and inspection history.
4. Design-review preparation: retrieve similar past issues, specifications and lessons learned.
5. Inspection-image / defect-case retrieval linked to confirmed NCR and 8D records.
6. Later: station-linked camera, machine time-series and video representations for plant-twin investigations.

## Boundary: JEPA is not a drawing checker

JEPA ranks similar representations. It must not be treated as a CAD kernel, OCR / GD&T parser, tolerance calculator, revision-diff authority, root-cause oracle or release approver.

- Existing OCR / drawing checks remain in place.
- Exact dimension, symbol, datum, material and tolerance checks remain deterministic and traceable.
- BOM where-used and effectivity logic remain authoritative for ECO impact.
- Quality evidence is re-read by the host evidence checker.
- Engineers retain all design, quality and production sign-off authority.
- No automated write-back to SAP, MES, PLCs or PLM.

## Proposed integration

- Keep Manufacturing_Jepa as a separate Rust + Candle workspace and inference service.
- Existing FastAPI intake / engineering services provide normalized, permission-checked inputs.
- First train an image JEPA on synthetic and rights-cleared drawing pages.
- Add text and typed engineering metadata, then inspection images.
- Return embeddings / ranked candidates with source record, revision, page / region coordinates, model version and provenance.
- Host FastAPI re-checks tenant and document ACLs, fetches source evidence, applies deterministic rules and presents candidates to the engineer.
- Reuse host persistence / access controls initially; do not introduce a second system of record.

## Delivery gates

| Gate | Deliverable | Exit criteria |
|---|---|---|
| M0 | Drawing / ECO / BOM / FMEA / inspection data audit | Rights, provenance, ACLs and stable IDs agreed |
| M1 | Candle image JEPA | CPU tests, GPU training smoke test, no collapse |
| M2 | Drawing similarity retrieval | Recall@10 / MRR beat metadata + OCR baseline on held-out part families |
| M3 | Text + structured metadata | Better cross-modal retrieval without revision leakage |
| M4 | ECO / design-review integration | Engineer confirms useful candidates; deterministic checks unchanged |
| M5 | Inspection-image retrieval | Better held-out similar-defect retrieval |
| M6 | Plant temporal representations | Better retrieval on unseen simulator seeds / closed cases |
| M7 | Shadow pilot | Security, quality, latency and engineer acceptance sign-off |

## Evaluation

Compare against part-number / revision search, OCR + BM25, existing cited engineering search and generic image embeddings. Measure Recall@1/5/10, MRR, nDCG@10, true affected-record recall, false candidate rate, false unchanged rate, engineer review time, p95 latency and cross-tenant isolation.

A falling JEPA loss is not sufficient evidence of product value.

## Security and IP

Customer drawings and CAD are customer IP. Do not commit them to Git or use them for cross-tenant training by default. Embeddings inherit source ACLs and retention / deletion rules. Every model dataset must record provenance and license. Similarity is not proof.

## Implementation backlog

- [ ] Audit drawing / CAD formats, source systems and permission boundaries.
- [ ] Define page / region / revision manifest and stable identifiers.
- [ ] Create synthetic engineering drawing corpus.
- [ ] Build Candle image JEPA baseline in Manufacturing_Jepa.
- [ ] Add embedding export with source provenance.
- [ ] Benchmark against current OCR / metadata engineering search.
- [ ] Add text and structured metadata encoders.
- [ ] Add tenant-aware retrieval adapter to FastAPI.
- [ ] Add engineer feedback and held-out evaluation set.
- [ ] Add inspection-image retrieval.
- [ ] Explore time-series / video only after drawing use cases pass their gates.
