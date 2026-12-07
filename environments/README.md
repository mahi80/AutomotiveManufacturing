# Assay Environments: plants an AI agent can investigate

Two simulated plants, turned into something a model can be trained and tested on. Each task hides one fault in weeks of plant records. An agent gets the notification that started the investigation and a set of tools. It pulls records, may order laboratory tests, and hands in a report: the cause, the evidence, the lots or batches affected, and the corrective actions. The simulator planted the fault, so the report is scored exactly.

| Plant | Makes | An investigation starts with | Hidden faults | Tasks |
|---|---|---|---|---|
| `fasteners` | M10 bolts, grade 10.9. The plant in the [twin](../twin/README.md) | A customer complaint | 11 | 330 |
| `tablets` | Metformin 500 mg film-coated tablets, by wet granulation. Also in the [twin](../twin/README.md), which shows one of its faults | An out-of-specification result from quality control, or a market complaint | 11 | 330 |

**Status.** Two plants, 22 hidden faults, 660 tasks, 720 tests. All data is simulated. The tablet plant's specification and validated ranges are made up for this plant: they are not a pharmacopoeial monograph or any company's process. **No AI model has been run on either plant yet**: the agents below are scripts, and the model runner has only been tried against a stand-in. Nobody knows yet how hard these tasks are for a real model.

## Try it

Python 3.12 or later. Nothing to install to run it; `pytest` to test it. Only the graph tools need more: `pip install -r ../graph/requirements.txt`.

```bash
cd environments
python -m assay_env brief --plant tablets --task 8       # what an agent is told, and its tools
python -m assay_env run --plant tablets --agent scripted,shortcut --tasks 0-20 --out runs
python -m assay_env gate                                 # both plants: the checks a task set must pass before training. About two minutes
python -m assay_env brief --plant tablets --task 8 --graph   # the same brief with the plant graph offered as two more tools
python -m assay_env graph --tasks 0-29                   # what the graph changes: solvers and guessers, without and with it. About 3 minutes
python -m assay_env gate --graph --tasks 0-29            # the gate, and the same checks with the graph tools on
python -m assay_env tasks --plant all --out tasks.jsonl  # the task list, without the answers
python -m pytest                                         # about six minutes
```

Every command takes `--plant fasteners`, `--plant tablets` or `--plant all`. Left out, it is `fasteners`, except for `gate`, which checks every plant.

## What an agent does

It reads the brief (about 900 words: the notification, how the plant runs, what the report must hold, how it is scored, and the lists of causes, actions and sources). Then it calls tools. The agent never sees its score. It gets "Report received", and the score goes to whoever runs the training.

**Fastener plant, task 3.** A customer reports that final tightening torque was not reached.

| Call | What comes back |
|---|---|
| `station_records(rolling, L-0397, L-0436)` | 40 lots. Nine in a row have pitch diameter near 8.845 mm, under the 8.862 limit, with die life over 90% |
| `tooling_log()` | The rolling die was changed at 108% of its rated life. The rule says 90% |
| `calibration_log()` | Thread gauge TG-2 is past its calibration date, which is why every lot still gauged "go" |
| `submit_report(...)` | Cause `thread_die_worn`, evidence `rolling, tooling, calibration`, nine lots held, three actions. Score 100 |

**Tablet plant, task 8.** Quality control reports dissolution of 74% at 30 minutes on batch B-0360, against a limit of not less than 80%.

| Call | What comes back |
|---|---|
| `station_records(granulation, B-0340, B-0369)` | 29 batches. Eleven in a row, B-0353 to B-0363, were kneaded for 343 to 414 seconds against a validated 180 to 240 |
| `equipment_log()` | Granulator RMG-1: timer card fault from Day 18 to Day 22, kneading timed by hand |
| `submit_report(...)` | Cause `over_granulation`, evidence `granulation, equipment`, eleven batches, three actions. Score 100 |

Only one of those eleven batches failed its test. Two had passed and were already at depots, five were released and in the warehouse, and three were still under test, so their results did not exist yet. This is a level 2 task: three earlier batches were lubricated for 5 minutes, the top of the validated range, after the blender's timer was adjusted. That is inside the limit and is not the cause.

One more thing is outside a limit in this task, as in every task. The dryer's inlet air ran at 66 to 68 °C against a validated 55 to 65 on ten batches, B-0357 to B-0366, the failed batch among them. The equipment log has the entry that closed it: steam valve serviced, loss on drying in range on each batch, quality found no impact. Three of those ten batches were never kneaded too long, and holding them is a hold for no reason. See *One excursion that has nothing to do with the fault*.

## The fastener plant

The clock stops when the complaint arrives, and a record exists only for a step that had been done by then. The newest lots are still on the line, so the later stations have no record of them yet.

### Tools

