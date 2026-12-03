# Integrated management system kit

A documentation kit for an automotive parts plant that wants one management system for quality and environment: IATF 16949, ISO 9001 and ISO 14001 together. It holds a manual, policies, system procedures, operating procedures and formats, written in plain language, with the Word and Excel files a plant actually works in.

It has two uses. It is the documented system behind the two simulated automotive plants in [`twin/`](../twin/README.md), and it is a free starter kit for partner manufacturers that do not yet have a complete system of their own. The twin's tablet plant is outside this kit: pharma works to GMP, which these three standards do not cover.

**Status: all four levels are written.** Manual, policies, 35 system procedures, 32 operating procedures for the two simulated automotive plants, and 83 formats. A kit is a starting point. It is not a certificate, and it has not been reviewed by a certification auditor.

## What is in it

| Level | Contents | In the kit |
|---|-----|-----|
| 1 | Manual with process map, customer-requirement matrix and laboratory scope; clause cross-reference; four policies | 6 documents |
| 2 | System procedures | 35. P-01 to P-18: every documented process IATF 16949:2016 asks for by name, plus document control, risk, management review, contingency planning and the three core environmental procedures. P-19 to P-35: customer requirements and order review, production control, maintenance and tooling, traceability, customer property, storage and dispatch, inspection and release, purchasing and receiving inspection, monitoring and customer satisfaction, warranty, objectives, communication, plant layout, knowledge, waste, chemicals, energy and environmental monitoring |
| 3 | Operating procedures for the two simulated automotive plants | 32. SOP-00: how to write an operating procedure. SOP-B-01 to SOP-B-15, the fastener plant: wire coils, die change, heading, thread rolling, heat treatment, plating, loading the baking oven, baking, the back-up for the lot timer, bath analysis, hardness testing, final inspection, dispatch, the effluent plant and chemical handling. SOP-M-01 to SOP-M-10, the moulding plant: resin, drying, moulding, mould change, start-up and purging, camera check, clip fitting, final inspection, dispatch and mould service. SOP-G-01 to SOP-G-06, every area: shift start and hand-over, red tag, stop-call-wait, waste, spills and gauges |
| 4 | Formats and registers | 83 Excel workbooks, 111 sheets. F-01 to F-61 belong to the system procedures. F-62 to F-83 are the check sheets of the operating procedures, a one-point lesson and a one-page work instruction sheet |

The full list with links is in [INDEX.md](INDEX.md). The formats are described in [formats/README.md](formats/README.md). [IMS-M-02](manual/IMS-M-02-clause-cross-reference.md) shows which document answers which clause.

## How it is organised

| Folder | Holds |
|---|-----|
| `manual/`, `policies/`, `procedures/`, `operating-procedures/` | The documents, as Markdown. These are the source |
| `formats/` | The specification of every format: fields, columns, drop-down lists, formulas and example entries. `formats.py` holds F-01 to F-29, `formats_2.py` F-30 to F-61, `formats_3.py` F-62 to F-83, `spec.py` the building blocks |
| `office/` | The same documents as Word files and the formats as Excel files, built from the sources. Do not edit these by hand |
| `tools/` | The build script and the Word reference styles |

Every system procedure has the same sections: purpose, scope, who does what, the procedure as numbered steps with the record each step leaves, records with retention, measures, and the clauses it answers. Every operating procedure has the eight sections of SOP-00: purpose, why it matters, what must be in place, the steps with their key points and reasons, checks and limits, what to do when something is not normal, records, and revision history. Every workbook has the same layout: cream cells to type in, grey italic example entries to overwrite, light grey cells that hold formulas.

The example entries tell one story from each simulated plant, so that the formats show how real records connect. In the fastener plant, plated bolts were baked late after an oven failed, and the complaint runs through the 8D report, the risk register, the PFMEA, the control plan, the change request, the error-proofing list and the contingency plan, and on into the breakdown history, the customer scorecard, the warranty register, the lessons learned and the planning review for another oven. A good lot of 3 February 2026 is followed the other way, record by record: the check sheets of heading, thread rolling and heat treatment, the plating log, the baking log, the travel card, the inspection report with its 48-hour test, the dispatch checklist and a timed traceability exercise. In the moulding plant, a mould service that was put off left clip towers incomplete where the camera does not look, and a customer rejected a lot. That event appears in the complaint register, the nonconformance report, the hold area register, the sorting instruction, the mould service check sheet, the tool life record, the set-up approval after the service, the improvement register, the lessons learned and a one-point lesson. Shot counts, reject counts, limits, times and cycle times are those of the simulation in `twin/`; where the simulation has no value, the entry is an example. All of it is simulated.

## Using it in a plant

| Step | What to do |
|---|-----|
| 1 | Copy the kit. Fill in the placeholders in square brackets: company, site, products, names. The build script can do this for all files at once |
| 2 | Read IMS-M-01 and correct it until it describes your plant: scope, processes, owners, measures, customers |
| 3 | Take each procedure to the people who do the work. Change the procedure where your practice is different and sound; change the practice where the procedure shows a gap. Delete what does not apply |
| 4 | Write the operating procedures for your own machines. SOP-00 says how; the others show what a finished one looks like. Take every limit from your own control plans and set-up sheets |
| 5 | Replace every starting value with your own: time limits, retention periods, targets, rating thresholds, audit frequencies. Customer requirements override all of them |
| 6 | Fill the registers with your own data: documents, risks, gauges, suppliers, aspects, legal requirements. Delete the example rows |
| 7 | Audit yourself against IMS-M-02 before a certification body does |

