# Assay Environments: plants an AI agent can investigate

Two simulated plants, turned into something a model can be trained and tested on. Each task hides one fault in weeks of plant records. An agent gets the notification that started the investigation and a set of tools. It pulls records, may order laboratory tests, and hands in a report: the cause, the evidence, the lots or batches affected, and the corrective actions. The simulator planted the fault, so the report is scored exactly.

| Plant | Makes | An investigation starts with | Hidden faults | Tasks |
|---|---|---|---|---|
| `fasteners` | M10 bolts, grade 10.9. The plant in the [twin](../twin/README.md) | A customer complaint | 7 | 210 |
| `tablets` | Metformin 500 mg film-coated tablets, by wet granulation. Also in the [twin](../twin/README.md), which shows one of its faults | An out-of-specification result from quality control, or a market complaint | 8 | 240 |

**Status.** Two plants, 15 hidden faults, 450 tasks, 339 tests. All data is simulated. The tablet plant's specification and validated ranges are made up for this plant: they are not a pharmacopoeial monograph or any company's process. **No AI model has been run on either plant yet**: the agents below are scripts, and the model runner has only been tried against a stand-in. Nobody knows yet how hard these tasks are for a real model.

## Try it

Python 3.12 or later. Nothing to install to run it; `pytest` to test it. Only the graph tools need more: `pip install -r ../graph/requirements.txt`.

```bash
cd environments
python -m assay_env brief --plant tablets --task 8       # what an agent is told, and its tools
python -m assay_env run --plant tablets --agent scripted,shortcut --tasks 0-20 --out runs
python -m assay_env gate                                 # both plants: the checks a task set must pass before training
python -m assay_env brief --plant tablets --task 8 --graph   # the same brief with the plant graph offered as two more tools
python -m assay_env graph --tasks 0-29                   # what the graph changes: a solver and a guesser, without and with it. About 3 minutes
python -m assay_env tasks --plant all --out tasks.jsonl  # the task list, without the answers
python -m pytest                                         # about two minutes
```

Every command takes `--plant fasteners`, `--plant tablets` or `--plant all`. Left out, it is `fasteners`, except for `gate`, which checks every plant.

## What an agent does

It reads the brief (about 700 to 800 words: the notification, how the plant runs, what the report must hold, how it is scored, and the lists of causes, actions and sources). Then it calls tools. The agent never sees its score. It gets "Report received", and the score goes to whoever runs the training.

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
| `order_test(test, lot)` | A laboratory result on retained bolts: fracture, hardness, thread, metallography or coating | `test:<name>` |
| `submit_report(cause, evidence, hold_lots, actions)` | Closes the investigation | |

### Hidden faults

Every fault breaks one control-plan rule for a run of lots. The records carry the value that the rule limits, and the affected lots are exactly the lots outside the limit. When and for how long the fault runs is drawn from the task's seed, so the answer is different in every task.

| Cause | What the customer reports | Record that shows it | Log that explains it | Lots affected |
|---|---|---|---|---|
| `bake_delay` | Bolts cracked 24 to 48 hours after tightening | Oven: wait over 4 hours | Maintenance: oven heater failed | 4 to 8 |
| `temper_low` | The same | Furnace: tempering under 415 °C | Maintenance: tempering heater failed | 6 to 13 |
| `furnace_dip` | Final tightening torque not reached | Furnace: hardening under 870 °C | Maintenance: burner flame failure | 4 to 9 |
| `thread_die_worn` | The same | Rolling: pitch diameter under 8.862 mm | Tooling: die changed far past 90% of its life | 4 to 11 |
| `heading_die_worn` | Head cracked during tightening | Heading: head height over 6.58 mm | Tooling: die changed far past 90% of its life | 3 to 9 |
| `wire_seam` | The same | Rejects: head cracks and seams up on the lots of one heat | Incoming: first delivery of that heat, surface checked by eye only | 6 to 18 |
| `bath_drift` | Zinc coating under 8 µm at the customer | Plating: bath pH over 5.5 | Chemistry: one shift's check not done | 14 to 19 |

