# P-06 Product quality planning and process design

| Document no. | Revision | Effective date | Process owner | Approved by |
|---|---|---|---|---|
| P-06 | 00 | [Effective date] | Engineering head | [Plant head] |

## 1. Purpose

To bring a new or changed part into production so that it meets the customer's requirements from the first lot, by preventing errors during planning instead of finding them after launch.

## 2. Scope

Every new part, and every change large enough to need a new customer approval. The procedure covers the design of the manufacturing process. [Company] does not design products; if that changes, product design steps are added here.

## 3. Terms

| Term | Meaning |
|---|----------|
| APQP | Advanced product quality planning: planning a launch in phases with a review at the end of each |
| PFMEA | Process failure mode and effects analysis: a structured review of what can go wrong in each process step, how badly, how often, and how it would be found |
| Control plan | The list of what is checked on the product and the process at each step, how, how often, and what to do when a check fails |
| PPAP | Production part approval process: the evidence package the customer approves before series supply |
| Special characteristic | A product feature or process setting that affects safety, legal compliance, fit, function or later processing. Carries a symbol |

## 4. Who does what

| Role | Responsibility |
|---|----------|
| Engineering head | Leads the project team, owns the plan, PFMEA, control plan and PPAP |
| Project team: engineering, quality, production, maintenance, purchasing, logistics, and the customer representative | Does the planning work together; no document is written by one person alone |
| Quality head | Measurement studies, capability studies, inspection results, PPAP checks |
| Plant head | Reviews the project at each gate, provides resources |

## 5. Procedure

### 5.1 Phases and gates

| Gate | Phase that ends here | Must be complete to pass |
|---|-----|-----|
| G1 | Plan and define | Customer requirements and customer-specific requirements reviewed; feasibility confirmed by the team under P-19, F-30; special characteristics listed; lessons learned checked in F-57; timing plan, targets and risk list agreed |
| G2 | Process design | Process flow chart; floor layout and capacity analysis under P-31, F-55; PFMEA with actions on high priorities; pre-launch control plan; list of tools, machines and gauges; error-proofing chosen; packaging and work instruction drafts |
| G3 | Tools and equipment ready | Tools, machines and gauges on site and verified; measurement studies acceptable; operators trained; suppliers' parts approved; preventive maintenance plan |
| G4 | Product and process validation | Significant production run at the planned rate; capability of special characteristics; full dimensional and material results; production control plan; PPAP submitted and approved |
| G5 | Launch review | Early production results, customer feedback, open actions closed, lessons learned recorded in F-57, hand-over to production |

The team records each gate review in F-09. A gate is passed only with the plant head's signature. Open points carry an owner and a date. Gate status, quality risks, costs and timing are reported to management review.

### 5.2 Inputs

At the start the team collects: drawings and specifications with their revision level; customer-specific requirements; special characteristics named by the customer; legal requirements for the product; targets for quality, capability, rate, timing and cost; results and lessons from similar parts, including complaints and field failures; alternatives for the manufacturing process; needs for handling, ergonomics, packaging and the environment.

### 5.3 Special characteristics

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | List every special characteristic the customer has marked | Engineering head | F-09 |
| 2 | Add those the team finds in its own risk analysis: process settings that drive a customer-marked feature, and failure effects with high severity | Project team | F-11 |
| 3 | Use the customer's symbols. Where our own symbols are used, keep a conversion table and give it to the customer on request | Engineering head | Symbol table in F-09 |
| 4 | Carry each characteristic, with its symbol, through the drawing, process flow chart, PFMEA, control plan and the work instruction at the station | Engineering head | F-10, F-11, F-12 |
| 5 | Decide how each one is controlled and monitored: error-proofing, statistical control with a capability target, or 100 percent check | Project team | F-12 |
| 6 | Obtain customer approvals where the customer asks for them. Safety-related characteristics also follow P-03 | Engineering head | Approval on F-11, F-12 |

### 5.4 Process flow, PFMEA and control plan

1. The process flow chart, F-10, shows every step from receipt to dispatch, including inspection, rework, storage and movement.
2. The PFMEA, F-11, follows the steps of the AIAG and VDA handbook: plan, structure, function, failure, risk, optimisation, results. Severity, occurrence and detection are rated with the handbook's tables and the action priority is read from them.
3. High action priority requires an action, or a written reason why the present controls are enough, approved by the plant head. Medium priority should have an action or a recorded reason.
4. The control plan, F-12, takes its steps from the flow chart and its controls from the PFMEA. It exists for pre-launch, with tighter checks, and for production. It names set-up verification, first-off and last-off checks, the control of each special characteristic, and a reaction plan with an owner for every check.
5. Flow chart, PFMEA and control plan are living documents. They are reviewed after any complaint, any change under P-08, any shipped nonconformity, and at least once a year.

### 5.5 Validation and customer approval

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | Make the significant production run with production tools, gauges, people and rate. Unless the customer specifies otherwise: one to eight hours and at least 300 consecutive parts | Production head | Run record in F-09 |
| 2 | Measure: full dimensional results, material and performance tests, capability of special characteristics | Quality head | Results |
| 3 | Judge capability against the customer's targets. Where none are given: above 1.67 accepted; 1.33 to 1.67 needs the customer's agreement; below 1.33 not accepted, improve and repeat or apply 100 percent check | Quality head | Results |
| 4 | Assemble the PPAP package at the level the customer requests, level 3 unless told otherwise, using the checklist | Engineering head | F-13 |
| 5 | Approve suppliers' parts under P-07 before submitting ours | Purchase head | F-14 |
| 6 | Submit. No series shipment before the customer's approval, unless the customer gives a written waiver | Customer representative | Approved warrant |

### 5.6 Launch and hand-over

For the first lots after approval, the pre-launch control plan stays in force until the results are stable for [three months or 10 lots]. The team then records lessons learned, updates the PFMEA and control plan to production status and hands the part over to production at gate G5.

## 6. Records

| Record | Format | Kept by | Kept for |
|---|---|---|---|
| APQP plan and gate reviews | F-09 | Engineering head | Life of the part plus one calendar year |
| Process flow chart, PFMEA, control plan | F-10, F-11, F-12 | Engineering head | Life of the part plus one calendar year |
| PPAP package and customer approval | F-13 | Engineering head | Life of the part plus one calendar year |

## 7. Measures

| Measure | Target | Reviewed |
|---|---|---|
| Gates passed on the planned date | 90 percent or more | Monthly |
| PPAP approved at first submission | 100 percent | Each submission |
| Customer complaints in the first three months of supply | None | Each launch |

## 8. Requirements this procedure answers

| Standard | Clauses |
|---|---|
| IATF 16949:2016 with ISO 9001:2015 | 8.1, 8.3.1.1, 8.3.2.1, 8.3.3.2, 8.3.3.3, 8.3.4.1 to 8.3.4.4, 8.3.5.2, 8.5.1.1 |
| ISO 9001:2026 | 8.1, 8.3 |
| ISO 14001:2026 | 8.1 |

## 9. Revision history

| Rev | Date | Change | Approved by |
|---|---|-----|---|
| 00 | [Effective date] | First issue | [Plant head] |
