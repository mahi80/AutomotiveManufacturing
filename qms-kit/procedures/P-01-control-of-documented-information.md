# P-01 Control of documented information

| Document no. | Revision | Effective date | Process owner | Approved by |
|---|---|---|---|---|
| P-01 | 00 | [Effective date] | IMS coordinator | [Plant head] |

## 1. Purpose

To make sure that the right version of every document is at the place where it is used, that customer engineering specifications are reviewed and put into production in a controlled way, and that records can be found and trusted.

## 2. Scope

All documents and records of the integrated management system: the manual, policies, procedures, work instructions, formats, drawings, control plans, customer and other external documents, and records on paper or in software.

## 3. Terms

| Term | Meaning |
|---|----------|
| Document | Tells people what to do or what is required. It can be revised |
| Record | Shows what was done or measured. It is never revised, only corrected with a trace |
| External document | Comes from outside: customer drawings and standards, customer-specific requirements, national and international standards, laws, machine manuals |
| Point of use | The place where the work that needs the document is done |

## 4. Who does what

| Role | Responsibility |
|---|----------|
| IMS coordinator | Keeps the master list, numbers and issues documents, withdraws obsolete ones, checks that the system is followed |
| Process owner | Writes and reviews the documents of the process, keeps its records |
| Approver, as in IMS-M-01 section 1 | Approves a document before issue and after each change |
| Engineering head | Receives, reviews and implements customer engineering specifications |
| IT administrator | Access rights, backup and restore of electronic documents and records |

## 5. Procedure

### 5.1 Creating and approving a document

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | Write the document on the standard layout: title, number, revision, date, owner, approver, revision history | Process owner | Draft |
| 2 | Take the next number from the master list. Prefixes: IMS-M manual, IMS-POL policy, P procedure, SOP work instruction, F format | IMS coordinator | F-01 |
| 3 | Review the draft with the people who will use it. Check that it can be followed as written and that it agrees with related documents | Process owner | Review comments |
| 4 | Approve | Approver | Signature or electronic approval |
| 5 | Enter it in the master list and issue it | IMS coordinator | F-01 |

Documents used on the shop floor are written in a language the operators read, with pictures where that helps.

### 5.2 Issue, access and point of use

1. The approved master copy is kept on the document server as a read-only file. That copy is the controlled version.
2. Printed copies needed at machines are stamped "Controlled copy", numbered, and listed in the master list with their location.
3. Any other print is uncontrolled and is marked "Uncontrolled when printed" in its footer.
4. When a document is revised, the IMS coordinator replaces every controlled copy on the day of issue and destroys the old ones. One obsolete copy may be kept for reference, marked "Obsolete".
5. Each process owner reviews the documents of the process at least every two years and records the review in the master list, even when nothing changes.

### 5.3 Changing a document

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | Raise a change request stating what should change and why | Anyone | F-02 |
| 2 | Check the effect on other documents, on training and on records. A change to a process, product or control goes through P-08 first | Process owner | F-02 |
| 3 | Approve or reject. The function that approved the original approves the change | Approver | F-02 |
| 4 | Update the document, raise the revision by one, describe the change in the revision history | Process owner | Revised document |
| 5 | Issue as in 5.2 and brief or train the people affected before the change takes effect | IMS coordinator, process owner | F-01, F-07 |

### 5.4 Customer engineering specifications and other external documents

| Step | What is done | Who | Record |
|---|-----|---|---|
| 1 | Log every new or revised customer drawing, standard, specification and customer-specific requirement on the day it arrives | Engineering head | F-01, external documents sheet |
| 2 | Review it with quality, production and purchasing. Aim to complete the review within 10 working days of receipt | Engineering head | Review note in F-01 |
| 3 | Decide the effect on the product, the process, the PFMEA, the control plan, work instructions, gauges, suppliers and stock. Where the process or product changes, follow P-08 | Engineering head | F-16 |
| 4 | Update the affected documents, pass the change to suppliers, and obtain customer approval or a new PPAP where the customer requires it | Engineering head, purchase head | Updated documents, F-13 |
| 5 | Record the date on which the change was implemented in production and the first lot made to it | Production head | F-16 |
| 6 | Withdraw the superseded specification from every point of use | IMS coordinator | F-01 |

National and international standards, laws and machine manuals are listed in the master list. Once a year the IMS coordinator checks whether each is still the current edition.

### 5.5 Records

1. Records are filled in at the time of the work, in ink or in the system, with date and name. Blank fields are struck through or marked "not applicable".
2. A wrong entry is struck through with a single line, corrected, signed and dated. Correction fluid and overwriting are not used.
3. Each record type has an owner, a storage place and a retention period in the master list, following IMS-POL-04.
4. Records are stored so that they stay legible and can be retrieved within one working day.
5. Disposal follows IMS-POL-04.

### 5.6 Electronic documents and records

1. Access rights are set by role. Only the IMS coordinator can replace a master copy.
2. The server is backed up daily. A sample restore is tested at least once a year.
3. Spreadsheets and software used to accept product or control a process are listed with their version and verified under P-05.

## 6. Records

| Record | Format | Kept by | Kept for |
|---|---|---|---|
| Master list of documents and records | F-01 | IMS coordinator | Current, plus superseded versions for 3 years |
| Document change requests | F-02 | IMS coordinator | 3 years |
| Specification review and implementation dates | F-01, F-16 | Engineering head | Life of the part plus one calendar year |

## 7. Measures

| Measure | Target | Reviewed |
|---|---|---|
| Customer specification changes reviewed within 10 working days | 100 percent | Monthly |
| Documents past their two-year review | None | Quarterly |
| Obsolete documents found at point of use during audits | None | Each audit |

## 8. Requirements this procedure answers

| Standard | Clauses |
|---|---|
| IATF 16949:2016 with ISO 9001:2015 | 7.5.1, 7.5.1.1, 7.5.2, 7.5.3, 7.5.3.2.1, 7.5.3.2.2 |
| ISO 9001:2026 | 7.5 |
| ISO 14001:2026 | 7.5 |

## 9. Revision history

| Rev | Date | Change | Approved by |
|---|---|-----|---|
| 00 | [Effective date] | First issue | [Plant head] |
