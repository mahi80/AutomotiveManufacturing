# Cross-Cutting Domains – Standards, Frameworks and Record Types

Research reference for group E. These domains appear in every manufacturing vertical. They make good **horizontal** task sets, for example "engineering change impact analysis" or "breakdown root cause", that can be built from records gathered across all partners.

---

## 1. PLM & engineering change / configuration management

### 1.1 Frameworks

| Framework | What it covers |
|---|---|
| **ISO 10007** | Guidelines for configuration management: planning, configuration identification, change control, status accounting and configuration audit |
| **SAE/EIA-649** (current revision 649C) | Industry consensus standard for configuration management; five functions (CM planning, identification, change management, status accounting, verification and audit) |
| CMII (Institute of Configuration Management) | Commercial CM and change-process model used in many PLM implementations |
| ISO 9001 / IATF 16949 / AS9100 | Design and change control requirements that CM supports |
| ASME Y14 / ISO GPS | Drawing and model-based definition practice |

### 1.2 Records to ask for

| Record | Description | AI task it enables |
|---|---|---|
| **ECR / ECO / ECN** | Change request, impact analysis, approval, implementation and effectivity | Write and review an ECR; analyse impact across BOM, drawings, process and suppliers |
| **Baselines** | Functional, allocated and product baselines | Identify what is affected by a change to a baseline |
| **EBOM → MBOM** | Engineering and manufacturing bills of materials and how they are transformed | Build an MBOM from an EBOM; spot mismatches |
| CAD release and revision history | Release states, revision notes, where-used | Explain revision differences; check release readiness |
| Configuration status accounting | As-designed vs. as-built records | Find configuration gaps |
| Variant / option rules | Product configurator rules, 150% BOMs | Validate variant rules |
| Deviation / waiver records | Temporary departures from the baseline | Assess deviation risk |

### 1.3 Sensitivity

- **Product IP and customer-owned designs** must be excluded or heavily abstracted.
- **Keep this work strictly separate from any employer or client PLM work.** Use only partner-licensed records or expert re-enactments built on synthetic products.

---

## 2. Quality management (cross-industry)

| Framework | Sector |
|---|---|
| ISO 9001 | All |
| IATF 16949 | Automotive |
| AS9100 | Aerospace |
| ISO 13485 | Medical devices |
| Schedule M / WHO-GMP / ICH Q10 | Pharma |
| ISO 22000 / FSSC 22000 | Food |
| ISO 19011 | Guidance for auditing management systems |

| Record | AI task it enables |
|---|---|
| Internal and supplier audit reports with findings | Score audits; write findings and action plans |
| Management review minutes | Summarise performance; set priorities |
| Customer scorecards and complaints | Trend analysis; escalation decisions |
| CAPA and 8D logs | Root cause; effectiveness checks |
| Cost of poor quality reports | Prioritise improvement projects |

---

## 3. Maintenance & reliability

### 3.1 Frameworks

| Framework | What it covers |
|---|---|
| **ISO 14224** | Collection and exchange of reliability and maintenance data: equipment taxonomy, failure data (failure mode, cause, consequence) and maintenance data. Written for oil and gas, but widely used as a reliability "vocabulary" |
| ISO 55000 series | Asset management systems |
| TPM (Total Productive Maintenance) | Autonomous maintenance, planned maintenance, OEE loss analysis |
| RCM (reliability-centred maintenance) | Choosing maintenance strategies by failure mode and consequence |

### 3.2 Records to ask for

| Record | AI task it enables |
|---|---|
| **Breakdown logs with failure codes** | Fault diagnosis; failure mode classification |
| Why-why / RCA sheets | Root-cause reasoning |
| PM / PdM schedules and condition-monitoring data (vibration, oil, thermography) | Maintenance planning; anomaly interpretation |
| OEE loss data (availability, performance, quality) | Loss analysis; improvement priorities |
| Spares consumption and stock-out decisions | Spares optimisation |
| MTBF / MTTR trends | Reliability analysis |

---

## 4. Supply chain & planning

| Area | Records | AI tasks |
|---|---|---|
| MRP / ERP planning | MRP exception messages and how planners resolved them | Resolve planning exceptions |
| Shortages and expediting | Shortage logs, expedite decisions, premium freight | Shortage triage; allocation decisions |
| S&OP | Demand / supply review minutes, scenario decisions | Scenario analysis; S&OP recommendations |
| Supplier management | Supplier scorecards, development plans, escalations | Supplier risk; development planning |
| Sensitivity | **Exclude pricing, costs and supplier commercial terms** | – |

---

## 5. EHS (environment, health and safety)

| Framework | What it covers |
|---|---|
| ISO 45001 | Occupational health and safety management systems |
| ISO 14001 | Environmental management systems |
| Process safety management (PSM) | Process hazard analysis, MOC, incident investigation (see [process-industries.md](process-industries.md)) |
| India | Factories Act and state rules, the new labour codes (OSH Code), CPCB/SPCB environmental consents |

| Record | AI task it enables |
|---|---|
| Hazard identification and risk assessments (HIRA) | Build a risk assessment |
| Permit-to-work records | Check a permit for missing controls |
| Incident and near-miss investigations | Root cause; preventive actions |
| Environmental monitoring and consent compliance | Spot exceedances; plan corrective actions |
| **Sensitivity** | Remove all personal and injury details. Exclude incidents under legal or regulatory investigation |

---

## 6. Why cross-cutting domains matter for the product

| Benefit | Explanation |
|---|---|
| Horizontal task sets | One "engineering change impact" or "breakdown RCA" environment can pull records from automotive, pharma, electronics and more |
| Harder evaluation | Mixing industries tests whether a model's reasoning transfers rather than memorising one domain |
| Faster partner value | The free AI tools (CAPA copilot, maintenance assistant) work for every vertical |

---

## Sources

- ISO 10007 (overview) – https://EN.wikipedia.com/wiki/ISO_10007
- ISO 9001 and ISO 10007 vs CMII (Aras / ICM) – https://aras.com/wp-content/uploads/2024/03/configuration-management-iso-9001-10007-quality-cmii.pdf
- SAE EIA-649C – https://saemobilus.sae.org/standards/eia649c-configuration-management-standard
- EIA-649 five functions – https://Www.wikipedia.org/wiki/ANSI%E2%80%93EIA%E2%80%93649
- NASA configuration management (baselines, ECPs) – https://www.nasa.gov/seh/6-5-configuration-management
- ISO 14224:2016 – https://www.iso.org/standard/64076.html
- OSHA PSM 1910.119 – https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-H/section-1910.119