## Editions of the standards

Checked on 2 December 2026.

| Standard | Edition the kit follows | Status |
|---|---|-----|
| ISO 9001 | ISO 9001:2026, sixth edition | Published 16 September 2026. Certificates to the 2015 edition must move to it by 30 September 2029 |
| ISO 14001 | ISO 14001:2026, fourth edition | Published 15 April 2026. Certificates to the 2015 edition must move to it by spring 2029 |
| IATF 16949 | IATF 16949:2016, first edition, with its Sanctioned Interpretations | Still the only edition a plant can be certified to. It is written on ISO 9001:2015. A second edition is in preparation, with publication planned for mid-2027; that date is indicative |
| ISO 19011 | ISO 19011:2026 | Guidance for audits, published 27 May 2026 |
| Core tools | APQP 3rd edition, Control Plan 1st edition, PPAP 4th edition, AIAG & VDA FMEA Handbook 1st edition, MSA 4th edition, AIAG & VDA SPC Manual 1st edition | The SPC manual is new in July 2026. Follow the edition your customer names |

Because IATF 16949:2016 rests on the 2015 edition of ISO 9001, an IATF plant is audited to that pair until the second edition arrives. The kit meets that pair and already includes what ISO 9001:2026 adds, so the later move should be small.

Sources: [ISO, ISO 9001:2026](https://www.iso.org/standard/9001) · [ANSI, ISO 14001:2026 transition](https://blog.ansi.org/anab/iso-14001-2026-key-changes-and-how-to-prepare/) · [UKAS, gap analysis summary for ISO 14001:2026](https://www.ukas.com/wp-content/uploads/2026/05/2026.05.07-Technical-Bulletin-EMS-ISO-14001-2026-Appendix-A-Gap-analysis-summary.pdf) · [IATF Global Oversight, communiqué SC-2026-005](https://www.iatfglobaloversight.org/) · [Quality Magazine, key dates for 2026 standards](https://www.qualitymag.com/articles/100109-quality-in-2026-new-standards-smarter-inspection-and-the-shift-to-prevention) · [AIAG, core tool manuals](https://www.aiag.org/training-and-resources/manuals) · [9001Simplified, ISO 9001:2026 changes](https://www.9001simplified.com/learn/iso-9001-2026-changes.php)

## What to know before relying on it

| Point | Detail |
|---|-----|
| The standards are not reproduced | Their text is copyrighted. The kit states the requirements in its own words and gives clause numbers. Buy the standards and the core tool manuals, and read them alongside |
| 2026 clause numbers come from summaries | The clause numbers given for ISO 9001:2026 and ISO 14001:2026 were taken from summaries by accreditation and certification bodies, not from the standards themselves. Published summaries do not all agree on the numbering inside clause 10 of ISO 14001:2026. Check against your own copies |
| Customer-specific requirements are not included | Each vehicle maker and tier-one customer adds its own. Enter them in Annex A of IMS-M-01 and change the procedures to match |
| The legal register is a form, not legal advice | Example rows show how an entry looks. Complete the register for your country and state with a legal adviser |
| Numbers are starting values | Time limits, retention periods, targets and thresholds are reasonable defaults, not requirements of the standards, except where a document says so |
| Operating procedures are worked examples | They describe the machines of the two simulated automotive plants. Limits that come from the simulation are given as they are. Process values the simulation does not have, such as bath concentrations, barrel loads or barrel temperatures, are examples, most of them in square brackets. None is a validated process |
| Occupational health and safety is out of scope | ISO 45001 is not covered. The operating procedures name protective equipment and lock-out where the work needs them; those notes are reminders, not a risk assessment |
| Calculations are simple and visible | Equipment effectiveness, capability indices, control limits, parts per million, capacity and due dates are ordinary spreadsheet formulas that you can read in the cells. They follow the usual textbook definitions. Where a customer defines a measure differently, change the formula |
| Checked in LibreOffice only | The Word and Excel files were built, recalculated and printed with LibreOffice. They have not been opened in Microsoft Word or Excel |
| Not yet reviewed by an auditor | No certification auditor or practising quality head has reviewed the kit. That review is the next step before it is given to partners |

## Building the Word and Excel files

```bash
pip install python-docx openpyxl          # pandoc must also be installed
python3 qms-kit/tools/build.py            # checks cross-references, then writes qms-kit/office/, INDEX.md and formats/README.md
python3 qms-kit/tools/build.py --check    # only the cross-reference check
python3 qms-kit/tools/build.py --config my-plant.json --out my-plant-kit --zip my-plant-kit.zip
python3 qms-kit/tools/build.py --recalc recalc.py    # optional: also store formula results, for viewers that do not calculate
```

`my-plant.json` maps placeholders to your values:

```json
{ "Company": "Example Fasteners Ltd", "Site address": "Plot 12, Industrial Area, Example City", "Plant head": "A. Sharma", "Effective date": "1 April 2027" }
```

The build refuses to run if a document refers to a document, format or section that does not exist, if a format is not mentioned in its own procedure, or if a format's retention period differs from the records table of that procedure. Excel formulas calculate when a workbook is opened; some depend on today's date, so due dates and overdue flags change from day to day. With `--recalc`, the build runs the given script as `python SCRIPT workbook.xlsx` on every workbook; the script is expected to open the workbook in LibreOffice and save the calculated values into it, which is how the files in `office/` were made.
