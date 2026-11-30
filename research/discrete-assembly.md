# Discrete Assembly (non-automotive) – Standards, Frameworks and Record Types

Research reference for group A verticals other than automotive (see [automotive.md](automotive.md)). Many of these industries borrow automotive methods: APQP, PPAP, FMEA and 8D appear in aerospace, rail and medical devices under different names.

---

## 1. Framework map

| Vertical | QMS / sector standard | Product approval and risk | India regulator / approval |
|---|---|---|---|
| **Aerospace** | AS9100 (aerospace QMS) | AS9102 first article inspection (FAI); AS9145 APQP/PPAP for aerospace; Nadcap for special processes | DGAQA (quality assurance) and CEMILAC (design/airworthiness) for military; DGCA for civil |
| **Defence** | ISO 9001 plus AQAP-type contract QA requirements | Quality Assurance Plans, acceptance testing, configuration control | DGQA (army, navy, common stores); DGAQA for airborne stores; self-certification scheme for proven vendors |
| **Rail** | ISO/TS 22163 (IRIS) | EN 50126 RAMS, EN 50128 software, EN 50129 safety | RDSO vendor registration and approval, Indian Railway Standards (IRS) |
| **Heavy engineering / pressure equipment** | ISO 9001, ISO 3834 (welding quality) | ASME codes (e.g. Section VIII vessels, Section IX weld qualification), NDT | Indian Boiler Regulations (IBR) for boilers and pressure parts |
| **Machine tools** | ISO 9001 | ISO 230 (machine tool test codes: geometric accuracy, positioning) | – |
| **White goods / consumer durables** | ISO 9001 | Reliability and life testing, field-failure analysis | BIS Quality Control Orders for appliance safety; BEE energy labelling |
| **Medical devices** | ISO 13485 | ISO 14971 risk management; IEC 62304 software life cycle; design history file | CDSCO under Medical Devices Rules 2017 (risk classes A–D) |
| **Agri & construction equipment** | ISO 9001 / IATF 16949 at component level | Pre-delivery inspection, warranty, field testing | CMVR type approval for tractors and construction equipment vehicles |

---

## 2. Vertical detail

### 2.1 Aerospace

| Item | Detail |
|---|---|
| Key records | **AS9102 FAI reports** (design characteristics accountability, raw material and special-process traceability, measurement results); AS9145 APQP/PPAP packages; NCRs and **MRB / concession** decisions; Nadcap special-process audits; configuration and key-characteristic records; MRO task cards and defect reports |
| Typical problems | Non-conformance against drawing, escapes to customer, special-process (heat treat, NDT, chemical processing) failures, documentation and traceability gaps, FOD |
| AI tasks | Review an FAI for completeness; make MRB disposition decisions; trace a defect to its special process; interpret NDT results |
| Note | Changes to design or process require a full or partial **re-FAI**. These delta-FAI records are good training material on change-impact reasoning |

### 2.2 Defence

| Item | Detail |
|---|---|
| Key records | Quality Assurance Plans (QAPs), acceptance test procedures and reports, inspection reports by the QA authority, configuration control records, defect investigation reports, field trial reports |
| Typical problems | Qualification test failures, configuration mismatch, obsolescence, documentation non-conformance |
| AI tasks | Draft or check a QAP; analyse a qualification test failure; check configuration status |
| Sensitivity | **High.** Much defence data is classified or export-controlled. Limit scope to non-classified commercial-grade items, or use expert re-enactment only |

### 2.3 Rail

| Item | Detail |
|---|---|
| Key records | RDSO vendor registration and quality audit records; type test and routine test reports; **RAMS** analyses (reliability predictions, FMECA, hazard logs); IRIS audit findings; in-service failure reports |
| Typical problems | In-service failures of bogie, brake, coupler and electrical items; weld defects; hazard log open items |
| AI tasks | Build a hazard log entry; analyse an in-service failure; prepare for a vendor quality audit |

### 2.4 Heavy engineering & pressure equipment

| Item | Detail |
|---|---|
| Key records | Welding procedure specifications (WPS), procedure qualification records (PQR), welder qualifications, NDT reports (RT, UT, MPI, DPT), hydro-test reports, inspection and test plans (ITPs), third-party inspection reports, IBR approvals |
| Typical problems | Weld porosity, lack of fusion, cracks, dimensional distortion, NDT rejections, hydro-test leaks |
| AI tasks | Check a WPS/PQR against code; disposition NDT indications; plan repairs |

### 2.5 Machine tools