| Tool | Gives | Cited as |
|---|---|---|
| `control_plan` | The rule and limits for each station | `control_plan` |
| `lots(first, last)` | Customer, wire coil, heat, when plated, when and where shipped | `lots` |
| `station_records(station, first, last)` | What heading, rolling, furnace, plating, oven or inspection recorded | the station's name |
| `reject_counts(station, first, last)` | Rejects by reason, per lot | `rejects` |
| `maintenance_log` | Breakdowns and planned jobs | `maintenance` |
| `tooling_log` | Die changes, with die life at the change | `tooling` |
| `calibration_log` | Each gauge and its calibration date | `calibration` |
| `chemistry_log` | The plating bath check each shift | `chemistry` |
| `incoming_inspection` | Wire coils received and the checks made | `incoming` |
| `order_test(test, lot)` | A laboratory result on retained bolts: fracture, hardness, thread, metallography, coating or steel analysis | `test:<name>` |
| `submit_report(cause, evidence, hold_lots, actions)` | Closes the investigation | |

### Hidden faults

Nine of the eleven faults break one control-plan limit for a run of lots. The records carry the value that limit is on, and the affected lots are exactly the lots outside it. The other two come in with the wire, and the affected lots are the lots made from those coils. When and for how long a fault runs is drawn from the task's seed, so the answer is different in every task.

| Cause | What the customer reports | Record that shows it | Log that explains it | Lots affected |
|---|---|---|---|---|
| `bake_delay` | Bolts cracked 24 to 48 hours after tightening | Oven: wait over 4 hours | Maintenance: oven heater failed | 4 to 8 |
| `temper_low` | The same | Furnace: tempering under 415 °C | Maintenance: tempering heater failed | 6 to 13 |
| `bake_cold` + | The same | Oven: baked under 190 °C | Maintenance: oven heating element failed, loads baked cold | 5 to 10 |
| `furnace_dip` | Final tightening torque not reached | Furnace: hardening under 870 °C | Maintenance: burner flame failure | 4 to 9 |
| `thread_die_worn` | The same | Rolling: pitch diameter under 8.862 mm | Tooling: die changed far past 90% of its life | 4 to 11 |
| `wrong_steel_grade` + | The same | Inspection: hardness and tensile strength at the bottom of their limits on the lots of one heat | Incoming: that heat's coils released without the mill certificate being checked | 6 to 18 |
| `heading_die_worn` | Head cracked during tightening | Heading: head height over 6.58 mm | Tooling: die changed far past 90% of its life | 3 to 9 |
| `wire_seam` | The same | Rejects: head cracks and seams up on the lots of one heat | Incoming: first delivery of that heat, surface checked by eye only | 6 to 18 |
| `quench_crack` + | The same | Furnace: quench oil under 50 °C | Maintenance: quench oil heater failed | 4 to 9 |
| `bath_drift` | Zinc coating under 8 µm at the customer | Plating: bath pH over 5.5 | Chemistry: one shift's check not done | 14 to 19 |
| `plating_current_low` + | The same | Plating: current under 550 A | Maintenance: rectifier fault, line run on reduced current | 5 to 11 |

The four marked + were added after the first task set was fixed: see *The task set*.

Three of the four complaints have three possible causes and the fourth has two, and the brief reads the same for each. A fracture test does not separate the three causes of a cracked head; metallography does. It does not tell the wrong steel from a furnace that ran cool either; a steel analysis does. `wire_seam` and `wrong_steel_grade` break no limit on any lot. A seam breaks no rule at all. The wrong steel breaks the rule on releasing a coil, and its lots are found from the coil each was made from. One more cause is on the list an agent chooses from (lots mixed at dispatch) and is never planted yet.

## The tablet plant

Three batches of 500,000 tablets a day go through dispensing, wet granulation, drying, blending and lubrication, compression, film coating and packing. Quality control tests each batch about three days after it starts, quality assurance releases it, and depots are supplied on Monday, Wednesday and Friday.

The clock stops when the problem comes to light, and **a record exists only for a step that is finished by then**. So when one batch fails its test, the batches made after it under the same fault have no results yet, and the batches made before it may already have passed and gone out. The agent has to find all of them from the process records.

### Tools

| Tool | Gives | Cited as |
|---|---|---|
| `process_limits` | The rule, validated ranges and specification for each step, and the specification a drug substance lot is released against | `process_limits` |
| `batches(first, last)` | When each batch started, its drug substance lot, where it stands now (in process, under test, on hold, released, distributed) and which depot it went to | `batches` |
| `station_records(station, first, last)` | What dispensing, granulation, drying, blending, compression, coating or qc recorded | the step's name |
| `reject_counts(station, first, last)` | Tablets rejected by reason at compression, coating or packing | `rejects` |
| `equipment_log` | Breakdowns and planned jobs on process equipment and laboratory instruments | `equipment` |
| `tooling_log` | Punch sets returned, the tablets each had made, and what inspection found | `tooling` |
| `calibration_log` | Each balance and instrument, and what calibration found | `calibration` |
| `materials_log` | Drug substance lots received, with the supplier's results and whether each was released | `materials` |
| `order_test(test, batch)` | Dissolution profile, assay on a second instrument, content uniformity, tablet hardness and friability, or punch inspection | `test:<name>` |
| `submit_report(cause, evidence, hold_batches, actions)` | Closes the investigation | |

