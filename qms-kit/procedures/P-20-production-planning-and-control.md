# P-20 Production planning and control

| Document no. | Revision | Effective date | Process owner | Approved by |
|---|---|---|---|---|
| P-20 | 00 | [Effective date] | Production head | [Plant head] |

## 1. Purpose

To schedule production so that customer orders are met, and to run every job under controlled conditions: the right instructions, a verified set-up, checks at the planned frequency and a defined reaction when something is wrong.

## 2. Scope

Scheduling and all manufacturing operations at [Site address], on all shifts. The control plan itself is written under P-06. Machine-specific steps are in the operating procedures of each area.

## 3. Terms

| Term | Meaning |
|---|----------|
| Standard work | The documents at a workstation that tell the operator how to do the job: work instruction, control plan extract, visual standards, reaction plan, safety rules |
| Set-up | Preparing a machine for a job: tools, program, parameters, material |
| First-off, last-off | The first good part after a set-up and the last part of a run, checked and kept for comparison |
| Special process | A process whose result cannot be fully checked on the part afterwards, for example heat treatment, plating, baking or welding |
| Significant process event | Something that can change the output: tool change, repair, parameter change, material lot change, power interruption |

## 4. Who does what

| Role | Responsibility |
|---|----------|
| Planning head | Production plan, material plan, schedule adherence |
| Production head | Controlled conditions on every shift, production records |
| Shift supervisor | Assigns qualified people, approves starts, reacts to problems, hands over to the next shift |
| Setter | Sets up the job and records the set-up |
| Operator | Follows standard work, makes the checks, stops and calls when a check fails |
| Inspector | Approves first-off parts |

## 5. Procedure

### 5.1 Scheduling

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | Each week, build the production plan from customer orders and schedules, stock, capacity, shared machines, lead times, supplier delivery performance, and the maintenance and calibration plans | Planning head | F-32 |
| 2 | Plan to the customer's delivery pattern, including just-in-time supply where required. Release the plan to production and stores | Planning head | F-32 |
| 3 | Follow each order through its key stages in the planning system. Record actual output against plan every day | Planning head | F-32 |
| 4 | When the plan cannot be met, replan at once and tell the customer representative. A delay that will reach the customer is handled under P-18 | Planning head | F-32 |

### 5.2 Before a job starts

The shift supervisor confirms that these are in place at the station:

| Item | Requirement |
|---|-----|
| Standard work | Current revision, legible, in a language the operator reads, within reach |
| Operator | At skill level 3 or above for the station, or working with a trainer, per F-06 |
| Material | Identified, released, and the lot recorded on the travel card |
| Gauges and error-proofing devices | Calibrated; devices challenged as F-23 requires |
| Machine and tool | Preventive maintenance and tool service not overdue |

### 5.3 Verifying the set-up

A set-up is verified at the first run of a job, after a change of material, and after any job change that needs a new set-up.

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | Set up to the set-up sheet: tool, program, parameters within the window in the control plan | Setter | F-33 |
| 2 | Check the first-off part against the control plan, using statistical verification where the control plan calls for it | Setter, then inspector | F-33 |
| 3 | Approve the start. No production runs before approval | Inspector | F-33 |
| 4 | Keep the first-off part at the station. At the end of the run, check the last-off part and compare the two | Operator, inspector | F-33 |
| 5 | Keep the last-off part with the tool for comparison at the next run, where the control plan says so | Setter | F-33 |

### 5.4 Running the job

1. Process parameters stay inside the window in the control plan. A parameter is moved outside its window only through P-08. Moving a setting to hide a defect is forbidden: a rising reject rate is a reason to stop and call, not to adjust.
2. Checks are made at the frequency in the control plan, and actual values are recorded for measured characteristics.
3. Special characteristics are followed on control charts where the control plan requires it.
4. Output, rejects by defect, stoppages and every significant process event are recorded each shift.
5. When a check fails, or a process becomes unstable or not capable, the reaction plan applies: stop, hold everything made since the last good check, inspect it 100 percent as needed, and inform the supervisor. The cause is corrected under P-11 before the job continues at normal checks.

### 5.5 Special processes

Each special process is validated before use and again every year, and after any change of equipment, material, method or parameter window.

| What is validated | Evidence |
|---|-----|
| Equipment | Able to hold the parameters across the working zone; instruments calibrated |
| Parameters | A defined window for each, proven by tests on parts |
| People | Operators and setters qualified for the process |
| Records | Parameters recorded for every lot or load, so that each lot can be shown to have been processed correctly |

### 5.6 After a shutdown

After a planned shutdown, such as a weekly stop or a holiday, and after an unplanned one, such as a breakdown or a power cut, the restart checks in F-35 are completed before product is accepted: condition of machine and tool, parameters, material left in the process, error-proofing devices, and a first-off approval as in 5.3. Parts that were in the process when it stopped are treated as suspect unless the operating procedure says otherwise. After an emergency stop, P-18, section 5.5 also applies.

### 5.7 Shift hand-over

The outgoing supervisor hands over in person and in writing: output against plan, quality problems and lots on hold, machines down, temporary controls in use under P-08, and safety or environmental concerns.

## 6. Records

| Record | Format | Kept by | Kept for |
|---|---|---|---|
| Production plan and adherence | F-32 | Planning head | 1 year |
| Set-up and first-piece approval | F-33 | Production head | 3 years |
| Daily production report | F-34 | Production head | 3 years |
| Restart checklist | F-35 | Production head | 3 years |
| Validation of special processes | Validation report | Engineering head | Life of the part plus one calendar year |

## 7. Measures

| Measure | Target | Reviewed |
|---|---|---|
| Schedule adherence | [Target] | Weekly |
| First-pass yield | [Target] | Daily |
| Overall equipment effectiveness of key machines | [Target] | Monthly |
| Jobs started without set-up approval | None | Each audit |
| Parameter changes outside the window without a change request | None | Each audit |

## 8. Requirements this procedure answers

| Standard | Clauses |
|---|---|
| IATF 16949:2016 with ISO 9001:2015 | 8.1, 8.5.1, 8.5.1.1 to 8.5.1.4, 8.5.1.7, 9.1.1.1 |
| ISO 9001:2026 | 8.1, 8.5.1 |
| ISO 14001:2026 | 8.1 |

## 9. Revision history

| Rev | Date | Change | Approved by |
|---|---|-----|---|
| 00 | [Effective date] | First issue | [Plant head] |
