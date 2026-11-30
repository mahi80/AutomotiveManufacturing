# Automotive – Standards, Frameworks and Record Types

Research reference for the automotive vertical. It sets out which quality frameworks automotive suppliers work under and which records each one generates. These records are what we ask partners to license.

---

## 1. Framework map

| Layer | Framework | What it governs | Records it produces |
|---|---|---|---|
| **QMS** | **IATF 16949:2016** (replaced ISO/TS 16949:2009; includes ISO 9001:2015) | Automotive quality management system, plus each OEM's customer-specific requirements (CSRs) | Product-safety process, problem-solving, error-proofing, warranty, field-failure records, internal audits |
| **Core tools (AIAG)** | APQP, Control Plan, PPAP, FMEA, MSA, SPC | Product and process planning, risk analysis, approval, measurement, process control | APQP gateway packs, control plans, PPAP packages, FMEAs, MSA studies, SPC charts |
| **FMEA method** | **AIAG & VDA FMEA Handbook (2019)**; SAE J1739:2021 | 7-step FMEA; DFMEA, PFMEA, supplemental **FMEA-MSR**; Action Priority (AP) replaces RPN | DFMEA, PFMEA, FMEA-MSR worksheets, structure/function/failure nets |
| **German OEM (VDA)** | VDA 6.3 (process audit, 2023), VDA 6.5 (product audit), VDA 2 / PPF (≈ PPAP), Maturity Level Assurance (MLA), VDA 6.1, VDA 6.4 | Process and product audits, part release, new-part maturity | VDA 6.3 audit reports and scores, PPF reports, MLA milestone reports |
| **Special processes (AIAG CQI)** | CQI-9 heat treat, CQI-11 plating, CQI-12 coating, CQI-15 welding, CQI-17 soldering, CQI-23 molding, CQI-27 casting, CQI-29 brazing, CQI-30 rubber | Annual self-assessments and process tables for special processes | CQI self-assessments, process-table checks, pyrometry (TUS/SAT), job audits |
| **Shop-floor quality (AIAG CQI)** | CQI-8 layered process audits, CQI-14 warranty management, CQI-19 sub-tier supplier management, CQI-20 effective problem solving | Audits, warranty, supplier management, root-cause discipline | LPA checklists, warranty/NTF analyses, sub-tier supplier records, problem-solving reports |
| **E/E and software** | ISO 26262 (functional safety, ASIL A–D), Automotive SPICE (ASPICE), ISO/SAE 21434 (cybersecurity), ISO 21448 (SOTIF) | Safety and software development for electronic systems | Hazard analyses (HARA), safety cases, requirement traceability, ASPICE work products, TARA |
| **India regulatory** | CMVR / AIS standards (ARAI, ICAT), BIS certification and Quality Control Orders, MSME ZED certification | Type approval, conformity of production, mandatory product standards | Homologation and CoP test reports, BIS licence records, ZED assessments |

**Correction to earlier version:** ISO/TS 16949 was replaced by IATF 16949 in 2016. Clause references below are IATF 16949:2016.

---

## 2. Record catalogue by lifecycle stage

Grouped by APQP phase so each record can become a **multi-step task** that mirrors real engineering flow (for example, DFMEA → special characteristics → PFMEA → control plan → PPAP).

### 2.1 Planning and product design

| Record | Description | Source framework | AI task it enables |
|---|---|---|---|
| APQP project plan and gateway reviews | Timing plan, deliverables, risk register per phase | APQP | Project-risk assessment, gateway readiness review |
| Feasibility commitment | Team sign-off that design can be manufactured at volume | APQP | Feasibility judgement from drawings and specs |
| **DFMEA** | Design failure modes, effects, causes, prevention/detection, AP | AIAG-VDA FMEA | Write/extend a DFMEA; rate S/O/D; assign AP |
| **System FMEA / FMEA-MSR** | System-level failures; diagnostic monitoring and system response in use | AIAG-VDA FMEA | Analyse system interactions and fault-response logic |
| **Special characteristics list** | Safety (CC) and significant (SC) characteristics flowing from design to process | IATF 16949, CSRs | Identify and classify special characteristics |
| **DVP&R** | Design verification plan and report: tests, criteria, results | APQP | Plan validation; interpret test results |
| Design reviews and drawing revisions | GD&T, tolerance stack-ups, review minutes | APQP | Review a drawing for manufacturability and risk |
| Product-safety records | Safety-related product identification, approvals, escalation | IATF 16949 §4.4.1.2 | Product-safety impact assessment |

