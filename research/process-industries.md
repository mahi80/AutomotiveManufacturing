# Process Industries – Standards, Frameworks and Record Types

Research reference for group C verticals. Process industries make products in batches or continuously rather than as discrete parts. Their records centre on **batches, deviations, change control and process safety** rather than on part-level FMEA and PPAP.

---

## 1. Framework map

| Vertical | Quality / GMP framework | Safety / environment | India regulator |
|---|---|---|---|
| **Pharma** | Revised **Schedule M** (GMP, aligned to WHO-GMP), ICH Q7 (API GMP), ICH Q9 (quality risk management), ICH Q10 (pharmaceutical quality system); US 21 CFR 210/211 and Part 11 and EU GMP for export sites | ALCOA+ data integrity | CDSCO and State Licensing Authorities |
| **Chemicals & specialty chemicals** | ISO 9001, Responsible Care | **Process safety management**: process hazard analysis (HAZOP, what-if, FMEA, fault tree), management of change (MOC), pre-start-up safety review, mechanical integrity, incident investigation | Factories Act, MSIHC Rules (hazardous chemicals) |
| **Steel & metals** | ISO 9001, customer specs | ISO 45001, ISO 14001 | BIS Quality Control Orders for many steel products |
| **Cement** | ISO 9001 | ISO 45001, ISO 14001, emissions monitoring | BIS mandatory certification for cement |
| **Food & beverage** | HACCP (Codex), FSSC 22000 / ISO 22000 | Hygiene (GHP/GMP) | **FSSAI** – Schedule 4 of the Licensing & Registration Regulations (GMP/GHP and FSMS plan) |
| **FMCG** | ISO 9001, GMP for cosmetics, FSSAI for food lines | ISO 45001 | BIS, FSSAI, Legal Metrology (packaging) |
| **Textiles & apparel** | Buyer codes of conduct, ISO 9001 | **ZDHC MRSL**, OEKO-TEX (STeP, DETOX TO ZERO), Higg FEM, social audits | – (buyer-driven compliance) |
| **Paints & coatings** | ISO 9001 | Chemical safety (as chemicals) | BIS for some products |
| **Packaging** | BRCGS Packaging, ISO 9001 | Food-contact compliance | FSSAI for food-contact packaging |
| **Paper** | ISO 9001 | ISO 14001 | – |

---

## 2. Pharma (priority vertical)

### 2.1 Regulatory context

- India's **revised Schedule M** (notified December 2023) brings Indian GMP in line with WHO-GMP. It requires a pharmaceutical quality system (ICH Q10-aligned), quality risk management (ICH Q9) and ALCOA+ data integrity. Large manufacturers had to comply from June 2024; MSMEs had until **31 December 2025**.
- Export-oriented sites also work to **US FDA 21 CFR 211** and **EU GMP**. Records include FDA-style OOS investigations and 21 CFR 211.192 production record reviews.

### 2.2 Records to ask for

| Record | Description | AI task it enables | Priority |
|---|---|---|---|
| **Deviation reports** | Unplanned events with impact assessment, root cause and CAPA | Classify deviation (critical/major/minor); assess batch impact; root cause | P1 |
| **CAPA records** | Corrective and preventive actions with effectiveness checks | Draft CAPA; judge effectiveness | P1 |
| **OOS / OOT investigations** | Phase I (lab) and Phase II (full-scale) investigations | Run an OOS investigation; decide on lab error vs. process cause | P1 |
| **Change control** | Proposed changes, risk assessment, regulatory impact, validation needs | Change impact and regulatory filing assessment | P1 |
| Batch manufacturing record (BMR) review | Executed BMRs, yield reconciliation, in-process checks | Review a BMR for errors and GMP gaps | P2 |
| Market complaints and recalls | Complaint investigations, trend analyses | Complaint investigation; recall decision support | P2 |
| Validation | Process validation, cleaning validation, IQ/OQ/PQ, computer system validation | Write and review validation protocols | P2 |
| Annual product quality reviews (APQR/PQR) | Trend review of a product over a year | Draft an APQR; spot trends | P2 |
| Audit and inspection responses | Internal audits, regulator observations (e.g. FDA 483 responses) | Draft responses to observations | P3 |
| Quality risk assessments | FMEA, HACCP-style risk assessments per ICH Q9 | Risk assessment | P2 |

### 2.3 Sensitivities

- Exclude all **patient and clinical data**.
- Regulator-facing records (inspection observations, warning-letter responses) are sensitive. Only include records with explicit partner consent.
- Product formulas and process parameters may be trade secrets. Anonymise or abstract them.

---

## 3. Chemicals & specialty chemicals

| Item | Detail |
|---|---|
| Key records | **HAZOP** worksheets and other process hazard analyses; **management of change (MOC)** records; pre-start-up safety reviews; incident and near-miss investigations; batch records and batch deviations; QC release records; mechanical integrity and inspection records |
| Typical problems | Runaway reactions, batch quality deviations, off-spec product, equipment integrity failures, near misses |
| AI tasks | Run a HAZOP node; assess an MOC; investigate an incident; disposition an off-spec batch |
| Sensitivity | Incident records may involve injuries. Remove all personal details; exclude anything under legal investigation |

