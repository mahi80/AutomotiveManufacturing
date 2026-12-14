# Assay – Verified Industrial Know-How

### Working prototype: investigation desk + 3D twin

[`investigation/`](investigation/) holds the build: an SAP quality pack, a LangGraph investigation loop that
tests competing causes, an evidence ledger that re-checks every cited record, and an 8D draft a quality
engineer approves. It runs on a simulated plant whose records are shaped like SAP tables (QMEL, AFRU,
MSEG, QALS, LIPS…) and Ignition tag history. Hosted on Render behind Google sign-in, with the 3D twin at
`/twin`; see [investigation/DEPLOY.md](investigation/DEPLOY.md) and
[investigation/docs/architecture.md](investigation/docs/architecture.md).

### For pharma quality heads

https://github.com/user-attachments/assets/e90026e0-42eb-4da0-a24e-ab24c96ac38d

*1 min 21 s, with voice-over. A digital twin of a tablet plant: a dissolution failure traced back to its cause, the batches to hold, and what we ask of partners. Turn the sound on. If the player does not load, open [the video file](docs/media/assay-for-pharma.mp4).*

### For automotive component plants

https://github.com/user-attachments/assets/f423b075-e22a-4c61-b320-cb4def5e464b

*1 min 31 s, with voice-over. A digital twin of a fastener plant: cracked bolts traced back to the baking oven, the lots to hold, a moulding plant, and what partner plants get. Turn the sound on. If the player does not load, open [the video file](docs/media/assay-for-auto.mp4).*

### For plants that run Ignition

https://github.com/user-attachments/assets/650ac351-56dd-4a9c-8c1c-59a37754ec22

*1 min 20 s, with voice-over. How a plant's Ignition tags, tag history and alarms would feed the twin through a read-only adapter, and the oven fault traced through that history to the lots to hold. Turn the sound on. If the player does not load, open [the video file](docs/media/ignition-twin.mp4). The plant is simulated, the tag names are illustrative, and the Ignition adapter is designed but not yet connected to a live gateway.*

*Everything shown is simulated. The first overview, for AI labs and investors, is [here](docs/media/assay-overview.mp4).*

