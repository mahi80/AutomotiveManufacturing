# High-Tech Manufacturing – Standards, Frameworks and Record Types

Research reference for group D verticals: electronics / EMS, semiconductors & OSAT, solar modules, and battery cells & packs. Suppliers to automotive in these verticals also follow IATF 16949 and the AIAG core tools (see [automotive.md](automotive.md)).

---

## 1. Framework map

| Vertical | Workmanship / process standards | Qualification / reliability | India regulation |
|---|---|---|---|
| **Electronics / EMS** | IPC J-STD-001 (soldering process requirements), IPC-A-610 (assembly acceptability, Classes 1–3), IPC-7711/7721 (rework and repair), IPC-A-600 (bare boards); AIAG CQI-17 (soldering system assessment) for automotive | Reliability testing, ESD control | BIS compulsory registration for many electronic products |
| **Semiconductors & OSAT** | JEDEC standards; SPC and yield management | JEDEC JESD47 (general qualification); **AEC-Q100** (automotive ICs), AEC-Q101 (discretes); AEC-Q004 zero-defects guideline | India Semiconductor Mission (fabs and OSAT units under development) |
| **Solar modules** | IEC 61215 (design qualification), IEC 61730 (safety) | Electroluminescence (EL) inspection, reliability testing | **BIS registration** (IS 14286 / IS/IEC 61730) and **MNRE ALMM** listing for modules (List-I) and cells (List-II) |
| **Battery cells & packs** | Cell and pack production process controls, BMS validation | IEC 62619 / IEC 62133, UN 38.3 transport tests | **AIS-156** (2/3-wheelers and L category) and **AIS-038 Rev 2** (M and N categories) traction battery safety, phased in from Dec 2022 / Mar 2023; BIS IS 16046 for portable lithium cells |

---

## 2. Electronics / EMS

| Item | Detail |
|---|---|
| Key records | NPI and DFM/DFT review reports; SMT process records (paste print, placement, reflow profiles); **AOI, X-ray, ICT and functional test results**; defect Paretos; rework records; RMA and field-failure analysis; component obsolescence and alternate approvals; ESD audits |
| Typical problems | Solder bridging, voids, tombstoning, insufficient solder, head-in-pillow, component damage, ESD failures, intermittent field failures (no-trouble-found) |
| AI tasks | Classify defects against IPC-A-610 Class 2/3 criteria; diagnose a defect from process data; run an RMA investigation; approve an alternate component |
| India clusters | Noida, Sriperumbudur/Chennai, Bengaluru, Pune |

## 3. Semiconductors & OSAT

| Item | Detail |
|---|---|
| Key records | **Yield excursion** reports; wafer sort and final test bin data; statistical bin / part average testing; failure analysis (FA) reports; qualification reports (JESD47 / AEC-Q100); 8D reports for customer returns; process change notifications (PCNs) |
| Typical problems | Yield excursions, parametric drift, package cracks and delamination, wire bond failures, moisture sensitivity failures, early-life failures |
| AI tasks | Investigate a yield excursion; plan a qualification for a change; write a customer 8D for a returned part; read a PCN for its impact |
| Sensitivity | Process and design data are very sensitive IP. Focus on FA reports and 8Ds, with heavy abstraction |
| India clusters | Dholera and Sanand (Gujarat), Bengaluru, Assam |

## 4. Solar modules

| Item | Detail |
|---|---|
| Key records | **EL image inspection** results and defect classifications; lamination and stringing process control data; flash test (I-V) data; IEC 61215/61730 and BIS test reports; field failure and degradation analyses; ALMM documentation |
| Typical problems | Micro-cracks, cell breakage, hot spots, delamination, potential-induced degradation (PID), soldering defects, power below rating |
| AI tasks | Classify EL images; link defects to stringer and laminator settings; analyse field degradation |
| India clusters | Gujarat, Tamil Nadu, Noida, Telangana |

## 5. Battery cells & packs

| Item | Detail |
|---|---|
| Key records | Cell incoming inspection and grading; formation and ageing data; pack assembly records (welding, torque, insulation tests); **BMS validation** test results; AIS-156 / AIS-038 compliance tests (thermal propagation, protection functions); pack traceability; field thermal events and failure analyses |
| Typical problems | Cell imbalance, weld defects, insulation failures, BMS faults, thermal events, capacity fade |
| AI tasks | Grade and match cells; diagnose pack failures; plan compliance tests; investigate a thermal event |
| Sensitivity | Thermal-event records may relate to accidents or litigation. Exclude any that are under investigation |
| India clusters | Gujarat, Karnataka, Tamil Nadu, Haryana |

---

## 6. Priority for partner outreach

| Priority | Vertical | Why |
|---|---|---|
| 1 | **Electronics / EMS** | High defect volume with clear IPC criteria. Easy to grade. Fast-growing Indian EMS base |
| 1 | **Battery packs (EV 2W/3W)** | AIS-156 compliance has created rich test and traceability records; many MSME pack makers |
| 2 | Solar modules | EL images and process data are well suited to AI tasks; ALMM/BIS records are standardised |
| 3 | Semiconductors & OSAT | High value, but very sensitive IP and an early-stage Indian base |

---

## Sources

- IPC-A-610 and J-STD-001 (ANSI blog) – https://blog.ansi.org/ansi/acceptability-electronic-assemblies-ipc-a-610j-2024/
- IPC standards map (IPC) – https://ipc.org/media/8560/download
- IPC J-STD-001 vs IPC-A-610 (PTC) – https://www.ptc.com/en/blogs/plm/ipc-standards
- AIAG CQI-17 soldering – https://aiag.org/quality/iatf16949/related-aiag-documents-and-training-for-iatf-16949-2016
- JESD47 and AEC-Q100 qualification (TI) – https://www.ti.com/support-quality/faqs/qualification-summary-faqs.html
- AEC-Q100 / JEDEC qualification (NXP) – https://www.nxp.com/products/nxp-product-information/quality/product-qualification:QUALITY__QUALIF
- ALMM framework (Mondaq) – https://www.mondaq.com/india/government-contracts-procurement-ppp/1700030/almmrlmm-compliance-a-regulatory-deep-dive
- BIS IS/IEC 61730 transition (TÜV) – https://tuv.com/ae-en/market-access-services/regulations-and-standards/india-guidelines-for-transition-to-revised-is-iec-61730-1-2023-and-is-iec-61730-19986
- BIS solar module test guidelines – https://cdnbbsr.s3waas.gov.in/s3716e1b8c6cd17b771da77391355749f3/uploads/2025/12/202512191863819974.pdf
- AIS-156 / AIS-038 Rev 2 phases (ACMA) – https://www.acma.in/uploads/ciculer-attachement/EV%20Battery%20Testing%20amendments.pdf
- AIS-156 additional safety requirements (EVreporter) – https://evreporter.com/ais-156-standard-additional-safety-requirements-practitioners-perspective/
- BIS lithium cell standards (IS 16046) – https://www.bis.gov.in/laboratorys/utrf/?lang=en