## 4. Steel & metals

| Item | Detail |
|---|---|
| Key records | Heat/cast chemistry records, rolling and process logs, mechanical and metallurgical test results, customer complaints, mill test certificates, BIS licence records |
| Typical problems | Chemistry out of range, surface defects (scabs, seams, slivers), inclusions, mechanical properties out of spec |
| AI tasks | Diagnose a surface defect; link properties to process parameters; disposition a heat |

## 5. Cement

| Item | Detail |
|---|---|
| Key records | Kiln operation logs and process upsets, raw mix and quality control data, shutdown and maintenance plans, emissions monitoring |
| Typical problems | Kiln upsets (ring formation, coating loss), clinker quality variation, refractory failure |
| AI tasks | Diagnose kiln upsets; adjust raw mix; plan shutdowns |

## 6. Food & beverage / FMCG

| Item | Detail |
|---|---|
| Key records | **HACCP plans** (hazard analysis, CCPs, critical limits), CCP monitoring logs, corrective actions on CCP deviations, FSSAI Schedule 4 self-inspection records, recall and mock-recall records, consumer complaints, line changeover and packaging defect records |
| Typical problems | CCP deviations (temperature, metal detection), allergen cross-contact, foreign matter, shelf-life failures, packaging and seal defects |
| AI tasks | Build a HACCP plan; handle a CCP deviation; investigate a consumer complaint; run a mock recall |

## 7. Textiles & apparel

| Item | Detail |
|---|---|
| Key records | Dyeing recipes and shade-correction records, fabric inspection (e.g. 4-point system), lab dips and approvals, chemical inventory and **ZDHC MRSL** conformance, wastewater test reports, Higg FEM self-assessments, buyer audit CAPAs |
| Typical problems | Shade variation, dyeing defects (patchiness, streaks), shrinkage, MRSL non-conformance, buyer audit findings |
| AI tasks | Correct a shade; diagnose a dyeing defect; screen a chemical inventory against the MRSL; respond to a buyer audit |

## 8. Paints, packaging and paper

| Vertical | Key records | AI tasks |
|---|---|---|
| Paints & coatings | Batch shade and viscosity corrections, QC release, customer complaints | Batch correction; complaint analysis |
| Packaging | Print and seal defects, BRCGS audits, food-contact compliance, customer complaints | Defect diagnosis; audit response |
| Paper | Paper machine breaks, grade change logs, quality test results | Break root cause; grade change planning |

---

## 9. Priority for partner outreach

| Priority | Vertical | Why |
|---|---|---|
| 1 | **Pharma (formulations, API, CDMOs)** | Very rich, structured records (deviations, CAPA, OOS, change control). Revised Schedule M has pushed MSMEs to upgrade documentation. Strong clusters: Hyderabad, Ahmedabad, Baddi, Vizag |
| 1 | **Food & beverage** | HACCP and FSSAI records are standardised; many MSMEs |
| 2 | Chemicals | Valuable process-safety records, but incident data is sensitive |
| 2 | Textiles | Buyer-driven compliance means the records already exist; strong clusters (Tirupur, Surat) |
| 3 | Steel, cement, paints, packaging, paper | Large firms hold most data; fewer partners |

---

## Sources

- Revised Schedule M deadlines (India Briefing) – https://india-briefing.com/news/india-extends-gmp-compliance-deadline-to-december-2025-35679.html
- Revised Schedule M content: PQS, ICH Q9, ALCOA+ (PharmaNow) – https://www.pharmanow.live/regulatory-intelligence/schedule-m-2023-india-gmp-rules-guide
- Revised Schedule M notification (Lok Sabha answer) – https://eparlib.sansad.in/bitstream/123456789/2983605/1/AU864_citqzT.pdf
- FDA OOS investigation guidance – https://fda.gov/media/158416/download
- 21 CFR 211.192 production record review – https://www.ecfr.gov/current/title-21/chapter-I/subchapter-C/part-211/subpart-J/section-211.192
- OSHA 29 CFR 1910.119 process safety management – https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-H/section-1910.119
- OSHA PSM booklet (MOC, incident investigation) – https://osha.gov/Publications/osha3132.pdf
- FSSAI Schedule 4 hygiene requirements – https://fssai.gov.in/cms/hygiene-requirements.php
- FSSAI sector guidance documents – https://fssai.gov.in/faqs/?p=926
- ZDHC MRSL and Higg FEM chemical management – https://howtohigg.cascale.org/higg-index-tools/higg-fem/higg-fem-2024-question-by-question-guidance/chemical-management-2024
- OEKO-TEX DETOX TO ZERO – https://www.OEKO-TEX.com/fileadmin/user_upload/Marketing_Materialien/DETOX_TO_ZERO/Guideline/OEKO-TEX_DETOX_TO_ZERO_Guideline_2023_EN.pdf
- Textile buyer compliance (Apparel Resources) – https://apparelresources.com/?p=301621
