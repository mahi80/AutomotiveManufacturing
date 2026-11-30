# Manufacturing Workflow Data Programme

Licensing anonymised, real-world manufacturing workflows from manufacturers and suppliers. The records are turned into expert-verified training tasks and simulated environments for AI labs.

## Programme map

| Vertical | Status | Focus workflows | Documents |
|---|---|---|---|
| Manufacturing – Automotive | Active | 8D/CAPA, PFMEA and control plans, ECN, PPAP, maintenance | [Scope (MD)](docs/SCOPE.md) · [Scope (Word)](docs/Scope_Document.docx) |
| Manufacturing – Pharma | Planned | Deviations, CAPA, change control, batch record review, OOS/OOT investigations | – |
| Manufacturing – PLM | Planned | Engineering change (ECR/ECO), BOM management, CAD revision, configuration management | – |
| Manufacturing – Electronics / EMS | Planned | NPI, DFM reviews, AOI/ICT failure analysis, component obsolescence | – |
| Manufacturing – Process industries | Planned | Batch scheduling, process deviations, HAZOP actions, maintenance | – |

---

## Manufacturing – Automotive

**Status:** Active – vendor scope document ready

**Partners:** OEMs, Tier-1, Tier-2/3 suppliers (MSMEs), tool rooms, engineering services firms, retired experts

**Key workflows:** quality problem solving (NCR, 8D, CAPA), process engineering (PFMEA, control plans), inspection and SPC, engineering change, maintenance, production planning and supplier quality (PPAP)

**Documents**

| Document | Purpose |
|---|---|
| [docs/SCOPE.md](docs/SCOPE.md) | What we ask from automotive manufacturers and suppliers, how they benefit, governance, phases |
| [docs/Scope_Document.docx](docs/Scope_Document.docx) | Word version for sharing with vendors |

## Manufacturing – Pharma

**Status:** Planned

**Partners:** formulation and API manufacturers, CDMOs, QA/QC consultants

**Key workflows:** deviation and CAPA management, change control, batch manufacturing record review, OOS/OOT investigations, validation (IQ/OQ/PQ), audit responses

**Watch-outs:** GMP data integrity (ALCOA+), patient data must be excluded, and regulator-facing records are sensitive

## Manufacturing – PLM

**Status:** Planned

**Partners:** discrete manufacturers, engineering services firms, PLM implementation partners

**Key workflows:** ECR/ECO lifecycle, BOM management (EBOM to MBOM), CAD revision and release, configuration and variant management, change impact analysis

**Watch-outs:** product IP and customer-owned designs need strict exclusion, and the work must be kept separate from any employer or client PLM work

## Manufacturing – Electronics / EMS

**Status:** Planned

**Key workflows:** new product introduction, DFM/DFT reviews, AOI and in-circuit test failure analysis, component obsolescence and alternates, RMA analysis

## Manufacturing – Process industries

**Status:** Planned

**Key workflows:** batch scheduling, process deviations, HAZOP action tracking, shutdown and maintenance planning

---

## Building the Word documents

After editing a Markdown scope document, regenerate its Word version:

```bash
pandoc docs/SCOPE.md -o docs/Scope_Document.docx --reference-doc=docs/reference.docx
```