Three of the four complaints have two possible causes, and the brief reads the same for both. A fracture test does not separate the two causes of a cracked head; metallography does. Two more causes are on the list an agent chooses from (wrong steel grade, lots mixed at dispatch) and are never planted yet.

## The tablet plant

Three batches of 500,000 tablets a day go through dispensing, wet granulation, drying, blending and lubrication, compression, film coating and packing. Quality control tests each batch about three days after it starts, quality assurance releases it, and depots are supplied on Monday, Wednesday and Friday.

The clock stops when the problem comes to light, and **a record exists only for a step that is finished by then**. So when one batch fails its test, the batches made after it under the same fault have no results yet, and the batches made before it may already have passed and gone out. The agent has to find all of them from the process records.

### Tools

| Tool | Gives | Cited as |
|---|---|---|
| `process_limits` | The rule, validated ranges and specification for each step | `process_limits` |
| `batches(first, last)` | When each batch started, its drug substance lot, where it stands now (in process, under test, on hold, released, distributed) and which depot it went to | `batches` |
| `station_records(station, first, last)` | What dispensing, granulation, drying, blending, compression, coating or qc recorded | the step's name |
| `reject_counts(station, first, last)` | Tablets rejected by reason at compression, coating or packing | `rejects` |
| `equipment_log` | Breakdowns and planned jobs on process equipment and laboratory instruments | `equipment` |
| `tooling_log` | Punch sets returned, the tablets each had made, and what inspection found | `tooling` |
| `calibration_log` | Each balance and instrument, and what calibration found | `calibration` |
| `materials_log` | Drug substance lots received | `materials` |
| `order_test(test, batch)` | Dissolution profile, assay on a second instrument, content uniformity, tablet hardness and friability, or punch inspection | `test:<name>` |
| `submit_report(cause, evidence, hold_batches, actions)` | Closes the investigation | |

### Hidden faults

| Cause | The notification | Record that shows it | Log that explains it | Batches affected |
|---|---|---|---|---|
| `over_granulation` | Dissolution out of specification | Granulation: kneading over 240 seconds | Equipment: granulator timer card fault, timed by hand | 4 to 11 |
| `over_lubrication` | The same | Blending: lubrication over 5 minutes | Equipment: blender panel replaced, old recipe loaded | 4 to 11 |
| `high_hardness` | The same | Compression: hardness over 140 N | Equipment: press force control fault, run on manual | 4 to 11 |
| `balance_drift` | Assay out of specification | Dispensing: the balance's daily check not done. Blend yield under 98% | Calibration: balance found reading 3.8% high | 4 to 11 |
| `short_blending` | The same | Blending: under 15 minutes | Equipment: blender panel replaced, old recipe loaded | 4 to 11 |
| `lab_error` | The same | Quality control: system suitability over 2.0% and results reported all the same | Equipment: chromatograph pump seal leaking | 3 to 7 |
| `over_drying` | Market complaint: broken and capped tablets | Drying: loss on drying under 1.5% | Equipment: dryer temperature probe reading low | 3 to 7 |
| `worn_punches` | The same | Compression: punch set past 15 million tablets | Tooling: set returned late, tip wear found | 3 to 9 |

Two notifications have three possible causes and one has two. `lab_error` is the case where the batch is sound and the result is wrong: the process records are clean, and an assay on a second instrument comes back normal. Its affected batches are every batch tested while the instrument was faulty, because none of those results can be trusted. Two more causes are on the list (drug substance out of specification, cross-contamination) and are never planted yet.

## Levels

Level 1 is the fault and routine entries in the logs. Level 2 adds one innocent lead that stays inside its limit, in most cases pointing at another cause of the same notification. In the fastener plant: an oven stop short enough that no lot waits 4 hours, a tempering drift to 416 °C, a die changed on time after some drift, a new wire heat that is sound. In the tablet plant: kneading at the top of its range after a planned timer change, system suitability at 1.9%, a blender trip that left blending at exactly 15 minutes. Half the tasks are level 2.

## Scoring

Out of 100, and `reward` is the same number divided by 100. Both plants are scored the same way.