| Item | Detail |
|---|---|
| Key records | Assembly and alignment test charts (ISO 230), laser and ballbar calibration results, run-off reports, field service and breakdown records, spindle and axis failure analyses |
| Typical problems | Geometric errors, thermal drift, spindle failures, servo tuning problems, positioning repeatability |
| AI tasks | Interpret ISO 230 alignment results; diagnose a field service failure |

### 2.6 White goods / consumer durables

| Item | Detail |
|---|---|
| Key records | Line quality (first-pass yield), reliability and life test results, field failures and warranty claims, service call data, BIS test reports |
| Typical problems | Compressor and motor failures, leaks, noise, PCB failures, cosmetic defects |
| AI tasks | Analyse warranty trends; link field failures to production lots; set reliability test plans |

### 2.7 Medical devices

| Item | Detail |
|---|---|
| Key records | Design history file (design inputs/outputs, verification, validation, design reviews), **ISO 14971 risk management file**, device master file and plant master file (MDR 2017), complaint and vigilance records, CAPA, process validation (IQ/OQ/PQ), software records (IEC 62304) |
| Typical problems | Design verification failures, complaint trends, sterilisation and packaging validation failures, software anomalies |
| AI tasks | Build a risk management file entry; assess a complaint for reportability; write a CAPA; check design traceability |
| Sensitivity | Exclude all patient data and any adverse-event detail that could identify a person |

### 2.8 Agri & construction equipment

| Item | Detail |
|---|---|
| Key records | Assembly quality audits, pre-delivery inspection (PDI) checklists, warranty and field-failure reports, durability test results |
| Typical problems | Hydraulic leaks, transmission and PTO failures, structural cracks, electrical failures in the field |
| AI tasks | Analyse field failures with operating-condition context; plan durability tests |

---

## 3. Priority for partner outreach

| Priority | Vertical | Why |
|---|---|---|
| 1 | **Aerospace (Tier-2/3 machining and special-process suppliers)** | FAI and MRB records are highly structured; strong Bengaluru and Hyderabad supply base |
| 1 | **Medical devices** | Strong documentation culture (DHF, risk files, CAPA); MDR 2017 is driving records |
| 2 | Rail, heavy engineering | Good records (RAMS, NDT, WPS/PQR); fewer, larger partners |
| 2 | White goods, agri & construction | Rich warranty and field data; mostly held by OEMs |
| 3 | Defence, machine tools | Defence is sensitive; machine tools have a smaller supplier base |

---

## Sources

- AS9145 APQP/PPAP (AIA white paper) – https://www.aia-aerospace.org/wp-content/uploads/Contracting-Quality-Early_White-Paper.pdf
- AS9100 production process verification and AS9102 FAI (LRQA) – https://www.lrqa.com/en-in/insights/articles/verify-production-process-as9100/
- CEMILAC and DGAQA roles (DRDO) – https://Drdo.Gov.In/drdo/sites/default/files/inline-files/IMAP2023.pdf
- DGQA and DGAQA (Department of Defence Production) – https://ddpmod.gov.in/node/88178
- DGAQA firm approval (AFQMS) – https://www.ddpmod.gov.in/sites/default/files/16c12efc7b356d915bcf287ae59dbfc683d65365cac85e1543e93b3c18a8470b/3c8934a065ae67006ac0fb79240b3f9e8e6c2bee095afc309d42e1b46dad23cc.pdf
- RDSO vendor registration – https://rdso.indianrailways.gov.in/uploads/files/2025-07-25-Final%20QO%20D%208%201%205%20%20Ver%20%202%206%20Application%20for%20registration%20of%20vendor.pdf
- RDSO EN 50126 RAMS proof of concept – https://rdso.indianrailways.gov.in/uploads/Letter%20for%20comments%20on%20draft%20POC%20scope%20and%20other%20term%20and%20conditions_11_09_24.pdf
- CENELAC rail standards EN 50126/50128/50129 (TÜV SÜD) – https://www.tuvsud.com/en-in/services/testing/functional-safety-testing-for-the-rail-industry
- Medical Devices Rules 2017 (CDSCO) – https://cdsco.gov.in/opencms/opencms/hi/Medical-Device/Medical-Device-Diagnostics/
- MDR 2017 regulatory pathway (CDSCO) – https://cdsco.gov.in/opencms/export/sites/CDSCO_WEB/Pdf-documents/medical-device/RegulatoryMDR-2017.pdf
- BIS appliance safety QCO (2024) – https://services.bis.gov.in/tmp/Circular_dj4i_2024-09-24.pdf
