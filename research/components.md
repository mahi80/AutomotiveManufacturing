# Components & Sub-processes – Standards, Frameworks and Record Types

Research reference for group B verticals. Most partners here are MSMEs supplying automotive Tier-1s and OEMs. They work under IATF 16949 and the AIAG core tools (see [automotive.md](automotive.md)). On top of that, each process has its own **special-process assessment**, standards and defect types.

---

## 1. Common to every component vertical

| Area | What applies | Records |
|---|---|---|
| QMS | IATF 16949 (or ISO 9001 for non-automotive) | Internal audits, management review, customer scorecards |
| Core tools | APQP, PFMEA, control plan, PPAP, MSA, SPC | PFMEA, control plans, PPAP packages, MSA, SPC charts |
| Problem solving | 8D / CAPA, customer CSRs, CQI-20 | 8D reports, CAPA logs, NCRs, customer complaints |
| Audits | Layered process audits (CQI-8), VDA 6.3 for German customers | LPA sheets, VDA 6.3 reports |
| India | **MSME ZED certification** (Bronze / Silver / Gold), BIS where a Quality Control Order applies | ZED assessment evidence, BIS licence and test records |

## 2. AIAG special-process assessments: which apply where

| Assessment | Process | Component verticals it applies to |
|---|---|---|
| **CQI-9** | Heat treat (with pyrometry: TUS, SAT) | Fasteners, forgings, bearings & gears, springs, machined parts, heat-treat shops |
| **CQI-11** | Plating | Fasteners, springs, surface-finishing shops |
| **CQI-12** | Coating (e-coat, powder, zinc flake etc.) | Fasteners, stampings, springs, finishing shops |
| **CQI-15** | Welding | Stamped and welded assemblies, heavy fabrication |
| **CQI-23** | Molding: injection, blow, vacuum forming, SMC, RTM, extrusion | Plastics |
| **CQI-27** | Casting (process tables for sand, die, permanent mould, etc.) | Castings |
| **CQI-29** | Brazing | Heat exchangers, tube assemblies |
| **CQI-30** | Rubber processing: mixing & molding | Rubber & polymers |

Suppliers in these processes typically carry out **annual self-assessments**. These are good structured records to license, because each comes with findings and a clear set of assessment criteria.

---

## 3. Vertical-by-vertical

### 3.1 Fasteners

| Item | Detail |
|---|---|
| Key standards | ISO 898-1 (bolt/screw mechanical properties), ISO 898-2 (nuts), ISO 4042 (electroplated coatings, including hydrogen-embrittlement risk), ISO 16426 (fastener quality assurance system), ISO 3269 (acceptance inspection), ISO 15330 (hydrogen-embrittlement preload test) |
| Special processes | CQI-9 heat treat, CQI-11 plating, CQI-12 coating |
| India regulatory | **Bolts, Nuts and Fasteners (Quality Control) Order** (2023, replaced by the 2024 QCO and phased in by firm size). Covered products need a BIS licence under IS 1363 / IS 1364 and related standards. A Cross Recessed Screws QCO also applies. |
| Records to ask for | Wire/rod material certs, cold-heading and thread-rolling set-up sheets, heat-treat batch charts, hardness/tensile/proof-load tests, coating thickness and salt-spray tests, embrittlement test results, lot traceability, PPAP, customer complaints |
| Typical problems | Head and shank cracks, thread defects, hydrogen embrittlement, decarburisation, hardness out of range, torque–tension failures, mixed parts |
| AI tasks | Diagnose a fastener failure from test data and process records; set heat-treat and coating controls; disposition a suspect lot |

### 3.2 Castings (ferrous and non-ferrous)

| Item | Detail |
|---|---|
| Special process | **CQI-27** casting system assessment, which has separate process tables by casting type (e.g. sand, centrifugal, permanent mould / gravity and low-pressure die casting) |
| Key methods | Casting simulation of gating and feeding before tooling (e.g. ProCast, FLOW-3D), radiography (e.g. ASTM E505 for Al/Mg die castings), sand lab testing, melt chemistry and spectro records |
| Records to ask for | Methoding / gating designs and simulation results, melt and sand-control logs, X-ray / CT / NDT reports, metallurgy (nodularity, microstructure), fettling and impregnation records, scrap Pareto, PPAP |
| Typical problems | Gas and shrinkage porosity, sand inclusions, cold shuts, misruns, hot tears, core shift, leakers |
| AI tasks | Link a casting defect to its root cause using process data; recommend gating or process changes; read radiographs against acceptance levels |