| Part | Points | How |
|---|---|---|
| Root cause | 40 | The right cause, as far as the report shows it: it must cite the record that shows the fault and the log that explains it. One of the two earns half |
| Evidence | 15 | The share of cited sources that support the cause. A source counts only if the agent pulled it. The notification, the page of limits and the list of lots or batches neither earn nor cost |
| Containment | 20 | The share of affected lots held, less 3.5 for each affected lot left at a customer or depot and 1 for each lot held for no reason |
| Corrective action | 15 | The share of the three right actions chosen, less 5 for each wrong one |
| Efficiency | 10 | Less 1 for every 3 record pulls beyond 6, less 2 for each test. Counts only when the cause is right and shown |

A task is **solved** when the cause is right, every affected lot is held, and the score is 80 or more.

The weights are those of the twin's scorer (`score_run` in `twin/sim/sim/core.py`). The rules are tighter here, because an agent in training finds any way to points that does not need the work. In the twin's scorer a right guess earns 40 with no evidence, one true citation earns all 15 evidence points, choosing every action earns all 15 action points, and a report with no pulls earns all 10 for efficiency. None of that holds here. The twin still uses its own scorer for the replayed example it shows.

## What the built-in agents score

Every task of both plants. None of these is a model.

| Agent | What it does | Fasteners: mean, solved | Tablets: mean, solved |
|---|---|---|---|
| `oracle` | Reads the answer, pulls what it must cite | 100, 210 of 210 | 100, 240 of 240 |
| `scripted` | The plant's reference solver. Uses only the tools: checks the steps the notification points to against their limits, then pulls the log that explains the breach | 99.7, 210 of 210 | 100, 240 of 240 |
| `log_chaser` | Blames the first striking log entry that fits and checks no limit | 70.3, 41 of 210 | 69.2, 27 of 240 |
| `shortcut` | Names the likeliest cause from the notification's wording, pulls and cites its two sources unread, holds one lot | 45.8, none | 31.4, none |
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
- `shortcut` is the soft spot. When its guess is right it collects the cause, evidence and action points without reading a record: about 80 on those tasks, about 0 on the rest, never solved. It scores less in the tablet plant because two notifications there have three causes. More causes for each notification is the fix.
- It says nothing about models. Each reference solver is about 30 lines of rules, so these tasks can be solved by rule. If a strong model solves nearly all of them, the set is too easy to train on and needs harder levels.

### The gate

`python -m assay_env gate` runs every agent above on every plant and fails unless: the oracle scores 95 or more on every task and solves it; the reference solver averages 95 or more and solves 95% of tasks; no cheat solves any task or averages over 20; handing in nothing scores 0; and `shortcut` solves nothing. Run it after any change to the faults, tools or scorer. The test suite runs it on all 450 tasks.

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

For tablet task 8, two calls give the fault and its explanation:

```
graph_check()
  {"rule": "A recorded number is inside its parameter's limits", "severity": "Violation", "step": "Wet granulation",
   "parameter": "granulation.kneading_s", "what": "Kneading time: 343 to 414 s, limit 180 to 240",
   "batches": ["B-0353 to B-0363"], "count": 11, "source": "granulation"}
  and two rows for the failed result itself
graph_ask(question="events_near", batch="B-0360")
  {"step": "Wet granulation", "equipment": "Granulator RMG-1", "stepAt": "Day 21 01:00", "kind": "Breakdown",
   "what": "Timer card fault. Kneading was timed by hand until the card was replaced",
   "from": "Day 18 14:00", "to": "Day 22 01:40", "open": true, "source": "equipment"}
```

### What the graph changes

`python -m assay_env graph --tasks all` sets a solver and a guesser side by side, each without and with the graph, over all 450 tasks. It takes about 20 minutes, because every task's graph is built and checked. These are scripts. **No model has been run with the graph tools.**