### 2.2 Process design and development

| Record | Description | Source framework | AI task it enables |
|---|---|---|---|
| Process flow diagram | Sequence of operations, inspection points | APQP / PPAP | Build a process flow from a part drawing |
| **PFMEA** | Process failure modes linked to DFMEA and control plan | AIAG-VDA FMEA | Write PFMEA; link to DFMEA; set controls |
| **Control plan** (prototype, pre-launch, production) | Characteristics, methods, sample size/frequency, reaction plan | AIAG Control Plan manual | Derive control plan from PFMEA |
| Floor plan, work instructions, packaging spec | Layout and operator instructions | APQP | Draft work instructions |
| Error-proofing (poka-yoke) records | Device list, verification checks | IATF 16949 §10.2.4 | Propose and validate error-proofing |
| MSA plan | Planned gauge studies per characteristic | MSA | Select the right MSA method |

### 2.3 Product and process validation

| Record | Description | Source framework | AI task it enables |
|---|---|---|---|
| **PPAP package (18 elements)** | Design records, ECNs, customer approval, DFMEA, process flow, PFMEA, control plan, MSA, dimensional results, material/performance tests, initial process studies, lab documentation, AAR, sample parts, master sample, checking aids, CSRs, PSW | AIAG PPAP | Review a PPAP for completeness and errors; decide approve/reject |
| VDA 2 / PPF report | German equivalent of PPAP | VDA 2 | Same as above for VDA customers |
| **MSA studies** | Gauge R&R, bias, linearity, stability, attribute agreement | AIAG MSA | Interpret MSA results; decide gauge acceptability |
| Initial process studies | Cpk/Ppk on special characteristics | SPC / PPAP | Judge capability; recommend actions |
| Run-at-rate / significant production run | Capacity and quality at quoted rate | PPAP / CSRs | Capacity assessment |
| Maturity Level Assurance reports | Milestone-based new-part maturity | VDA MLA | Launch-readiness assessment |

### 2.4 Series production

| Record | Description | Source framework | AI task it enables |
|---|---|---|---|
| **SPC charts and capability trends** | Control charts, out-of-control actions | AIAG & VDA SPC | Spot special causes; recommend reaction |
| Inspection and CMM reports | Dimensional results by lot | Control plan | Find drift and link it to causes |
| **NCRs and deviation / concession requests** | Nonconforming product, disposition | IATF 16949 §8.7 | Disposition decisions (scrap, rework, use-as-is) |
| **Layered process audits** | Daily/weekly audits by multiple management layers | CQI-8 | Analyse audit findings for trends |
| **VDA 6.3 / 6.5 audit reports** | Process and product audit scores and findings | VDA | Score an audit; write the action plan |
| **CQI special-process self-assessments** | Annual assessments, process tables, job audits | CQI-9/11/12/15/23/27/30 | Assess compliance; find gaps |
| Engineering change (ECR/ECN) | Change request, impact, revalidation, re-PPAP | IATF 16949 / PPAP | Change impact and re-approval decisions |
| Sub-tier supplier records | Supplier assessments, pass-through characteristics, escalations | CQI-19 | Supplier risk assessment |
| Maintenance / TPM records | Breakdowns, PM, predictive maintenance | IATF 16949 §8.5.1.5 | Fault diagnosis; PM planning |

### 2.5 Problem solving, warranty and feedback

| Record | Description | Source framework | AI task it enables |
|---|---|---|---|
| **8D reports** | D0–D8 problem solving with containment, root cause, verification | Customer requirement; IATF 16949 §10.2.3 | Full 8D from complaint to closure |
| **CAPA records** | Corrective and preventive actions with effectiveness check | IATF 16949 §10.2 | Action planning; effectiveness judgement |
| Root-cause analyses | 5-Why, fishbone, is/is-not, fault tree | CQI-20 | Root-cause reasoning from evidence |
| **Customer complaints and field-failure analysis** | Returned-part analysis, including no-trouble-found (NTF) | IATF 16949 §10.2.6 | Diagnose returned parts; NTF decision |
| **Warranty claims and analysis** | Claim data, trends, chargebacks, root cause | IATF 16949 §10.2.5, CQI-14 | Warranty trend analysis; supplier accountability |
| Lessons learned | Cross-programme knowledge base | IATF 16949 / FMEA | Apply past lessons to a new design or process |