### 3.3 Forgings

| Item | Detail |
|---|---|
| Special process | No dedicated CQI. **CQI-9** applies to heat treatment after forging |
| Key methods | Forging simulation for die design, billet heating control, die life tracking, ultrasonic and magnetic particle testing, grain-flow checks |
| Records to ask for | Die designs and revisions, billet heating logs, die life and die maintenance records, trimming records, heat-treat charts, UT/MPI reports, macro-etch / grain-flow results, PPAP |
| Typical problems | Laps and folds, under-fill, cracks, cold shuts, die wear and mismatch, improper grain flow, decarburisation |
| AI tasks | Diagnose fold/lap formation from die design and process data; predict and plan die maintenance; disposition NDT indications |

### 3.4 Sheet metal & stamping

| Item | Detail |
|---|---|
| Special process | **CQI-15** where stampings are welded into assemblies; **CQI-12** for coated parts |
| Key methods | Forming simulation and springback compensation, die try-out and buy-off, run-at-rate, checking fixtures, light-room / surface inspection |
| Records to ask for | Strip layouts, simulation results (thinning, springback), die try-out logs and correction loops, buy-off reports, dimensional (CMM / fixture) reports, press parameters, die maintenance |
| Typical problems | Splits, wrinkles, springback, excessive thinning, burrs, surface defects, dimensional drift with die wear and heat build-up |
| AI tasks | Recommend die corrections from try-out data; diagnose dimensional drift; plan die maintenance |

### 3.5 Precision machining

| Item | Detail |
|---|---|
| Key methods | CNC programmes and process sheets, GD&T, CMM inspection, tool life management, SPC on critical features |
| Records to ask for | Process sheets, set-up sheets, tool life logs, CMM reports, SPC charts, first-off/last-off records, offsets and adjustment logs |
| Typical problems | Dimensional drift, chatter, surface-finish issues, burrs, tool breakage, thermal growth |
| AI tasks | Find the cause of out-of-tolerance features; optimise tool change intervals; interpret CMM reports against GD&T |

### 3.6 Plastics & injection moulding

| Item | Detail |
|---|---|
| Special process | **CQI-23** molding system assessment (injection, blow, vacuum forming, SMC, RTM, extrusion) |
| Key methods | **Scientific moulding** mould qualification: viscosity study, pressure-drop test, cavity balance, process window study, gate seal study and cooling time study; DOE |
| Records to ask for | Mould qualification reports, process sheets and windows, material drying logs, mould maintenance, dimensional and cosmetic inspection, colour approvals |
| Typical problems | Short shots, flash, sink marks, warpage, burn marks, weak weld lines, colour variation |
| AI tasks | Diagnose a moulding defect and recommend parameter changes; build a process window from DOE data |

### 3.7 Rubber & polymers

| Item | Detail |
|---|---|
| Special process | **CQI-30** rubber processing assessment, covering mixing (raw materials, weighing, mixing, testing the compound) and molding (compression, transfer, injection; substrate preparation) |
| Records to ask for | Compound formulations (as permitted), batch mixing records, rheometer and physical tests, curing parameters, bonding / substrate preparation records, inspection results |
| Typical problems | Bubbles, scorch, under-cure, shrinkage and dimensional variation, bonding failures |
| AI tasks | Link a defect to the mixing or curing stage; adjust cure parameters; disposition a compound batch |

### 3.8 Bearings & gears

| Item | Detail |
|---|---|
| Key standards | Gears: ISO 1328-1 (flank tolerance classification), ANSI/AGMA 2015-1 (accuracy grades). Bearings: ISO 281 (rating life), ISO 492 (radial bearing tolerances) |
| Special process | **CQI-9** for carburising, induction hardening and through-hardening |
| Records to ask for | Gear inspection charts (profile, helix, pitch, runout), heat-treat and case-depth records, grinding parameters, noise/vibration test results, failure analyses |
| Typical problems | Pitting, spalling, noise, runout, grinding burn, distortion after heat treatment |
| AI tasks | Interpret gear inspection charts; diagnose noise or pitting; set grinding and heat-treat controls |

### 3.9 Springs & wire products

| Item | Detail |
|---|---|
| Key standards | EN 13906 (spring design), plus customer load/rate specs |
| Special processes | **CQI-9** stress relieving and heat treat, **CQI-12** coating, shot peening control |
| Records to ask for | Coiling set-up sheets, load testing, stress-relief charts, shot-peening intensity (Almen) records, fatigue test results |
| Typical problems | Load out of specification, fatigue failure, set/relaxation, coating failures |
| AI tasks | Diagnose fatigue failures; adjust coiling and heat-treat parameters |