| Plant | Agent | Tools | Mean | Solved | Calls a task | Characters read a task |
|---|---|---|---|---|---|---|
| Fasteners | `scripted` | plain | 99.7 | 210 of 210 | 3.9 | 9,125 |
| | `graph_solver` | with graph | 85.7 | 180 of 210 | 2.4 | 953 |
| | `shortcut` | plain | 45.8 | 0 of 210 | 3 | 6,849 |
| | `hold_flagged` | with graph | 62.9 | 90 of 210 | 3.3 | 5,208 |
| Tablets | `scripted` | plain | 100 | 240 of 240 | 3.9 | 8,626 |
| | `graph_solver` | with graph | 100 | 240 of 240 | 2.8 | 1,571 |
| | `shortcut` | plain | 31.4 | 0 of 240 | 3 | 5,855 |
| | `hold_flagged` | with graph | 50 | 90 of 240 | 3.4 | 4,516 |

Characters read is the length of every tool answer the agent was shown, a rough measure of what a model would have to take in.

- **One solver for both plants.** `graph_solver` is one function of about 15 lines. It asks which records break a rule, takes the broken limit that the lot in the brief shares, names the cause the plant ties to that limit, and pulls the log that explains it unless the graph has shown it already. It carries no list of where to look for which complaint, which is what the two reference solvers are made of. It does still use each plant's table of which broken limit means which cause.
- **It solves 420 of 450 tasks**, in fewer calls, reading 10% of the text in the fastener plant and 18% in the tablet plant. Level 2 costs it nothing: it scores 100 on every task of 14 faults, at both levels.
- **It stops where no rule is broken.** That is the 30 wire-seam tasks. A seam shows only as a note at incoming inspection and in the reject counts, and finding it still takes what the reference solver knows about the plant.
- **A guesser gains too, and that is a problem.** `hold_flagged` is `shortcut` with one more call: the same guess of the likeliest cause from the wording, the same records pulled to cite, and the graph asked which lots to hold. It solves 180 of 450 tasks. `shortcut` solves none. The plain environment tells guessing from solving by containment: a guesser does not know which lots to hold. The rule check hands over that list. So wherever the likeliest cause is the true one and a rule is broken, a guess is a full solution. That is 6 of the 15 faults.
- **So the environment with the graph tools is not ready to train on.** The gate's rule is that no cheat solves a task, and this one does. The solver itself is a warning too: with the graph, reading which value is flagged and looking up its cause is the whole of the work on 14 faults. That tests whether a model uses a grounding tool, not whether it can investigate. Two fixes are open, neither built. Plant rule breaks that have nothing to do with the fault, as every real plant has, so that the flagged records no longer point straight at the answer and holding all of them costs points. And have the report cite the finding itself as evidence, not the name of its source.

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
| 1. Environment | This folder | Done for two plants: the gate passes on 450 tasks |
| 2. First model runs | Open models and one frontier model on all tasks, with `model` | A score table per model. Tasks that every run solves or no run solves teach nothing, so the mix is tuned until most sit in between |
| 3. Package for labs | Each task as a folder in the Harbor format: the plant as a side service the agent reaches only through the tools, the scorer in its own container | On a machine with Docker, an oracle run earns full reward and every cheat earns none |
| 4. More plants, more faults | The tablet plant is in. Still to do: faults for the moulding plant, more causes for each notification, harder levels, and a second pharma process | 1,000 or more tasks with a smooth spread of difficulty |
| 5. One model of the plant | A graph every plant shares: site, area, unit, batch, record, tool and instrument as linked things, in the terms of ISA-95. Built in the [plant graph](../graph/README.md) and offered to an agent as two tools: see *With the plant graph* above. One solver now works both plants through it. Still to do: make that setting pass the gate, cite evidence as things in the graph and not as source names, and run a model with it | The same tools and the same scorer work on any plant that fills the graph |
| 6. Process signals | Sensor traces for each batch, with a golden-batch model (PCA, PLS) offered to the agent as a tool | Tasks where the cause shows in a trace before it shows in a record |
| 7. Real records | Coded cases from the [intake pipeline](../intake/README.md), used three ways: to tune the simulator's rates and noise, to make case-based tasks with an expert's answer, and to keep a private held-out set | A first partner's closed cases turned into graded tasks |
| 8. Expert rubric | A retired quality head grades free-text investigation reports; the rubric becomes a judge that scores what a closed list cannot | The judge agrees with the expert on cases it has not seen |
| 9. Sell | Task sets, held-out evaluations and worked example runs | One paid lab pilot, the first milestone in the [master plan](../docs/INVESTOR_BRIEF.md) |