![Status: pre-launch](https://img.shields.io/badge/status-pre--launch-f59e0b) ![Simulator: Python 3.12+](https://img.shields.io/badge/simulator-Python%203.12%2B-3776ab) ![Twin: Next.js and Three.js](https://img.shields.io/badge/twin-Next.js%20%2B%20Three.js-111827) ![Data in this repository: simulated](https://img.shields.io/badge/data%20in%20this%20repository-simulated-64748b)

Assay turns the real work records of manufacturers and regulated operators (quality investigations, corrective actions, audits, deviations and change controls) into expert-verified datasets, simulated work environments and evaluations for AI labs. It then sells AI copilots built on the same knowledge back to the manufacturers who supply the records.

*Assay is a working name, pending trademark and domain checks.*

## What is in this repository

| Area | What it is | Start here |
|---|---|---|
| **Virtual plant twin** | Three simulated plants: fasteners, injection moulding and pharma tablets. Each writes realistic quality records, hides one fault, scores an investigation of it and shows everything in 3D | [twin/README.md](twin/README.md) |
| **Management system kit** | A documentation kit for IATF 16949, ISO 9001 and ISO 14001 as one system: manual, policies, system procedures, operating procedures for the two simulated automotive plants, and Excel formats | [qms-kit/README.md](qms-kit/README.md) |
| **Intake pipeline** | Takes a plant's quality files as they come (Excel, Word, PDF, and scans read by a vision model) and turns them into standard records at the plant: supplier quality, in-process defects, complaints and warranty. Keeps the place of every value, codes names, numbers and dates with the plant's code book, links records into cases, and has a review page | [intake/README.md](intake/README.md) |
| **Environments for AI agents** | Two simulated plants as tasks a model can be trained and tested on: a fastener plant (customer complaints) and a pharma tablet plant (out-of-specification results and market complaints). 15 hidden faults drawn by seed, tools to pull records and order laboratory tests, a scorer built to resist shortcuts, 660 tasks, baseline agents and a runner for any OpenAI-style model endpoint | [environments/README.md](environments/README.md) |
| **Plant graph** | One model for the records of any plant, in the terms of ISA-95, written as RDF. The three simulated plants are mapped into it. SHACL shapes act as a data-quality gate and check each plant's rules from limits held in the graph. SPARQL questions trace a lot, walk its genealogy and list the lots that share its conditions. The agent environment can offer the graph to an agent as two more tools | [graph/README.md](graph/README.md) |
| **Partner programme** | What manufacturers supply, what they get back, and the protections in every agreement | [docs/PARTNER_PROFILES.md](docs/PARTNER_PROFILES.md) |
| **Scope documents** | What we ask from automotive and pharma manufacturers, with governance and phases | [docs/SCOPE.md](docs/SCOPE.md), [docs/pharma/SCOPE.md](docs/pharma/SCOPE.md) |
| **Master plan and growth model** | Business, products, market, milestones and the 5-year model | [docs/INVESTOR_BRIEF.md](docs/INVESTOR_BRIEF.md), [docs/growth_model.py](docs/growth_model.py) |
| **Research** | Standards and record types, sector by sector | [research/](research/) |

## Run the twin

```bash
cd twin/web && npm install && npm run dev      # http://localhost:3000
```

The simulator, its API and the camera feed are optional. See [twin/README.md](twin/README.md).

## Run the intake pipeline

```bash
cd intake && pip install -r requirements.txt && python -m intake demo --serve      # http://127.0.0.1:8000
```

This reads the test files of two demo plants into memory and opens the review page. See [intake/README.md](intake/README.md).

## Run the environment

```bash
cd environments && python -m assay_env brief --plant tablets --task 8 && python -m assay_env gate
```

The first command shows what an agent is told and the tools it has, here for an out-of-specification result in the tablet plant. The second runs the reference solvers and the cheats over all 660 tasks of both plants. Nothing to install. See [environments/README.md](environments/README.md).

## Run the plant graph

```bash
cd graph && pip install -r requirements.txt
python -m assay_graph check --plant tablets --task 8 && python -m assay_graph contain --plant tablets --task 8
```

The first command builds the graph of the same tablet investigation, runs the data-quality gate over it and lists the records that break one of the plant's rules. The second lists the batches that went through the granulator while its timer card was faulty, and where each one is now. See [graph/README.md](graph/README.md).

![The moulding plant during a scrap spike](docs/media/assay-overview.gif)

## Status

| Piece | State |
|---|---|
| Plant simulators (fasteners, moulding, tablets): records, hidden fault, rule checks | Working, on simulated data. The tablet plant's specification and validated ranges are made up |
| Investigation scorer and HTTP API | Working |
| 3D twin of the three plants with yield, FMEA, CAPA, trace and investigation views | Working, with placeholder machine models |
| Camera inspection with OpenCV | Working, on generated images |
| Management system kit: manual, 4 policies, 35 system procedures, 32 operating procedures, 83 formats | Written; checked for cross-references and formula errors; not yet reviewed by an auditor |
| Intake pipeline: six record types, per-plant profiles, checks, coding, cases, review page, MongoDB store, scans read by a vision model | Working on the kit's example files and on generated files of a fictional plant; 187 tests. Not yet run on a real record, against a real MongoDB server, or with a real vision model |
| Environments for AI agents: fastener plant (11 hidden faults, 330 tasks) and tablet plant (11 hidden faults, 330 tasks), tools, scorer, baseline agents, model runner | Working on simulated data; 529 tests, 15 of them on the twin's data. A scripted solver solves every task from the tools alone. Five scripted cheats and three guessers solve none, with the plant graph offered as two more tools or without it. A guesser that is told which values to disregard still solves 180 of the 450 tasks, because the likeliest cause is the true one that often. No AI model has been run on it yet, and it is not yet packaged in a format labs load. The tablet plant's specification and ranges are made up and no pharmacist has reviewed them. The moulding plant is not in it |
| Plant graph: an ontology in ISA-95 terms, the three plants mapped into it, a data-quality gate and the plants' rules in SHACL, ten SPARQL questions, and the same as tools for an agent | Working on simulated data; 135 tests. On the first task of 13 of the environment's 15 hidden faults, the lots with a record that breaks a rule are exactly the lots the fault touched, once the one excursion every task has besides its fault is set aside. Through the graph, one scripted solver works both plants and solves 420 of the 450 tasks. Written from public summaries of ISA-95, not the standard's text, and not reviewed by anyone who implements it. No AI model has used the graph yet, and no real record has been through it |
| Partner records | None in this repository. The partner programme is set out in [docs/PARTNER_PROFILES.md](docs/PARTNER_PROFILES.md) |

## Why we are doing this

**Mission:** make AI models capable of performing complex professional work reliably, starting with industrial quality and regulated operations.

**The problem:** frontier models are strong at general knowledge and coding but unreliable at long, multi-step professional work. Examples are running an 8D investigation, approving a PPAP, closing a pharma deviation or assessing an engineering change. The know-how for this work sits in companies' closed records and in experienced people's heads, not on the public internet.

**What we are:** a neolab for industrial operations, not just a data vendor. We own a rights-cleared, standards-graded corpus of industrial work, and serve two customer sides from it.

| Side | What they get |
|---|---|
| **AI labs** (initial targets: OpenAI, Anthropic, Google DeepMind, Meta, xAI, Mistral AI) | Environments, graded datasets, private evaluations and a public manufacturing benchmark, for training, fine-tuning, reinforcement learning and evaluation teams |
| **Manufacturers and regulated operators** | Revenue share and compliance support for contributing records; AI copilots for CAPA/8D, audits, deviations and supplier quality |

**Our approach**

| Step | What we do |
|---|---|
| 1. Acquire rights | License anonymised records of completed work from manufacturers and suppliers, with OEM-consent frameworks, revenue share and free tools |
| 2. Convert | Turn records into graded tasks, expert-verified answers and rubrics, and interactive simulations (a virtual plant, lab or quality office) |
| 3. Verify | Have every task built, solved and graded by domain professionals (quality heads, Six Sigma Black Belts, QA/QC managers) |
| 4. License and sell | License environments, datasets and evals to labs (moving to multi-quarter retainers); sell copilots to manufacturers by subscription |

**Why manufacturing first**

- Labs already have far more coding and finance training data than manufacturing data; quality and supplier operations are under-served.
- Manufacturing work is governed by standards (IATF 16949, AIAG core tools, Schedule M, ICH, AS9100), so records have a known structure and answers can be graded.
- India has dense MSME clusters with years of quality records and a strong reason to digitise them (BIS Quality Control Orders, revised Schedule M, ZED certification).
- The same approach extends to pharma, other regulated industries and compliance and audit operations.

## Investor documents

| Document | Purpose |
|---|---|
| [docs/INVESTOR_BRIEF.md](docs/INVESTOR_BRIEF.md) | Master plan and investor brief: business, products, market, competitors, five growth engines, milestones, 5-year model, what must be true, risks, team, structure, name |
| [docs/Investor_Brief.docx](docs/Investor_Brief.docx) | Word version for investors |
| [docs/PARTNER_PROFILES.md](docs/PARTNER_PROFILES.md) | Partner types and value proposition (anonymised): the "cost centre to profit centre" offer; automotive OEMs, Tier-1/2/3 and vendors; tractor, construction and heavy-machinery makers, heavy fabrication suppliers and vendors; pharma companies, API, packaging, CDMO, labs and vendors; what each supplies, gets and why it partners; benefits menu with evidence, founding-partner terms, illustrative value and partner protections ([Word](docs/Partner_Profiles.docx)) |
| [docs/growth_model.py](docs/growth_model.py) | 5-year, 3-scenario growth model with lab and copilot revenue, total vs recurring (edit assumptions and re-run) |

## Programme map

| Group | Verticals | Status |
|---|---|---|
| **A. Discrete assembly** | Automotive, Two-wheeler & EV, Aerospace, Defence, Rail, Heavy engineering, Machine tools, White goods, Medical devices, Agri & construction equipment | Automotive **active**, rest planned |
| **B. Components & sub-processes** | Fasteners, Castings, Forgings, Sheet metal & stamping, Precision machining, Plastics & injection moulding, Rubber & polymers, Bearings & gears, Springs & wire products, Heat treatment & surface finishing | Planned |
| **C. Process industries** | Pharma, Chemicals & specialty chemicals, Steel & metals, Cement, Food & beverage, FMCG, Textiles & apparel, Paints & coatings, Packaging, Paper | Pharma **scope ready**, rest planned |
| **D. High-tech** | Electronics / EMS, Semiconductors & OSAT, Solar modules, Battery cells & packs | Planned |
| **E. Cross-cutting** | PLM & engineering change, Quality management (IATF / ISO / GMP), Maintenance & reliability, Supply chain & planning, EHS | Planned |

---

## A. Discrete assembly

### Manufacturing – Automotive (active)

**Partners:** OEMs, Tier-1, Tier-2/3 suppliers (MSMEs), tool rooms, engineering services firms, retired experts

**Frameworks:** IATF 16949:2016 (replaced ISO/TS 16949), the AIAG core tools (APQP, control plan, PPAP, FMEA, MSA, SPC), the AIAG & VDA FMEA handbook (DFMEA, PFMEA, FMEA-MSR, Action Priority), VDA 6.3 / 6.5 / VDA 2, AIAG CQI special-process and shop-floor guidelines, ISO 26262 / ASPICE / ISO/SAE 21434 for E/E, and CMVR / AIS / BIS / ZED for India

**Key records:** 8D, CAPA, NCR, DFMEA, system FMEA, PFMEA, special characteristics, DVP&R, control plans, PPAP / PPF, MSA, SPC, layered process audits, VDA 6.3 audits, CQI self-assessments, ECN, warranty and field returns, sub-tier supplier records

| Document | Purpose |
|---|---|
| [docs/SCOPE.md](docs/SCOPE.md) | What we ask from automotive manufacturers and suppliers, how they benefit, governance, phases |
| [docs/Scope_Document.docx](docs/Scope_Document.docx) | Word version for sharing with vendors |
| [research/automotive.md](research/automotive.md) | Framework map and full record catalogue by lifecycle stage, with sources |

### Other discrete assembly verticals (planned)

Full detail and sources: [research/discrete-assembly.md](research/discrete-assembly.md).

| Vertical | Key workflows | Standards | India clusters |
|---|---|---|---|
| Two-wheeler & EV | Line balancing, warranty failure analysis, BMS/motor validation | IATF 16949, CMVR/AIS, AIS-156 (traction battery) | Pune, Chennai, Hosur, Gurugram |
| Aerospace | AS9102 FAI, NCR / MRB concessions, special processes, MRO task cards | AS9100, AS9102, AS9145 (APQP/PPAP), Nadcap; DGAQA / CEMILAC (military) | Bengaluru, Hyderabad, Nagpur |
| Defence | Quality assurance plans, acceptance tests, configuration control | ISO 9001 + contract QA; DGQA / DGAQA approval (sensitive – non-classified items only) | Bengaluru, Hyderabad, Pune |
| Rail | Type and routine tests, RAMS (FMECA, hazard logs), in-service failures | ISO/TS 22163 (IRIS), EN 50126/50128/50129; RDSO vendor approval | Chennai, Kapurthala, Rae Bareli |
| Heavy engineering | WPS / PQR, NDT reports, ITPs, hydro tests | ASME (Sec VIII, IX), ISO 3834; IBR | Vadodara, Pune, Coimbatore |
| Machine tools | Assembly and alignment tests, field service diagnosis | ISO 230 | Bengaluru, Coimbatore, Rajkot |
| White goods | Line quality, field failure and warranty analysis, reliability testing | ISO 9001; BIS appliance QCOs, BEE labelling | Noida, Pune, Sri City |
| Medical devices | Design history files, risk management files, complaints, CAPA, validation | ISO 13485, ISO 14971, IEC 62304; CDSCO Medical Devices Rules 2017 | Ahmedabad, Vizag (AMTZ), Chennai |
| Agri & construction equipment | Assembly quality, warranty and field failures, PDI, weld and structural investigations | ISO 9001 and maker supplier manuals (IATF 16949 does not apply), ISO 3834 / AWS D14 welding, TREM and CEV emission stages, CMVR | Pune, Faridabad, Chennai |

---

## B. Components & sub-processes

Often MSMEs. The fastest partners to sign up, with high volumes of quality and process records. All of these also work under IATF 16949 and the AIAG core tools. Full detail and sources are in [research/components.md](research/components.md).

| Vertical | Special-process assessment | Key standards / regulation | Typical defects / problems | India clusters |
|---|---|---|---|---|
| **Fasteners** | CQI-9, CQI-11, CQI-12 | ISO 898-1/-2, ISO 4042, ISO 16426, ISO 3269; **BIS Quality Control Order** (IS 1363 / 1364) | Head cracks, thread defects, hydrogen embrittlement, decarb, torque–tension failures | Ludhiana, Jalandhar, Chennai, Pune |
| **Castings** | CQI-27 | Casting simulation, radiography (e.g. ASTM E505) | Gas/shrinkage porosity, inclusions, cold shuts, hot tears, core shift | Rajkot, Kolhapur, Coimbatore, Belagavi |
| **Forgings** | CQI-9 (heat treat) | UT / MPI testing, forging simulation | Laps, folds, under-fill, cracks, die wear, grain flow | Pune, Ludhiana, Jamshedpur |
| **Sheet metal & stamping** | CQI-15 (welded assemblies), CQI-12 | Forming simulation, die buy-off, run-at-rate | Splits, wrinkles, springback, thinning, burrs | Pune, Chennai, Manesar, Faridabad |
| **Precision machining** | – | GD&T, CMM, SPC | Dimensional drift, chatter, surface finish, burrs | Pune, Coimbatore, Bengaluru, Rajkot |
| **Plastics & injection moulding** | CQI-23 | Scientific moulding (6-study mould qualification), DOE | Short shots, flash, sink, warpage, burn marks, weld lines | Daman, Delhi NCR, Chennai, Pune |
| **Rubber & polymers** | CQI-30 | Compound testing (rheometer), cure control | Bubbles, scorch, under-cure, shrinkage, bond failure | Kottayam, Kolkata, Chennai |
| **Bearings & gears** | CQI-9 | ISO 1328-1, AGMA 2015-1 (gears); ISO 281, ISO 492 (bearings) | Pitting, spalling, noise, runout, grinding burn | Vadodara, Rajkot, Pune |
| **Springs & wire products** | CQI-9, CQI-12 | EN 13906, shot-peening (Almen) control | Load out of spec, fatigue, relaxation | Pune, Ludhiana, Chennai |
| **Heat treat, finishing, welding & brazing** | CQI-9, CQI-11, CQI-12, CQI-15, CQI-29 | Pyrometry (TUS / SAT), AMS 2750 (aerospace) | Distortion, soft spots, case depth, coating adhesion, weld porosity | Pune, Ludhiana, Chennai |

---

## C. Process industries

Full detail and sources: [research/process-industries.md](research/process-industries.md).

### Manufacturing – Pharma (scope ready)

**Partners:** formulation manufacturers (MSMEs), API manufacturers, CDMOs, contract testing labs, QA consultants and retired professionals

**Key records:** deviations, CAPA, OOS/OOT investigations, change control, batch record review, complaints and recalls, validation, APQR, quality risk assessments, audits

| Document | Purpose |
|---|---|
| [docs/pharma/SCOPE.md](docs/pharma/SCOPE.md) | What we ask from pharmaceutical manufacturers, how they benefit, GMP-safe governance, phases |
| [docs/pharma/Pharma_Scope_Document.docx](docs/pharma/Pharma_Scope_Document.docx) | Word version for sharing with pharma partners |

### All process-industry verticals

| Vertical | Key workflows | Standards / watch-outs | India clusters |
|---|---|---|---|
| **Pharma** | Deviations, CAPA, change control, batch record review, OOS/OOT, validation (IQ/OQ/PQ), APQR | Revised Schedule M (WHO-GMP), ICH Q7/Q9/Q10, ALCOA+; US 21 CFR 211 / EU GMP for exporters | Hyderabad, Ahmedabad, Baddi, Vizag |
| Chemicals & specialty chemicals | Batch deviations, HAZOP, MOC, pre-start-up reviews, incident investigation, QC release | Process safety management (PHA, MOC), ISO 9001/14001; MSIHC Rules | Vadodara, Ankleshwar, Dahej, Thane |
| Steel & metals | Heat and cast records, rolling defects, metallurgical testing | ISO 9001; BIS steel QCOs | Jamshedpur, Odisha, Bellary |
| Cement | Kiln process upsets, raw mix control, shutdown maintenance | ISO 9001, BIS | Rajasthan, Andhra Pradesh, Chhattisgarh |
| Food & beverage | HACCP plans, CCP deviations, recall drills, line hygiene, shelf-life failures | FSSAI Schedule 4, HACCP (Codex), FSSC 22000 | Pan-India |
| FMCG | Line changeovers, packaging defects, consumer complaints | ISO 9001, BIS | Baddi, Haridwar, Pune |
| Textiles & apparel | Dyeing shade corrections, fabric inspection, chemical inventory, buyer audit CAPAs | ZDHC MRSL, OEKO-TEX (STeP, DETOX TO ZERO), Higg FEM, buyer codes | Tirupur, Surat, Ludhiana, Bhiwandi |
| Paints & coatings | Batch shade/viscosity correction, QC release | ISO 9001 | Mumbai, Gujarat |
| Packaging | Print defects, seal integrity, customer complaints | BRCGS Packaging | Pan-India |
| Paper | Machine breaks, quality grade changes | ISO 9001 | Gujarat, Tamil Nadu |

---

## D. High-tech

Full detail and sources: [research/high-tech.md](research/high-tech.md).

| Vertical | Key workflows | Standards | India clusters |
|---|---|---|---|
| Electronics / EMS | NPI, DFM/DFT, AOI / X-ray / ICT failure analysis, RMA, obsolescence | IPC-A-610, IPC J-STD-001, IPC-7711/7721; CQI-17 (automotive) | Noida, Sriperumbudur, Bengaluru, Pune |
| Semiconductors & OSAT | Yield excursions, wafer and package FA, qualification, customer 8Ds | JEDEC JESD47, AEC-Q100/Q101 | Dholera, Sanand, Bengaluru |
| Solar modules | EL image defect analysis, lamination process control, flash test, reliability testing | IEC 61215 / 61730; BIS registration, MNRE ALMM | Gujarat, Tamil Nadu, Noida |
| Battery cells & packs | Cell grading, formation data, pack assembly quality, BMS validation, thermal events | AIS-156, AIS-038 Rev 2, IEC 62619 / 62133; BIS IS 16046 | Gujarat, Karnataka, Tamil Nadu |

---

## E. Cross-cutting

Full detail and sources: [research/cross-cutting.md](research/cross-cutting.md).

| Domain | Key workflows | Notes |
|---|---|---|
| **PLM & engineering change** | ECR/ECO lifecycle, baselines, EBOM to MBOM, CAD revision and release, configuration status accounting, change impact | ISO 10007, SAE/EIA-649C, CMII. Keep strictly separate from any employer or client PLM work; customer-owned designs excluded |
| Quality management | Internal audits, management review, supplier audits, customer scorecards | IATF 16949, ISO 9001, GMP |
| Maintenance & reliability | Breakdown RCA, PM/PdM planning, spares decisions, OEE losses | ISO 14224 (failure data), ISO 55000, TPM, RCM |
| Supply chain & planning | MRP exceptions, shortage handling, S&OP decisions | ERP data, no pricing |
| EHS | Incident investigation, HIRA, permit-to-work, environmental compliance | ISO 45001, ISO 14001, PSM; no personal injury details |

---

## Outreach priority (from research)

| Wave | Verticals | Why |
|---|---|---|
| **1 – now** | Automotive Tier-2/3, fasteners, castings, heat-treat & finishing job shops | Active scope document; CQI-structured records; dense MSME clusters |
| **2 – next** | Pharma (formulations, API, CDMOs), electronics / EMS, EV battery packs, food & beverage; tractors, construction equipment and their heavy-fabrication suppliers | Highly structured records (deviations, OOS, IPC defects, AIS-156 tests, HACCP); regulation-driven documentation. Heavy machinery shares suppliers with automotive and adds field-failure and welding records |
| **3 – later** | Aerospace Tier-2/3, medical devices, rail, heavy engineering, solar, textiles, chemicals | Good records, but fewer partners or more sensitivity |
| **Horizontal** | PLM / engineering change, maintenance, EHS, quality management | Task sets that draw records from every vertical |
| **Avoid / limit** | Defence, semiconductors | Classified or export-controlled data; very sensitive IP – expert re-enactment only |

## Research status

| Group | Research depth |
|---|---|
| A. Automotive | **Done** – [research/automotive.md](research/automotive.md) |
| A. Other discrete assembly | **Done** – [research/discrete-assembly.md](research/discrete-assembly.md) |
| B. Components & sub-processes | **Done** – [research/components.md](research/components.md) |
| C. Process industries (incl. pharma) | **Done** – [research/process-industries.md](research/process-industries.md) |
| D. High-tech | **Done** – [research/high-tech.md](research/high-tech.md) |
| E. Cross-cutting (incl. PLM) | **Done** – [research/cross-cutting.md](research/cross-cutting.md) |

## Repository layout (proposed)

```
docs/                  Automotive scope document (current)
research/              Standards and record-type research per group
twin/                  Virtual plant twin: web app (twin/web), simulator (twin/sim), overview video (twin/video)
environments/          Fastener and tablet plants as environments for AI agents: faults, tools, scorer, tasks, baseline agents
intake/                Intake pipeline: readers, per-plant profiles, coding, cases, review page
qms-kit/               Management system kit: documents (Markdown), format specifications, built Word and Excel files
manufacturing/
  automotive/          to move docs/ here
  fasteners/
  castings/
  pharma/
  plm/
  ...
```

## Building the Word documents

After editing a Markdown scope document, regenerate its Word version:

```bash
pandoc docs/SCOPE.md -o docs/Scope_Document.docx --reference-doc=docs/reference.docx
pandoc docs/pharma/SCOPE.md -o docs/pharma/Pharma_Scope_Document.docx --reference-doc=docs/reference.docx
```
