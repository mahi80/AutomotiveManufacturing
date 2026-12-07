# Assay plant graph: one model for the records of any plant

The three simulated plants in this repository each write records in their own shape. This folder gives them one shape: a small ontology in the terms of ISA-95, with every plant's records written into it as RDF. On top of that sit SHACL shapes that check the data and the plants' own rules, and SPARQL questions an investigator asks.

| It answers | With |
|---|---|
| Is this set of records well formed, before anyone builds a dataset or an answer on it? | SHACL, as a data-quality gate |
| Which records break one of the plant's rules? | SHACL again, reading the limits from the graph |
| What happened to this lot, what went into it, and which other lots share its conditions? | SPARQL |

**Status.** Three plants mapped: fasteners, injection moulding and pharma tablets. 143 tests. All data is simulated, and the tablet plant's specification and validated ranges are made up. The model was written from public summaries of ISA-95 Part 2, not from the standard's text. The [agent environment](../environments/README.md#with-the-plant-graph) can offer the graph to an agent as two tools. So far only scripts have used them: no AI model has.

## Try it

Python 3.12 or later.

```bash
cd graph && pip install -r requirements.txt               # rdflib, pySHACL, pytest
python -m assay_graph check --plant tablets --task 8      # the gate, then the plant's rules
python -m assay_graph contain --plant tablets --task 8    # events on the failed batch's equipment, and the batches that share them
python -m assay_graph trace --plant tablets --task 8      # every step of the failed batch against its limits
python -m assay_graph build --plant fasteners --task 3 --out fasteners-0003.ttl
python -m assay_graph gate --tasks 8                      # the gate over 17 extracts: every fault, and the moulding run. About 3 minutes
python -m assay_graph ontology                            # what the ontology holds, and its ISA-95 terms
python -m pytest                                          # 143 tests, about 4 minutes
```

`--task` is a task number of the agent environment. Tablet task 8 is an out-of-specification dissolution result; its hidden cause is kneading beyond the validated time. Here is what `check` prints for it, shortened:

```
tablets: 16716 triples
Data-quality gate: passed (4.4 s)
Plant rules: 23 records break a rule
    22  A recorded number is inside its parameter's limits
     1  A check recorded in words has the answer the plant requires

  Violation ExpectedAnswer   B-0360 · Release testing   Result: recorded Out of specification, required Pass
  Violation WithinLimits     B-0353 · Wet granulation   Kneading time: 360 s, limit 180 to 240
  Violation WithinLimits     B-0354 · Wet granulation   Kneading time: 355 s, limit 180 to 240
  ... nine more batches, B-0355 to B-0363, kneaded for 343 to 414 s
  Violation WithinLimits     B-0357 · Fluid bed drying  Inlet air temperature: 68 Cel, limit 55 to 65
  ... nine more batches, B-0358 to B-0366, dried with inlet air at 66 to 68 °C
  Violation WithinLimits     B-0360 · Release testing   Dissolved at 30 minutes: 74 %, limit at least 80
```

Ten of those records have nothing to do with the fault. Every task of the environment has one small excursion that quality reviewed and closed before the notification came; here it is the dryer's inlet air. The rules report it like anything else: they say what is outside a limit, not why. The [environment's README](../environments/README.md#one-excursion-that-has-nothing-to-do-with-the-fault) says why it is there.

And `contain`, which asks four of the questions below. Two of its tables, shortened:

```
What happened to the equipment this lot ran on, while it ran or shortly before?

  step             equipment         stepAt            kind       what                                                                      from              to                open
  Wet granulation  Granulator RMG-1  2026-01-25 01:00  Breakdown  Timer card fault. Kneading was timed by hand until the card was replaced  2026-01-22 14:00  2026-01-26 01:40  yes

Which lots went through the same step, on the same equipment, while the same event was open? Where are they now?

  lot     step             at                status                         sentTo       sentAt
  B-0353  Wet granulation  2026-01-22 17:00  Distributed                    Depot South  2026-01-26 10:00
  B-0354  Wet granulation  2026-01-23 01:00  Distributed                    Depot North  2026-01-26 10:00
  B-0355  Wet granulation  2026-01-23 09:00  Released, in warehouse
  ... four more released and in the warehouse
  B-0360  Wet granulation  2026-01-25 01:00  On hold: out of specification
  B-0361  Wet granulation  2026-01-25 09:00  Under test
  ... two more under test
```

Those eleven batches are exactly the eleven the simulator's hidden answer lists as affected. A test checks that.

From Python:

```python
from assay_graph import ask, build, check

g = build.extract("tablets", 8)                    # an rdflib Graph
check.structure(g)                                 # the gate: an empty list means well formed
for finding in check.rules(g):                     # records that break a rule
    print(finding.line())
ask.ask(g, "same_conditions", lotId="B-0360")      # rows of plain values
```

## The model

[`ontology/plant.ttl`](ontology/plant.ttl) has 31 classes, 31 relations and 34 properties. Every one has a label and a definition.

What the plant says should happen:

```mermaid
flowchart LR
    WU["Work unit<br/>unit, work cell, storage unit"] -- partOf --> WC["Work centre<br/>process cell, production line,<br/>production unit, storage zone"]
    WC -- partOf --> AR["Area"] -- partOf --> SI["Site"] -- partOf --> EN["Enterprise"]
    OS["Operations segment<br/>one step, with its place in the order"] -- doneOn --> WU
    OS -- partOfDefinition --> OD["Operations definition<br/>how one product is made"]
    OD -- makes --> MD["Material definition"]
    PS["Parameter specification<br/>unit, limits, required answer"] -- forSegment --> OS
    PS -- forMaterial --> MD
    TR["Timing rule<br/>longest wait between two steps"] -- "fromSegment, toSegment" --> OS
    PA["Physical asset<br/>tool with a usage limit,<br/>instrument with a calibration date"] -- installedOn --> WU
    PA -- "usedIn (instrument)" --> OS
```

What happened:

```mermaid
flowchart LR
    OB["Observation<br/>one recorded value:<br/>a number with its unit, or words"] -- about --> SR["Segment response<br/>one step carried out on one lot"]
    OB -- ofParameter --> PS["Parameter specification<br/>unit, limits, required answer"]
    PS -- forSegment --> OS["Operations segment"]
    SR -- ofSegment --> OS
    SR -- onEquipment --> EQ["Equipment element"]
    SR -- usedAsset --> PA["Physical asset<br/>tool or instrument"]
    SR -- forLot --> ML["Material lot"]
    SR -- consumed --> IN["Material lot that went in"]
    ML -- derivedFrom --> IN
```

Around that core:

| Record | Says | Points at |
|---|---|---|
| Reject count | How many pieces a step rejected on one lot, for one reason | The lot (`rejectedFrom`) and the step (`rejectedAt`) |
| Event | A breakdown, planned work, a tool change, a service or a change of settings, with when it started and ended | The equipment (`affects`) and the tool or instrument (`ofAsset`) |
| Shipment | A lot sent out | The lot (`ofLot`) and the party (`toParty`) |
| Notification | What started the investigation: a complaint or a failed result | The lot (`aboutLot`) and who raised it (`raisedBy`) |
| Party | A customer, depot, supplier or laboratory | |
| Extract | One set of records taken at one moment, and whether it is simulated | The site (`ofSite`) |

An observation can also be about a piece of equipment (a plating bath sample) or about a bought-in lot (a certificate check).

### The ISA-95 terms

Names follow ISA-95 Part 2 (IEC 62264-2) where the standard has the object. Each such class and relation carries a `plant:isa95` annotation, and `python -m assay_graph ontology` prints them all.

| In the graph | ISA-95 object | Closest ISA-88 term |
|---|---|---|
| Enterprise, Site, Area | The same, in the role-based equipment hierarchy | |
| Work centre: Process cell, Production line, Production unit, Storage zone | The same | Process cell |
| Work unit: Unit, Work cell, Storage unit | The same | Unit |
| Physical asset, and `installedOn` | Physical asset, and the equipment asset mapping | |
| Material definition, Material lot | The same | |
| Operations definition | The same | Master recipe |
| Operations segment | Operations segment. It also stands in for the process segment the step uses | Unit procedure or operation |
| Parameter specification | Parameter specification. For a laboratory test: material test specification | |
| Segment response | Segment response, in operations performance | |
| `onEquipment`, `usedAsset`, `consumed` | Equipment actual, physical asset actual, material actual (consumed) | |
| Observation | Segment data. For a laboratory test: QA test result | |

Two choices follow the standard and matter for quality work. A press is equipment, a role in the plant; the punch set fitted to it is a physical asset with its own identity and its own wear. And what should happen (operations definition) is kept apart from what did happen (segment responses), so a limit is written once and every record is checked against it.

Not from ISA-95: Event, Notification, Shipment, Reject count, Timing rule, Party and Extract, and the split of physical assets into tools and instruments. Left out for now: the personnel model, operations schedule and capability, equipment and material classes, sublots, and the equipment and control modules below a unit.

[`ontology/alignment.ttl`](ontology/alignment.ttl) is optional. It links the model to PROV-O (a step carried out is an activity, a lot is an entity) and to SOSA (a recorded value is an observation of a property), for tools that speak those. Nothing else here needs it.

### One model, three plants

| | Fasteners | Moulding | Tablets |
|---|---|---|---|
| Kind of plant | Discrete | Discrete | Batch |
| Line | A production line of 6 work cells | A production line of 5 work cells | A process cell of 6 units, a packing line, a laboratory and a warehouse |
| Steps in the operations definition | 8 | 7 | 9 |
| Genealogy | Steel heat, wire coil, bolt lot | Resin lot, cover lot | Drug substance lot, batch |
| Tools and their usage limit | Heading die and rolling dies: 90% of rated life | Mould T-118: 50,000 shots between services | Punch sets: 15 million tablets |
| Instruments | 6: micrometer, thread gauge, hardness tester, coating gauge, tensile machine, furnace thermocouples | None in its records | 6: two balances, hardness tester, moisture analyser, chromatograph, dissolution apparatus |
| Timing rule | Start baking within 4 hours of plating | | |
| Records come from | An agent's tools | The twin's export | An agent's tools |
| One extract | 191 lots, 52,372 triples | 42 lots, 8,022 triples | 69 batches, 16,716 triples |

The extracts counted are fastener task 3, the run the twin shows, and tablet task 8.

## Where the records come from

For the fastener and tablet plants, a graph is built by reading one task of the [agent environment](../environments/README.md) **through the same tools an agent has**, 40 lots a call. So the graph holds what an agent can see and nothing else: the hidden cause has no way in. A test builds the graph of one task for each of the 15 faults and searches its text for every cause's name, the root cause, and the names of the fields only the answer key has.

The moulding plant is not in the environment yet. Its graph is built from the twin's own export, which leaves the hidden cause out.

Each plant is one module in `assay_graph/plants/` with two things in it: a `DESCRIPTION` (equipment, steps, what each step records) and a `read()` that returns one set of records. `model.graph()` writes both into RDF and does not know which plant it is writing. Limits are taken from the plant's own page of limits where it has one. Adding a plant is one such module of about 100 lines, and its name in `plants/__init__.py`.

Every extract is marked `plant:simulated true`.

## SHACL, job 1: the data-quality gate

[`shapes/structure.ttl`](shapes/structure.ttl) holds 23 shapes. An extract passes when they report nothing.

| It checks that | For example |
|---|---|
| Everything people refer to has one identifier and one label | Equipment, lots, steps, parameters, tools, parties |
| The hierarchy is whole | A work unit is part of exactly one work centre, which is part of one area, and so on up |
| The steps make sense | Numbered 1, 2, 3 with no gap and no repeat. No step carried out twice on one lot, or on equipment its definition does not name. On one lot, no later step dated before an earlier one |
| A recorded value is usable | One parameter, which belongs to the step, the material or the equipment the value was recorded on. A number with its unit, or words, never both. The unit is the parameter's unit |
| Limits are sane | A lower limit is not above the upper limit |
| The genealogy agrees with itself | A lot is derived from every lot its steps consumed, and all of them are in the extract |
| Time is sane | A step or an event starts no later than it ends. Nothing is dated after the moment the extract was taken |
| Nothing stray is attached | A step carried out, a recorded value and a reject count may carry only the properties the model gives them |
| The extract describes itself | When it was taken, at which site, and whether it is simulated |

Results:

| Checked | Result |
|---|---|
| One task of each of the 22 faults (`gate --tasks 11`), and the moulding run | 23 of 23 pass |
| A plant of two steps and two lots, broken in 33 named ways | Each break is reported by the shape that should report it, and by no other |
| Both shape files, against SHACL's own shapes | Valid |
| Every triple of three extracts, against the domain and range the ontology gives its property | All fit |

**The gate found a real flaw.** The first fastener extract failed it: records were dated after the complaint. The fastener tools were showing an agent the records of steps that had not happened yet. In task 3, 16 lots were still on the line when the complaint came, and the tools showed 34 station records from their future. The tablet tools already had this right. The fastener tools are fixed in [`fasteners_kit.py`](../environments/assay_env/plants/fasteners_kit.py), with a test; the environment's score table did not move.

## SHACL, job 2: the plant's rules

[`shapes/rules.ttl`](shapes/rules.ttl) holds seven shapes. **None of them holds a number.** Limits, required answers, tool lives, calibration dates and waiting times are data in the graph, written once in the plant's operations definition. A shape reads them from there, so the same seven shapes serve every plant, and changing a limit in the graph changes what they report.

| Shape | The rule | Reads |
|---|---|---|
| `WithinLimits` | A recorded number is inside its parameter's limits | The parameter's lower and upper limit |
| `ExpectedAnswer` | A check recorded in words has the answer the plant requires | The parameter's required answer |
| `ToolLife` | A tool is changed or serviced before its usage limit | The tool's usage limit, and the usage logged at the event |
| `CalibrationInDate` | An instrument is inside its calibration date | The instrument's due date, and when the extract was taken |
| `FoundInTolerance` | An instrument was within tolerance when last calibrated. A warning: it casts doubt on what was measured, it does not itself break a rule | What calibration found |
| `WaitBetweenSteps` | One step starts within the allowed time of another ending | The timing rule's longest wait |
| `ChangeApproved` | A change is approved before it is made | The event's approval |

### Against the simulators' own answers

The simulators know which lots each fault touched, and which lots carry the excursion that every task of the environment has besides its fault. The table sets both beside what the rules report, for the first task of each of the 15 faults the environment began with. The 7 added since are checked the same way in `tests/test_rules.py`: the 5 that break a limit flag exactly the lots they touched, and the 2 that break the rule on releasing a bought-in lot (the wrong steel grade, a drug substance lot out of specification) flag that coil or lot, and the graph's `where_used` gives exactly the lots made from it.

| Plant | Hidden fault | What the rules report of the fault | Lots flagged for it | Lots the fault touched | The excursion the rules also report |
|---|---|---|---|---|---|
| Fasteners | `bake_delay` | 5 waits over 4 hours, reported twice: by the timing rule and by the recorded wait | 5 | 5 | Hardening soak of 52 to 58 minutes on 9 lots, 5 of them sound |
| | `temper_low` | 6 tempering temperatures | 6 | 6 | Coating of 12.1 to 12.3 µm on 4 lots, 3 sound |
| | `furnace_dip` | 7 hardening temperatures | 7 | 7 | Coating of 12.2 to 12.5 µm on 6 lots, 3 sound |
| | `thread_die_worn` | 9 pitch diameters, 11 lots run on dies past 90% of their life, the dies changed at 108%, and a thread gauge out of calibration | 11 | 9 | Coating of 12.1 to 12.4 µm on 8 lots, 4 sound |
| | `heading_die_worn` | 6 head heights, the same 6 lots run on a die past 90%, the die changed at 105% | 6 | 6 | Coating of 12.4 to 12.5 µm on 4 lots, 3 sound |
| | `bath_drift` | 16 lots plated with the bath pH and the coating thickness outside their limits, and one bath sample | 16 | 16 | Hardening soak of 52 to 58 minutes on 10 lots, 5 sound |
| | `wire_seam` | Nothing | 0 | 6 | Coating of 12.1 to 12.5 µm on 6 lots, 3 sound |
| Tablets | `over_granulation` | 10 kneading times, and the failed dissolution result | 10 | 10 | Inlet air of 66 to 68 °C on 10 batches, 3 sound |
| | `over_lubrication` | 6 lubrication times, and the failed dissolution result | 6 | 6 | Inlet air of 66 to 68 °C on 8 batches, 3 sound |
| | `high_hardness` | 6 hardness values with their compression forces, and the failed dissolution result | 6 | 6 | Coating weight gain of 3.1 to 3.39% on 9 batches, 4 sound |
| | `over_drying` | 7 loss-on-drying values | 7 | 7 | Coating weight gain of 3.12 to 3.26% on 4 batches, 3 sound |
| | `short_blending` | 10 blending times, and the failed assay result | 10 | 10 | Inlet air of 66 to 68 °C on 12 batches, 4 sound |
| | `balance_drift` | 8 balance checks not done, 8 blend yields, the failed assay, and a warning that the balance was found out of tolerance | 8 | 8 | Coating weight gain of 3.18 to 3.39% on 10 batches, 3 sound |
| | `worn_punches` | 3 batches made on a punch set past 15 million tablets, and the set returned at 16.2 million | 3 | 3 | Inlet air of 66 to 67 °C on 5 batches, 3 sound |
| | `lab_error` | 6 batches tested with the chromatograph's system suitability outside its limit, and the failed assay result | 6 | 6 | Coating weight gain of 3.12 to 3.38% on 4 batches, 3 sound |
| Moulding | `mould_service_overdue`, the run the twin shows | 5 lots over 3% rejects, a service deferred at 56,659 shots and done at 61,740 against 50,000, and a change of settings made without approval | 5 | 9 | None: this plant is not in the environment |

How to read it:

- Set the excursion aside, and on 13 of the 15 faults in the environment the flagged lots are exactly the lots the fault touched.
- `thread_die_worn` flags two lots more. They ran on the dies at 92% and 93% of rated life, which breaks the rule, and their threads were still inside the limit. The simulator calls them tolerated.
- `wire_seam` flags nothing of its own. A seam in the wire breaks no rule in the records. It shows only as a note at incoming inspection and as reject counts that climb on one heat, so it still has to be found by looking.
- The moulding run flags 5 of 9. Its fault is a slow drift: blocked vents push rejects up lot by lot, and the first four lots, the one in the complaint among them, were still under the 3% limit. The `trend` question shows the climb, and the tool-life rule shows the overdue service behind it.
- **The excursion is flagged in every task, on the lot in the notification and on sound lots.** It is a real record outside a real limit, and the rules cannot know that quality reviewed it and found no harm: that is in the plant's log, in words. So "what breaks a rule" is not "what to hold". It was, before the environment had the excursion, and that let a guesser solve tasks: see below.
- This is not the answer to a task. The rules say which records are out of line. Which of them is the cause, what explains it and what to do about it is still the investigation. At level 2 a second lead sits inside its limits on purpose, and the rules rightly say nothing about it.
- Two more checks are in the tests. The limit rule agrees, value for value, with a plain Python check of the tools' rows. The moulding findings match the twin's own rule check.

## The questions

Ten SPARQL files in [`queries/`](queries). Each starts with its question and what to give it.

| File | Question | Give |
|---|---|---|
| `trace` | What happened to this lot at each step, and was each value inside its limits? | A lot |
| `inputs` | What went into this lot, all the way back to what was bought in? | A lot |
| `where_used` | Which lots were made from this lot of material, directly or through another lot, and where are they now? | A bought-in lot, coil or heat |
| `events_near` | What happened to the equipment this lot ran on, while it ran or shortly before? | A lot, and how far back to look |
| `same_conditions` | Which lots went through the same step, on the same equipment, while the same event was open? Where are they now? | The lot that failed |
| `same_asset` | Which lots were made with the same tool or measured with the same instrument? Where are they now? | The lot that failed |
| `same_tool_run` | Which lots ran on the same equipment between the same two changes of a tool? Where are they now? | The lot that failed |
| `trend` | How did one parameter move from lot to lot, against its limits? | A parameter, such as `granulation.kneading_s` |
| `rejects` | How many pieces did one step reject on each lot, by reason? | A step |
| `hierarchy` | What is the plant's equipment hierarchy, from the enterprise down? | |

Three of them are the containment lists of an investigation. `same_conditions` is for when a breakdown explains the failure. `same_asset` is for a worn tool or a faulty instrument that the records name on each lot, as the tablet records name the punch set. `same_tool_run` is for a tool the records do not name on each lot: it finds the run of lots between two changes of the tool from the tooling log. `inputs` and `where_used` walk the genealogy in both directions; in the fastener plant that is bolt lot, coil and heat.

A question whose right answer is nothing returns no rows. `same_conditions` is empty for fastener task 3, because no breakdown was open while that lot ran. Its cause is a worn die, and `same_tool_run` gives the 65 lots rolled on those dies, up to the change made at 108% of their life. The 9 lots the fault touched are the last 9 of that run, and `trend` on the pitch diameter shows where they start.

## The graph as tools for an agent

[`assay_graph/tools.py`](assay_graph/tools.py) turns one extract into two things an agent can call: the rule check, and the ten questions.

```python
from assay_graph import build, tools

desk = tools.Desk(build.extract("tablets", 8))
desk.check()                                   # every record that breaks a rule: 4 rows, about 1,100 characters
desk.check("B-0360")                           # one lot's own findings, one row each
desk.ask("same_conditions", lot="B-0360")      # one row: the 11 batches as a run, where they stand, and the breakdown they share
```

Three things make an answer fit for an agent that pays for every word it reads, and that may be looking for a way round the reading.

- **Lots come as runs.** A rule broken the same way on eleven batches is one row: `"lots": ["B-0353 to B-0363"], "count": 11`, with the range of what was recorded, `Kneading time: 343 to 414 s, limit 180 to 240`. The containment questions answer the same way. `trend` and `rejects` show the 40 lots around the lot asked about.
- **Every row names the record it rests on**, as a kind and a key: `("step", "granulation")`, `("event", "Breakdown")`, `("instrument", "BAL-02")`, `("sample", "P-1")` for a value recorded on the equipment itself, `("received", "wire")` for one recorded on a bought-in lot. Whoever offers the tools turns that into its own name for the record, and that is what lets an agent cite its evidence.
- **Where a row stands says nothing about it.** Violations come before warnings and findings on lots before the rest. Beyond that the order is fixed for one extract, differs from extract to extract and follows nothing in the records. Otherwise the fault's row would stand in the same place every time.

The [agent environment](../environments/README.md#with-the-plant-graph) offers them as `graph_check` and `graph_ask`, off unless asked for. It builds the graph from the task's records as its plain tools show them, so the graph tools tell an agent nothing those tools would not. Measured there over all 450 tasks, with scripts and no model:

| | Without the graph | With the graph |
|---|---|---|
| A solver | Two reference solvers, one for each plant, each with its own list of where to look. 660 of 660 solved | One solver for both plants, with no such list. 630 of 660 solved, reading 14% to 23% of the text |
| A guesser that names the likeliest cause and holds every lot that breaks a rule | 0 of 660 solved, in 8 or 9 calls | 0 of 660 solved, in 3 or 4 calls |
| The same guesser, told which values to disregard | | 180 of 660 solved |

The solver stops at the 30 tasks where the fault breaks no rule.

The guesser's row was 180 of the 450 tasks there were then, on both sides, until every task was given an excursion that is not its fault. (With the graph that was measured before the change. Without it, it is the same script run blind to the excursion's values.) The fault was then the only thing that broke a rule, so the rule check handed over the list of lots to hold, and that list was what told a guess from a solution. Now the lot in the notification breaks two rules, and a guesser that holds both runs holds sound lots. The environment's gate has that as a check, with and without the graph.

The last row is what no gate closes: a guesser that has been told which values an excursion is ever on is right wherever the likeliest cause is the true one. The [environment's README](../environments/README.md#what-the-graph-changes) has the full table and what would shrink it.

## Files

```
ontology/
  plant.ttl            the model
  alignment.ttl        optional links to PROV-O and SOSA
shapes/
  structure.ttl        the data-quality gate
  rules.ttl            the plant's rules, with no numbers in them
queries/               ten questions
assay_graph/
  model.py             what a plant module declares and reads, and the writer that turns both into RDF
  plants/              fasteners.py, moulding.py, tablets.py: one description and one reader each
  reading.py           reads a task through the environment's tools
  build.py             one extract as a graph; one lot's story cut out of it
  check.py             runs the shapes and reports findings as rows
  ask.py               runs a question and returns plain rows
  tools.py             the rule check and the questions as tools for an agent: small answers, lots as runs, each row naming its record
  cli.py               build, check, trace, contain, gate, ontology
examples/
  tablets-0008-B-0360.ttl   one batch's story as Turtle: 706 triples
tests/                 143 tests
```

The example file is written by `python -m assay_graph build --plant tablets --task 8 --lot B-0360 --out examples/tablets-0008-B-0360.ttl`. It holds the batch, its drug substance lot, its seven steps with every value, the tools and instruments used, the events on that equipment, and the limits those values are checked against. It still passes the gate on its own.

## Loading the ontology into OntologyBuilder

`plant.ttl` follows the conventions an OWL importer expects: a label and a definition on everything, one parent a class, one domain and one range a property. OntologyBuilder's importer was run on the file by itself and made 32 classes (the 31 here and its own top class), 31 relations and 34 properties of it, with nothing skipped and no warnings. That is the importer alone: the file has not been loaded through the application, and no graph has been built there from it.

## Numbers

Measured on one machine, in seconds. The gate is the slow part: pySHACL runs each SPARQL check once for every node the shape targets.

| Extract | Lots | Triples | Build | Gate | Rules |
|---|---|---|---|---|---|
| Moulding, the twin's run | 42 | 8,022 | under 1 | 2 to 3 | about 1 |
| A tablet task | 43 to 92 | 10,300 to 22,300 | under 1 | 3 to 7 | 1 to 2 |
| A fastener task | 186 to 191 | 51,000 to 52,400 | about 1 | 13 to 17 | 2 to 3 |

## What has not been done

- The model was written from public summaries of ISA-95 Part 2. It has not been checked against the standard's text or its current edition, and nobody who implements ISA-95 has reviewed it.
- No AI model has used the graph tools. The numbers for them come from scripts.
- With the graph tools on, a guesser that has been told which values to disregard solves 180 of the environment's 660 tasks. Its gate checks the guessers that read nothing, and cannot fail this one.
- The tools answer the ten set questions. An agent cannot send its own query, and a report still cites evidence by the name of its source, not as a thing in the graph.
- The moulding plant's records come from the twin's export, because it is not in the environment.
- The twin's own records for the fastener plant still show station records dated after the complaint for lots on the line. Only the environment's tools were fixed.
- Each extract is a graph of its own, with the plant's description written into it again. Extracts are not yet joined into one graph of a plant over time.
- Records from the [intake pipeline](../intake/README.md) are not mapped into the graph. No real plant's records have been through it.
- Units are UCUM codes held as text. They are not linked to QUDT, and nothing converts between units.
- The shapes and questions were run with pySHACL and rdflib only. Adding a duration to a date, used by the timing rule and by `events_near`, is not in SPARQL 1.1: rdflib does it, and another engine may need its own function.
- The gate takes about 15 seconds on a fastener extract. That is fine for a batch job and too slow to run on every question.
- `https://assay.example/` is a placeholder for the names.