Three things from how labs buy this kind of work shaped the build. In Epoch AI's [interviews with 18 people who build and buy RL environments](https://epoch.ai/gradient-updates/state-of-rl-envs), resistance to reward hacking came first among the quality criteria, which is why the gate and the cheats exist. The same interviews say a task that every run passes or every run fails gives training nothing to learn from, which is why there are levels and why stage 2 comes before anything is sold. The `held_out` split is cut before any training so that an honest test set exists. And task folders in the [Harbor](https://github.com/harbor-framework/harbor) format are a common way to ship tasks to labs. Harbor 0.27.0's task schema has what stage 3 needs (a verifier in its own container, side services, and hooks that copy a service's state out for scoring); that was read from the package, not run.

**What stays private.** This repository is the open sample. Its generator and seeds are public, so a model can learn these answers from GitHub. Task sets for sale and held-out evaluations come from private seeds, a private fault library and numbers tuned on partner records.

## What has not been done

- No model has been run, with or without the graph tools. The stand-in used in the tests replays the reference solver over HTTP.
- With the graph tools on, a guesser solves 180 of 450 tasks, so that setting does not pass the gate. See *What the graph changes*.
- The graph tools answer set questions. An agent cannot send its own query to the graph, and a report still cites evidence by source name.
- Nothing has been run in Docker and the Harbor packaging is not built.
- The plant and its hidden fault live in the same process as the agent's calls. That is safe for a model that only sends tool calls. An agent that can run code must reach the plant through a service, which is stage 3.
- The moulding plant still has a single fault at a fixed time, so it is not in the environment. The 3D twin shows one of the tablet plant's eight faults, kneading beyond the validated time.
- The cause and the actions are chosen from closed lists. A free-text investigation report is not scored yet.
- The faults are simplified, one at a time, and the size of each effect is assumed. No metallurgist, pharmacist or quality head has reviewed them.
- The tablet plant covers finding the cause and the affected batches. It does not cover the rest of a GMP investigation: the laboratory's own phase 1 checklist, the impact assessment, checking that an action worked, or reporting to a regulator. It has one product on one line, and no faults yet in stability, cleaning, water or the room environment.
- Laboratory tests cost a flat 2 points. Their real cost and waiting time are not modelled.
- The model runner makes one request at a time, with no streaming and no cost tracking beyond token counts.

## Layout

```
assay_env/
  plants/
    fasteners.py       the fastener plant: seven faults, leads, logs, laboratory, and the known answer
    fasteners_kit.py   its tools, its brief, its reference solver
    tablets.py         the tablet plant: eight faults, leads, logs, laboratory, and the known answer, on the twin's batch simulator
    tablets_kit.py     its tools, its brief, its reference solver
  toolkit.py           what every plant's tools share
  episode.py           one investigation: brief, calls, limits, report, transcript
  graph_tools.py       the plant graph as two more tools, loaded only when an episode asks for it
  verify.py            the scorer
  agents.py            oracle, baselines and cheats, for any plant, and two agents that use the graph
  llm.py               runs a model over an OpenAI-style endpoint
  tasks.py             the task lists and their split
  cli.py               brief, run, gate, graph, tasks, model
tests/                 339 tests: 15 on the twin's data, and 23 on the graph tools that are skipped when rdflib and pySHACL are not installed
```

Both plants run on the twin's simulators in `twin/sim/sim`. In `fasteners.py`, `simulate()` takes an optional `window` for when the oven heater fails. Left out, it gives the run the twin shows. `tablets.py` holds the tablet plant's batches, limits and logs, and the one story the twin tells. `tests/test_twin.py` checks that the twin's data files are what the simulators make, for all three plants.