### 3.10 Heat treatment, surface finishing, welding & brazing (job shops)

| Item | Detail |
|---|---|
| Special processes | **CQI-9** heat treat, **CQI-11** plating, **CQI-12** coating, **CQI-15** welding, **CQI-29** brazing |
| Pyrometry | CQI-9 sets automotive pyrometry requirements: temperature uniformity surveys (TUS), system accuracy tests (SAT) and thermocouple and instrument calibration. AMS 2750 is the aerospace equivalent |
| Records to ask for | Furnace charts, TUS/SAT reports, quench and atmosphere logs, case-depth and hardness results, plating bath analyses, coating thickness and adhesion, weld procedure qualifications and destructive tests, CQI job audits |
| Typical problems | Distortion, soft spots, wrong case depth, decarb, coating adhesion failures, hydrogen embrittlement, weld porosity and lack of fusion |
| AI tasks | Run a CQI-9 / CQI-11 / CQI-15 self-assessment from records; diagnose heat-treat or coating failures |

---

## 4. Priority for partner outreach

| Priority | Vertical | Why |
|---|---|---|
| 1 | **Fasteners** | High volume, standard test data, the QCO pushes firms to improve documentation, and the clusters are concentrated (Ludhiana, Jalandhar) |
| 1 | **Castings** | Rich defect data; CQI-27 gives structure; strong clusters (Rajkot, Kolhapur, Coimbatore, Belagavi) |
| 1 | **Heat treat & finishing job shops** | CQI-9/11/12 records are highly structured; they serve many verticals |
| 2 | Forgings, stamping, plastics, rubber | Good data, but more customer-owned tooling and drawings to exclude |
| 3 | Machining, bearings & gears, springs | Valuable, but smaller defect records; better bundled with heat treat |

---

## Sources

- AIAG CQI list (CQI-9 to CQI-30) – https://aiag.org/quality/iatf16949/related-aiag-documents-and-training-for-iatf-16949-2016
- AIAG special process assessments – https://go.aiag.org/special-process-assessments
- AIAG CQI-23 molding – https://aiag.org/quality/special-process-assessments/molding
- AIAG CQI-27 casting – https://aiag.org/quality/special-process-assessments/casting
- CQI-27 2nd edition process tables – https://blog.aiag.org/aiag-cqi-27-special-process-casting-system-assessment-2nd-edition-still-available-for-review
- AIAG CQI-30 rubber – https://aiag.org/quality/special-process-assessments/rubber-molding
- AIAG CQI-9 heat treat – https://aiag.org/quality/special-process-assessments/heat-treat
- AMS 2750 / CQI-9 pyrometry (Nabertherm) – https://nabertherm.com/sites/default/files/2021-10/ams_polnisch.pdf
- ISO 16426 fastener QA – https://knowledge.bsigroup.com/products/fasteners-quality-assurance-system
- ISO 4042 coatings – https://webstore.ansi.org/industry/fasteners/coatings
- Fastener QCO 2024 – https://www.mondaq.com/india/international-law/1507004/tightening-the-screws-on-imports-bolts-nuts-and-fasteners-qco-2024
- Fastener QCO phased dates – https://www.magzter.com/nb/stories/newspaper/Financial-Express-Kochi/SUPPLY-OF-STEEL-FASTENERS-MAY-BE-HIT-BY-QUALITY-NORMS
- Scientific moulding qualification steps (PlasticsToday) – https://www.plasticstoday.com/robust-processing-part-1-aesthetic-dimensional-and-control-process-windows
- Stamping try-out and run-at-rate (MetalForming) – https://metalformingmagazine.com/public/images/2019/10/digital/files/basic-html/page92.html
- Gear accuracy ISO 1328-1 – https://shop.standards.ie/en-ie/standards/iso-1328-1-2013-596760_saig_iso_iso_1367001
- AGMA 2015-1 – https://webstore.ansi.org/preview-pages/AGMA/preview_ANSI+AGMA+2015-1-A01+(R2014).pdf
- Forging defects – https://www.scribd.com/document/91924273/Forging-Defects
- MSME ZED scheme – https://dcmsme.gov.in/CLCS_TUS_Scheme/ZED_Scheme/Scheme_Guidelines.aspx