### 2.6 E/E and software (EV, electronics suppliers)

| Record | Description | Source framework | AI task it enables |
|---|---|---|---|
| HARA and safety goals | Hazards, ASIL ratings | ISO 26262 | Rate hazards; derive safety goals |
| Functional and technical safety concepts | Safety mechanisms and allocation | ISO 26262 | Design safety mechanisms |
| Requirements traceability | System → software → test links | ASPICE | Check traceability gaps |
| TARA (threat analysis and risk assessment) | Cyber threats and controls | ISO/SAE 21434 | Assess threats and propose controls |

---

## 3. What to prioritise with partners

| Priority | Records | Why |
|---|---|---|
| **P1** | 8D/CAPA, PFMEA + control plan, NCR dispositions, customer complaints | Every supplier has them; outcomes are known; easy to grade |
| **P1** | DFMEA + special characteristics + DVP&R (design-responsible suppliers only) | High value; links design and process reasoning |
| **P2** | PPAP packages, MSA studies, SPC data, engineering changes | Structured; supports approve/reject tasks |
| **P2** | VDA 6.3 / LPA / CQI assessments | Audit-scoring tasks with clear rubrics |
| **P3** | Warranty and field returns, sub-tier supplier records | Very valuable, but often sit with OEMs and are more sensitive |
| **P3** | ISO 26262 / ASPICE work products | Niche; only for E/E and software suppliers |

---

## 4. Sensitivities specific to automotive

- **Customer-specific requirements (CSRs)** often restrict sharing PPAP and design records. Check each OEM's CSR before including records.
- **Design records** for build-to-print suppliers usually belong to the OEM. Exclude them, or use only the supplier's own process records.
- **Product-safety and warranty records** may relate to recalls or legal matters. Exclude anything under active investigation.
- **VDA standards and AIAG manuals are copyrighted.** We collect partners' *own completed records*, never copies of the standards themselves.

---

## Sources

- AIAG Quality Core Tools – https://aiag.org/quality/quality-core-tools
- AIAG Core Tools pathway – https://go.aiag.org/core-tools
- AIAG & VDA FMEA Handbook – https://aiag.org/FMEA
- AIAG & VDA FMEA release (2019) – https://aiag.org/about/news/2019/06/03/aiag-and-vda-release-new-automotive-fmea-handbook
- AIAG documents related to IATF 16949 (CQI list) – https://aiag.org/quality/iatf16949/related-aiag-documents-and-training-for-iatf-16949-2016
- AIAG special process assessments – https://go.aiag.org/special-process-assessments
- AIAG CQI-14 warranty – https://aiag.org/quality/shop-floor-quality/warranty-management
- AIAG CQI-20 problem solving – https://aiag.org/quality/shop-floor-quality/problem-solving
- IATF 16949 vs ISO/TS 16949 comparison (DNV) – https://www.dnv.com/siteassets/images/pdf-documents/iatf-2009-to-2016-comparison-matrix.pdf
- VDA 6.x volumes (TÜV SÜD) – https://www.tuvsud.com/en-us/services/auditing-and-system-certification/vda-6-x
- VDA 6.3:2023 – https://www.en-standard.eu/vda-6.3-process-audit-auditor-edition
- PPAP overview – https://www.Wikipedia.org/wiki/Production_Part_Approval_Process
- Automotive SPICE and ISO 26262 (MathWorks) – https://au.mathworks.com/discovery/automotive-spice.html
- ISO/SAE 21434 (UL) – https://www.ul.com/insights/quality-management-frameworks-automotive-cybersecurity
- Automotive Industry Standards (India) – https://en.wikipedia.com/wiki/Automotive_Industry_Standards
- India automotive certifications – https://incompliancemag.com/automotive-product-certifications-for-the-indian-market-an-overview/
- MSME ZED certification – https://dcmsme.gov.in/CLCS_TUS_Scheme/ZED_Scheme/Scheme_Guidelines.aspx