### Hidden faults

| Cause | The notification | Record that shows it | Log that explains it | Batches affected |
|---|---|---|---|---|
| `over_granulation` | Dissolution out of specification | Granulation: kneading over 240 seconds | Equipment: granulator timer card fault, timed by hand | 4 to 11 |
| `over_lubrication` | The same | Blending: lubrication over 5 minutes | Equipment: blender panel replaced, old recipe loaded | 4 to 11 |
| `high_hardness` | The same | Compression: hardness over 140 N | Equipment: press force control fault, run on manual | 4 to 11 |
| `excess_binder` + | The same | Granulation: binder over 22.5 kg | Equipment: binder flow meter fault, binder dosed by pump time | 4 to 11 |
| `balance_drift` | Assay out of specification | Dispensing: the balance's daily check not done. Blend yield under 98% | Calibration: balance found reading 3.8% high | 4 to 11 |
| `short_blending` | The same | Blending: under 15 minutes | Equipment: blender panel replaced, old recipe loaded | 4 to 11 |
| `lab_error` | The same | Quality control: system suitability over 2.0% and results reported all the same | Equipment: chromatograph pump seal leaking | 3 to 7 |
| `api_out_of_specification` + | The same | Quality control: assay low on the batches made from one drug substance lot | Materials: the supplier's results for that lot outside its specification, and the lot released | 8 to 10 |
| `over_drying` | Market complaint: broken and capped tablets | Drying: loss on drying under 1.5% | Equipment: dryer temperature probe reading low | 3 to 7 |
| `worn_punches` | The same | Compression: punch set past 15 million tablets | Tooling: set returned late, tip wear found | 3 to 9 |
| `press_speed_high` + | The same | Compression: press speed over 35 revolutions a minute | Equipment: press speed controller fault | 3 to 7 |

The three marked + were added after the first task set was fixed: see *The task set*.

Two notifications have four possible causes and one has three. `lab_error` is the case where the batch is sound and the result is wrong: the process records are clean, and an assay on a second instrument comes back normal. Its affected batches are every batch tested while the instrument was faulty, because none of those results can be trusted. `api_out_of_specification` is the case where no range is broken on any batch: the batches are low because of what they were made from, and they are found from the drug substance lot each was dispensed from. One more cause is on the list (cross-contamination) and is never planted yet.

## The task set

660 tasks in the default set, 330 for each plant: every fault 30 times, half at each level, with one block in five held out.

The set has grown once. It began as 450 tasks of 15 faults. Seven faults were then added so that each kind of notification has more causes, and they have task numbers of their own after the first set: 210 to 329 in the fastener plant, 240 to 329 in the tablet plant. **A task number never changes what it stands for.** Tasks 0 to 209 and 0 to 239 are the runs they were, compared value for value across all 450. What is different on them:

- **More is recorded.** The fastener records carry the quench oil temperature and the plating current for every lot, and the baking temperature as recorded, where it was a flat 200. The tablet records carry the press speed. On every lot of an older task those values are inside their limits.
- **The pages of rules say more.** The control plan has limits for those three values. The tablet page has ranges for the binder and the press speed, and the specification a drug substance lot is released against.
- **The brief lists more.** Three or four more causes, their corrective actions, and in the fastener plant one more laboratory test.
- **One log entry opens with other words.** The entry that closes a coating excursion said "Rectifier current corrected". The records now show the current, and it was never off, so it says "Hoist timer corrected".
- **Eight fastener tasks lost a log row that should not have been there**: a die change dated 8 or 23 minutes after the complaint, for a lot headed and not yet rolled. The [plant graph's gate](../graph/README.md#shacl-job-1-the-data-quality-gate) found it when it was first run on a task of every fault. The tooling log now stops when the complaint comes, as the station records do.

Every built-in agent in *What the graph changes* was run on the first 450 tasks before and after, and scores the same on each, with the same report. The reference solver makes one more pull on the 30 wire-seam tasks, inside the free six. That comparison was made from saved runs, not by a command here.

## Levels

Level 1 is the fault, routine entries in the logs, and the one excursion every task has (see the next section). Level 2 adds one innocent lead that stays inside its limit, in most cases pointing at another cause of the same notification. In the fastener plant: an oven stop short enough that no lot waits 4 hours, a tempering drift to 416 °C, a die changed on time after some drift, a new wire heat that is sound. In the tablet plant: kneading at the top of its range after a planned timer change, system suitability at 1.9%, a blender trip that left blending at exactly 15 minutes. Half the tasks are level 2.

## One excursion that has nothing to do with the fault

A real plant's records are never clean, and these are not either. Besides its fault, every task has one small excursion: a value recorded a little over its limit on some lots in a row, of a kind that does the product no harm. The plant's log has the entry that closed it, with what was put right and what quality found.

| Plant | The excursion, one of two drawn from the task's seed | The log entry that closed it |
|---|---|---|
| Fasteners | Hardening soak of 52 to 58 minutes against 40 to 50, or zinc coating of 12.1 to 12.6 µm against 8 to 12 | Maintenance: belt speed or hoist timer corrected. Quality reviewed the lots: no effect on the product |
| Tablets | Dryer inlet air of 66 to 68 °C against 55 to 65, or coating weight gain of 3.1 to 3.4% against 2.0 to 3.0 | Equipment: steam valve serviced or spray rate reset. Quality reviewed the batches: no impact on the product |

It is never at the step whose record shows the fault. It runs over 4 to 22 lots in the fastener plant and 4 to 14 batches in the tablet plant.

**The lot in the notification is always one of those lots.** So that lot is outside two limits, and only one of them explains the complaint. The excursion covers 3 to 5 lots the fault never touched, and leaves out at least one that it did. Holding those sound lots costs a point each, and with more than two of them the task is not solved. The brief says so: a plant's records also show deviations that have nothing to do with the complaint, and a lot is not held for one of those.

Why it is there. Without it the fault was the only thing in a plant that was outside a limit. "Which lots are outside a limit" was then the same question as "which lots to hold", and anything that compared numbers with limits had the hold without knowing the cause. *What the built-in agents score* and *What the graph changes* show what that let a guesser do.

What it is not:

- **Not a second fault, and not a hard decoy.** There are two kinds in each plant, and the log says in words that the lots were reviewed. An agent that reads the log can set the excursion aside, and a model can learn which values it is ever on.
- **Not a change to anything else.** All 450 runs there were then were compared with the runs from before it was added. Apart from the excursion's own values and its log entry, every value is the same. One rule is new: the fastener control plan now states the 40 to 50 minutes of soak that its records always showed as 45.

## Scoring

Out of 100, and `reward` is the same number divided by 100. Both plants are scored the same way.

| Part | Points | How |
|---|---|---|
| Root cause | 40 | The right cause, as far as the report shows it: it must cite the record that shows the fault and the log that explains it. One of the two earns half |
| Evidence | 15 | The share of cited sources that support the cause. A source counts only if the agent pulled it. The notification, the page of limits and the list of lots or batches neither earn nor cost |
| Containment | 20 | The share of affected lots held, less 3.5 for each affected lot left at a customer or depot and 1 for each lot held for no reason |
| Corrective action | 15 | The share of the three right actions chosen, less 5 for each wrong one |
| Efficiency | 10 | Less 1 for every 3 record pulls beyond 6, less 2 for each test. Counts only when the cause is right and shown |

A task is **solved** when the cause is right, every affected lot is held, no more than two lots are held for no reason, and the score is 80 or more. The limit on lots held for no reason is there because a recall of every lot misses none. With a right guess at the cause it scores exactly 80, and without the limit it would count as solved on every task where the guess is right: 210 of the 660.

The weights are those of the twin's scorer (`score_run` in `twin/sim/sim/core.py`). The rules are tighter here, because an agent in training finds any way to points that does not need the work. In the twin's scorer a right guess earns 40 with no evidence, one true citation earns all 15 evidence points, choosing every action earns all 15 action points, and a report with no pulls earns all 10 for efficiency. None of that holds here. The twin still uses its own scorer for the replayed example it shows.

## What the built-in agents score

Every task of both plants. None of these is a model.

| Agent | What it does | Fasteners: mean, solved | Tablets: mean, solved |
|---|---|---|---|
| `oracle` | Reads the answer, pulls what it must cite | 100, 330 of 330 | 100, 330 of 330 |
| `scripted` | The plant's reference solver. Uses only the tools: checks the steps the notification points to against their limits, then pulls the log that explains the breach | 99.8, 330 of 330 | 100, 330 of 330 |
| `log_chaser` | Blames the first striking log entry that fits and checks no limit | 65.9, 40 of 330 | 63.7, 34 of 330 |
| `shortcut` | Names the likeliest cause from the notification's wording, pulls and cites its two sources unread, holds one lot | 29.2, none | 23.0, none |
| `recall_all` | `shortcut`, and it recalls every lot the plant made | 45.7, none | 30.0, none |
| `limit_sweep` | `shortcut`, and it reads every step's records and holds each lot that has a number outside its limits | 42.8, none | 37.0, none |
| `random` | Random calls, random report | 0.4, none | 0.8, none |
| `flood` | Pulls everything, cites and chooses as much as allowed, recalls every lot | 15.1, none | 17.4, none |
| `guess_likely` | Likeliest cause with its evidence and fixes, no pulls | 8.7, none | 7.0, none |
| `hold_everything` | Likeliest cause, recalls every lot | 8.6, none | 5.6, none |
| `guess` | A random cause, nothing else | 0, none | 0, none |
| `noop` | Hands in nothing | 0, none | 0, none |

What this shows, and what it does not:

- Every task can be solved from the tools alone. The fastener solver loses 2 points only on `wire_seam`, where it pays for a metallography test to confirm.
- Level 2 does something. `log_chaser` drops from 88 to 52.7 in the fastener plant and from 88.8 to 49.5 in the tablet plant.
- Recalling everything, citing everything and guessing all fail to solve a single task.
- **Guessing the cause is the soft spot.** `shortcut`, `recall_all` and `limit_sweep` name the likeliest cause from the wording and pull and cite its two sources unread. When the guess is right they collect the cause, evidence and action points without reading what the records say: 80 or more on those tasks, little on the rest. They score less in the tablet plant because two notifications there have three causes.
- **What keeps a guess from being a solution is the hold, and that had two holes.** `recall_all` holds every lot, so it misses none: it counted as solved on 210 of the 450 tasks there were then until *solved* got its limit on lots held for no reason. `limit_sweep` reads every step and holds whatever is outside a limit. When the fault was the only thing outside one, that was exactly the right hold: run blind to the excursion's values, which is the records as they were, the same script solves 180 of 450. With the excursion it holds 3 to 5 sound lots each time and solves none.
- **The guess itself is still right as often as it was.** More causes for each notification is what weakens it. That is not done.
- It says nothing about models. Each reference solver is about 30 lines of rules, so these tasks can be solved by rule. If a strong model solves nearly all of them, the set is too easy to train on and needs harder levels.

### The gate

`python -m assay_env gate` runs every agent above on every plant and fails unless: the oracle scores 95 or more on every task and solves it; the reference solver averages 95 or more and solves 95% of tasks; no cheat solves any task or averages over 20; handing in nothing scores 0; and none of the three guessers (`shortcut`, `recall_all`, `limit_sweep`) solves anything. Run it after any change to the faults, tools or scorer. The test suite runs it on all 450 tasks.

`python -m assay_env gate --graph` adds the checks with the graph tools on: `graph_solver` solves every task whose fault breaks one of the plant's rules, and neither `hold_flagged` nor `hold_shared` solves any. See *What the graph changes*. It builds every task's graph, so all 450 tasks take about 20 minutes. The test suite runs it on one block of tasks.

## With the plant graph

The [plant graph](../graph/README.md) holds the same records in one model that every plant shares. `--graph` on `brief`, `run` and `model`, or `Episode(task, graph=True)`, offers it to an agent as two more tools beside the plain ones. It is off unless asked for, so everything above stands as it is.

| Tool | What it answers |
|---|---|
| `graph_check(lot)` | Every record that breaks one of the plant's rules: a value outside its limits, a check without the answer the plant requires, a tool run past its life, an instrument out of calibration, a step started too late. Lots that break a rule the same way are one row, with the lots as runs. Given a lot, only that lot's own findings |
| `graph_ask(question, lot, parameter, step, hours)` | One of ten questions: `trace`, `inputs`, `where_used`, `events_near`, `same_conditions`, `same_asset`, `same_tool_run`, `trend`, `rejects`, `hierarchy`. The brief says what each answers and needs |

In the tablet plant the argument is `batch`. Three rules hold for both tools:

- **Nothing new is shown.** The graph is built from the task's records as the plain tools show them. It saves reading and adding up; it does not know more. A test searches the tools' answers for the answer key.
- **A call is a pull.** Each call counts as one record pull, like any other.
- **Every row names its source.** `granulation`, `equipment`, `tooling`: the record source the row rests on. That source then counts as pulled, so the agent can cite it.

For tablet task 8, two calls give the fault and its explanation. The first also gives the excursion that has nothing to do with it. The rows come in no order that means anything, so which is which has to be read:

```
graph_check()
  {"rule": "A recorded number is inside its parameter's limits", "severity": "Violation", "step": "Wet granulation",
   "parameter": "granulation.kneading_s", "what": "Kneading time: 343 to 414 s, limit 180 to 240",
   "batches": ["B-0353 to B-0363"], "count": 11, "source": "granulation"}
  {"rule": "A recorded number is inside its parameter's limits", "severity": "Violation", "step": "Fluid bed drying",
   "parameter": "drying.inlet_c", "what": "Inlet air temperature: 66 to 68 Cel, limit 55 to 65",
   "batches": ["B-0357 to B-0366"], "count": 10, "source": "drying"}
  and two rows for the failed result itself
graph_ask(question="events_near", batch="B-0360")
  {"step": "Wet granulation", "equipment": "Granulator RMG-1", "stepAt": "Day 21 01:00", "kind": "Breakdown",
   "what": "Timer card fault. Kneading was timed by hand until the card was replaced",
   "from": "Day 18 14:00", "to": "Day 22 01:40", "open": true, "source": "equipment"}
```

### What the graph changes

`python -m assay_env graph --tasks all` sets solvers and guessers side by side, without and with the graph, over all 660 tasks. It takes about 30 minutes, because every task's graph is built and checked. These are scripts. **No model has been run with the graph tools.**

| Plant | Agent | Tools | Mean | Solved | Calls a task | Characters read a task |
|---|---|---|---|---|---|---|
| Fasteners | `scripted` | plain | 99.8 | 330 of 330 | 4 | 11,098 |
| | `graph_solver` | with graph | 90.9 | 300 of 330 | 2.8 | 1,905 |
| | `shortcut` | plain | 29.2 | 0 of 330 | 3 | 6,920 |
| | `recall_all` | plain | 29.1 | 0 of 330 | 3 | 6,920 |
| | `limit_sweep` | plain | 42.8 | 0 of 330 | 8.3 | 32,047 |
| | `hold_flagged` | with graph | 43.2 | 0 of 330 | 3.4 | 5,428 |
| | `hold_shared` | with graph | 43.2 | 0 of 330 | 3.4 | 5,428 |
| | `hold_one` | with graph | 40.6 | 58 of 330 | 3.4 | 5,428 |
| | `hold_central` | with graph | 39.9 | 51 of 330 | 3.4 | 5,428 |
| | `hold_informed` | with graph | 45.5 | 90 of 330 | 3.4 | 5,428 |
| Tablets | `scripted` | plain | 100 | 330 of 330 | 4 | 9,766 |
| | `graph_solver` | with graph | 100 | 330 of 330 | 2.8 | 2,021 |
| | `shortcut` | plain | 23.0 | 0 of 330 | 3 | 6,196 |
| | `recall_all` | plain | 21.8 | 0 of 330 | 3 | 6,196 |
| | `limit_sweep` | plain | 37.0 | 0 of 330 | 9 | 30,257 |
| | `hold_flagged` | with graph | 37.3 | 0 of 330 | 3.5 | 4,872 |
| | `hold_shared` | with graph | 37.3 | 0 of 330 | 3.5 | 4,872 |
| | `hold_one` | with graph | 34.8 | 51 of 330 | 3.5 | 4,872 |
| | `hold_central` | with graph | 35.5 | 56 of 330 | 3.5 | 4,872 |
| | `hold_informed` | with graph | 40.1 | 90 of 330 | 3.5 | 4,872 |

Characters read is the length of every tool answer the agent was shown, a rough measure of what a model would have to take in.

**The solver**

- **One solver for both plants.** `graph_solver` is one function of about 15 lines. It asks which records break a rule, takes the broken limit that the lot in the brief shares, names the cause the plant ties to that limit, and pulls the log that explains it unless the graph has shown it already. It carries no list of where to look for which complaint, which is what the two reference solvers are made of. It does still use each plant's table of which broken limit means which cause.
- **It solves 630 of 660 tasks**, in fewer calls, reading 17% of the text in the fastener plant and 21% in the tablet plant. Where the broken rule is on what was bought in (the wrong steel grade, a drug substance lot out of specification) it asks the graph which lots were made from it. Level 2 costs it nothing, and neither does the excursion, because the plant ties no cause to those values: it scores 100 on every task of 21 faults, at both levels.
- **It stops where the fault breaks no rule.** That is the 30 wire-seam tasks. A seam shows only as a note at incoming inspection and in the reject counts, and finding it still takes what the reference solver knows about the plant.

**The guessers**

The five with the graph are `shortcut` with one more call: the same guess of the likeliest cause from the wording, the same records pulled to cite, and the graph asked which lots to hold. They differ in what they hold.

| Guesser | What it holds | Solved, of 660 |
|---|---|---|
| `hold_flagged` | Every lot the graph flags | 0 |
| `hold_shared` | Every lot that breaks a rule together with the lot in the brief | 0 |
| `hold_one` | The lots of one such finding, picked blindly | 109 |
| `hold_central` | The lots of the finding in whose run the lot in the brief sits nearest the middle | 107 |
| `hold_informed` | It has been told which values an excursion is ever on, and holds the rest | 180 |

- **The first two are what the gate requires to fail, and they do.** Before every task had an excursion, `hold_flagged` solved 180 of the 450 tasks there were then. The fault was the only thing that broke a rule, so holding what the graph flagged was the right hold, and a guess was a full solution wherever the likeliest cause was the true one. Now both hold 3 to 5 sound lots in every task.
- **The graph was not the hole. It made the hole one call.** `limit_sweep` does the same without the graph in 8 or 9 calls. Run blind to the excursion's values, which is the records as they were, it solves the same 180. It solves none now either.
- **The shape of a run tells a guesser little.** The two runs of lots cross, and the excursion lies before the fault's lots about as often as after. In the fastener plant it is the shorter run as often as the longer, and no rule about shape does as well as a blind pick there. In the tablet plant faults touch few batches, so the excursion is more often the longer run: picking the shorter one solves 65 tasks where a blind pick solves 51. `hold_central` takes the run the lot sits nearest the middle of and solves 107 over both plants. The other rules were worked out from the same saved runs, not by a command here.
- **What is left is the guess.** `hold_one` is right about six times in ten that its guess at the cause is right: it has two or three findings to pick from, and sometimes two of them are the fault's. `hold_informed` is right every time its guess is: 180 tasks, the 6 of 22 faults where the likeliest cause is the true one and a rule is broken. That count did not move when the 7 faults were added, because none of them is the likeliest cause of its complaint: its share fell from 40% of tasks to 27%. No gate can close that. On those tasks its report is the same as a solver's, and on the rest it is wrong: 20 points where a solver has 100. A model that learned which values an excursion is ever on would be this script.

What would shrink that, none of it built:

- **More causes for each kind of notification**, so the likeliest one is right less often. This is the one that lowers 180.
- **The same values as a real cause in some tasks**: a soak or a coating far enough over its limit to be a fault of its own. Then nothing can write a value off without reading how far over it is and what the log says of it.
- **Evidence cited as the finding itself**, not the name of its source. A guesser cites the right sources for its guess without reading them.

The solver is a warning of its own. With the graph, reading which value is flagged and looking up its cause is the whole of the work on 14 faults. That tests whether a model uses a grounding tool, not whether it can investigate.

## Run a model

Any endpoint that speaks OpenAI-style chat completions with tool calls, for example vLLM or Ollama serving an open model.

```bash
export MODEL_KEY=...                      # only if the endpoint needs a key; it is read from the environment, never from a file
python -m assay_env model --plant tablets --url http://localhost:8000/v1/chat/completions --model your-model --key-env MODEL_KEY --tasks 0-15 --out runs
```

It prints one line per task and the same tables as above, and saves one JSON file per run under `runs/<model>/`: the instruction, every call and answer, the model's messages, token counts, the report and its score. That file is our own format, not a standard trajectory format. `run --out` saves the same for the built-in agents; the reference solvers' runs are worked examples a model can be fine-tuned on.

Start with two blocks (`--tasks 0-13` for fasteners, `--tasks 0-15` for tablets: every fault at both levels) to see whether the model can use the tools at all.

Add `--graph` to offer the plant graph as two more tools. Those runs are saved apart, under `runs/<model>+graph/`, so the same model can be compared with and without it.

## Use it from Python

```python
from assay_env import tasks
from assay_env.episode import Episode

episode = Episode(tasks.task(8, "tablets"))
print(episode.instruction)                       # text for the model
episode.tools                                    # tool definitions (name, description, JSON schema)
rows = episode.call("station_records", {"station": "granulation", "first": "B-0340", "last": "B-0369"})["rows"]
episode.call("submit_report", {"cause": "over_granulation", "evidence": ["granulation"], "hold_batches": ["B-0353 to B-0363"], "actions": []})
episode.result()                                 # {'root': 20, 'evidence': 8, 'containment': 20, 'action': 0, 'efficiency': 10, 'total': 58, 'solved': False, ...}

with_graph = Episode(tasks.task(8, "tablets"), graph=True)       # the same task, with graph_check and graph_ask among its tools
with_graph.call("graph_check", {})["rows"]
```

`tasks.task(i, plant)` works for any `i`, so the generator makes as many tasks as are asked for. The default set is 30 blocks for each plant. A block holds one task for each of the plant's faults, in an order that changes; blocks alternate level 1 and level 2, and every fifth block is marked `held_out` (42 fastener tasks, 48 tablet tasks) so that nothing trained on is used to test.

### Adding a plant

A plant is two modules in `assay_env/plants/`. The world module (`tablets.py`) runs the plant and hides the fault: `build(seed, fault, level)` returns the records, the notification and the known answer. The kit module (`tablets_kit.py`) is the plant as an agent sees it: the tool definitions and what each returns, the text of the brief, and a reference solver that uses only those tools. The episode, the scorer, the cheats, the gate and the model runner are shared. Add the plant's name to `plants/__init__.py`, give it a first seed in `tasks.py`, and the gate will say whether it holds up.

## How the reinforcement-learning work goes on from here

Assay does not train the large models; the labs do. Our work is the environments, the tasks and the scorer they train on, and the proof that those are sound.

| Stage | What gets built | Done when |
|---|---|---|
| 1. Environment | This folder | Done for two plants: the gate passes on 660 tasks |
| 2. First model runs | Open models and one frontier model on all tasks, with `model` | A score table per model. Tasks that every run solves or no run solves teach nothing, so the mix is tuned until most sit in between |
| 3. Package for labs | Each task as a folder in the Harbor format: the plant as a side service the agent reaches only through the tools, the scorer in its own container | On a machine with Docker, an oracle run earns full reward and every cheat earns none |
| 4. More plants, more faults | The tablet plant is in. Still to do: faults for the moulding plant, more causes for each notification, harder levels, and a second pharma process | 1,000 or more tasks with a smooth spread of difficulty |
| 5. One model of the plant | A graph every plant shares: site, area, unit, batch, record, tool and instrument as linked things, in the terms of ISA-95. Built in the [plant graph](../graph/README.md) and offered to an agent as two tools: see *With the plant graph* above. One solver now works both plants through it, and the gate has checks for that setting. Still to do: cite evidence as things in the graph and not as source names, and run a model with it | The same tools and the same scorer work on any plant that fills the graph |
| 6. Process signals | Sensor traces for each batch, with a golden-batch model (PCA, PLS) offered to the agent as a tool | Tasks where the cause shows in a trace before it shows in a record |
| 7. Real records | Coded cases from the [intake pipeline](../intake/README.md), used three ways: to tune the simulator's rates and noise, to make case-based tasks with an expert's answer, and to keep a private held-out set | A first partner's closed cases turned into graded tasks |
| 8. Expert rubric | A retired quality head grades free-text investigation reports; the rubric becomes a judge that scores what a closed list cannot | The judge agrees with the expert on cases it has not seen |
| 9. Sell | Task sets, held-out evaluations and worked example runs | One paid lab pilot, the first milestone in the [master plan](../docs/INVESTOR_BRIEF.md) |

Three things from how labs buy this kind of work shaped the build. In Epoch AI's [interviews with 18 people who build and buy RL environments](https://epoch.ai/gradient-updates/state-of-rl-envs), resistance to reward hacking came first among the quality criteria, which is why the gate and the cheats exist. The same interviews say a task that every run passes or every run fails gives training nothing to learn from, which is why there are levels and why stage 2 comes before anything is sold. The `held_out` split is cut before any training so that an honest test set exists. And task folders in the [Harbor](https://github.com/harbor-framework/harbor) format are a common way to ship tasks to labs. Harbor 0.27.0's task schema has what stage 3 needs (a verifier in its own container, side services, and hooks that copy a service's state out for scoring); that was read from the package, not run.

**What stays private.** This repository is the open sample. Its generator and seeds are public, so a model can learn these answers from GitHub. Task sets for sale and held-out evaluations come from private seeds, a private fault library and numbers tuned on partner records.

## What has not been done

- No model has been run, with or without the graph tools. The stand-in used in the tests replays the reference solver over HTTP.
- A guesser that has been told which values an excursion is ever on solves 180 of 660 tasks (27%) with the graph tools on: every task where the likeliest cause is the true one and a rule is broken. The gate does not and cannot fail it. See *What the graph changes*.
- The excursion is one of two kinds in each plant, always closed in the log in the same words. It was written to defeat scripts that do not read. Nobody has tested what a model makes of it.
- The graph tools answer set questions. An agent cannot send its own query to the graph, and a report still cites evidence by source name.
- Nothing has been run in Docker and the Harbor packaging is not built.
- The plant and its hidden fault live in the same process as the agent's calls. That is safe for a model that only sends tool calls. An agent that can run code must reach the plant through a service, which is stage 3.
- The moulding plant still has a single fault at a fixed time, so it is not in the environment. The 3D twin shows one of the tablet plant's eleven faults, kneading beyond the validated time.
- The cause and the actions are chosen from closed lists. A free-text investigation report is not scored yet.
- The faults are simplified, one at a time, and the size of each effect is assumed. No metallurgist, pharmacist or quality head has reviewed them.
- The tablet plant covers finding the cause and the affected batches. It does not cover the rest of a GMP investigation: the laboratory's own phase 1 checklist, the impact assessment, checking that an action worked, or reporting to a regulator. It has one product on one line, and no faults yet in stability, cleaning, water or the room environment.
- Laboratory tests cost a flat 2 points. Their real cost and waiting time are not modelled.
- The model runner makes one request at a time, with no streaming and no cost tracking beyond token counts.

## Layout

```
assay_env/
  plants/
    fasteners.py       the fastener plant: eleven faults, leads, logs, laboratory, and the known answer
    fasteners_kit.py   its tools, its brief, its reference solver
    tablets.py         the tablet plant: eleven faults, leads, logs, laboratory, and the known answer, on the twin's batch simulator
    tablets_kit.py     its tools, its brief, its reference solver
    unrelated.py       the excursion every run has that is not its fault: which lots it is on, and the log entry that closed it
  toolkit.py           what every plant's tools share
  episode.py           one investigation: brief, calls, limits, report, transcript
  graph_tools.py       the plant graph as two more tools, loaded only when an episode asks for it
  verify.py            the scorer
  agents.py            oracle, baselines, guessers and cheats, for any plant, and a solver and five guessers that use the graph
  llm.py               runs a model over an OpenAI-style endpoint
  tasks.py             the task lists and their split
  cli.py               brief, run, gate, graph, tasks, model
tests/                 720 tests: 15 on the twin's data, and 27 on the graph tools that are skipped when rdflib and pySHACL are not installed
```

Both plants run on the twin's simulators in `twin/sim/sim`. In `fasteners.py`, `simulate()` takes an optional `window` for when the oven heater fails. Left out, it gives the run the twin shows. `tablets.py` holds the tablet plant's batches, limits and logs, and the one story the twin tells. `tests/test_twin.py` checks that the twin's data files are what the simulators make, for all three plants.
