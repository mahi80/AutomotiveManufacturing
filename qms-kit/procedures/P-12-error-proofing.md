# P-12 Error-proofing

| Document no. | Revision | Effective date | Process owner | Approved by |
|---|---|---|---|---|
| P-12 | 00 | [Effective date] | Engineering head | [Plant head] |

## 1. Purpose

To decide where a process needs a device or a design that makes an error impossible, or catches it at once, and to make sure such devices keep working.

## 2. Scope

All manufacturing and inspection processes, during process design under P-06 and in series production.

## 3. Terms

| Term | Meaning |
|---|----------|
| Error-proofing | Designing the product, tool or process so that a mistake cannot be made, or is detected before the part moves on |
| Device | A sensor, fixture, pin, interlock, counter, camera or program that does this |
| Challenge part | A part with a known defect, or a known missing feature, used to test that a device reacts |

## 4. Who does what

| Role | Responsibility |
|---|----------|
| Engineering head | Decides the method with the project team, documents it, keeps the device list |
| Production head | Has each device tested as planned, reacts when one fails |
| Maintenance head | Repairs devices and includes them in preventive maintenance |
| Quality head | Controls challenge parts, audits the tests |

## 5. Procedure

### 5.1 When error-proofing is considered

| Trigger | Rule |
|---|-----|
| A safety-related characteristic | Error-proofing is the first choice, under P-03 |
| PFMEA: severity 9 or 10, or high action priority | Error-proofing is evaluated and the decision recorded |
| Other special characteristics | Error-proofing is evaluated against statistical control |
| A complaint or repeated defect whose cause is a human mistake | Error-proofing is evaluated before retraining is accepted as the action |
| A new process or machine | Considered at gate G2 of P-06 |

### 5.2 Choosing the method

The team takes the highest level that is feasible and in proportion to the risk.

| Level | Method | Example |
|---|-----|-----|
| 1 | Remove the possibility of the error by design | A part that fits the fixture only one way round |
| 2 | Prevent the error at the source | The machine does not start unless the right tool and program are loaded |
| 3 | Detect the error and stop before the part is made or moves on | A sensor confirms a component is present before the next stroke |
| 4 | Detect the defect automatically after it is made and separate the part | A camera check with automatic rejection into a locked bin |

### 5.3 Documenting

1. The method is recorded in the PFMEA as a prevention or a detection control.
2. The test and its frequency are recorded in the control plan.
3. Each device has a number and an entry in the device list, F-23: station, what it protects against, how it is tested, with which challenge part, how often, and what to do if it fails.
4. The approved back-up method for each device is listed in F-17.

### 5.4 Testing devices

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | Test each device at the frequency in the control plan, at least at the start of every shift and after every set-up, by running the challenge part or simulating the failure | Operator | F-23 |
| 2 | The test passes only if the device reacts as designed: the machine stops, the part is rejected, the alarm sounds | Operator | F-23 |
| 3 | Challenge parts are marked permanently in a distinct colour, numbered, stored at the station in a fixed place, verified at defined intervals and, where they are measurable, calibrated under P-05 | Quality head | F-08, F-23 |
| 4 | Check that the count of challenge parts is complete after each test, so that none enters production | Operator | F-23 |

### 5.5 When a device fails or is found bypassed

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | Stop the station | Operator | F-23 |
| 2 | Treat all product made since the last passed test as suspect, under P-09 | Shift supervisor | F-18 |
| 3 | Continue production only under the approved back-up control, under P-08 section 5.3 | Shift supervisor, quality head | F-17 |
| 4 | Repair. At restart, challenge every function of the device and record the result | Maintenance head, quality head | F-23 |
| 5 | Find out why it failed or was bypassed, under P-11 | Engineering head | F-18 or F-21 |

Devices are not bypassed. Bypass keys and passwords are held by the maintenance head, and any use is recorded and approved as a temporary change.

## 6. Records

| Record | Format | Kept by | Kept for |
|---|---|---|---|
| Error-proofing device list and test records | F-23 | Production head | 3 years |
| Device failures and reaction | F-17, F-18 | Quality head | 3 years |

## 7. Measures

| Measure | Target | Reviewed |
|---|---|---|
| Device tests done as planned | 100 percent | Weekly |
| Device failures and bypass events | Falling trend | Monthly |
| Safety-related characteristics protected by error-proofing | Rising trend | Quarterly |

## 8. Requirements this procedure answers

| Standard | Clauses |
|---|---|
| IATF 16949:2016 with ISO 9001:2015 | 10.2.4, 8.3.3.2, 8.3.5.2, 8.5.1 |
| ISO 9001:2026 | 8.5.1 |

## 9. Revision history

| Rev | Date | Change | Approved by |
|---|---|-----|---|
| 00 | [Effective date] | First issue | [Plant head] |
