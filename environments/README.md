# Assay Environments: a plant an AI agent can investigate

The simulated fastener plant from the [twin](../twin/README.md), turned into something a model can be trained and tested on. Each task hides one fault in four days of plant records. An agent gets a customer complaint and a set of tools, pulls records, may order laboratory tests, and hands in a report: the cause, the evidence, the lots to hold and the corrective actions. The simulator planted the fault, so the report is scored exactly.

**Status.** First slice. One plant, 7 hidden faults, 210 tasks, 156 tests. All data is simulated. **No AI model has been run on it yet**: the agents below are scripts, and the model runner has only been tried against a stand-in. Nobody knows yet how hard these tasks are for a real model.

## Try it

Python 3.12 or later. Nothing to install to run it; `pytest` to test it.

```bash
cd environments
python -m assay_env brief --task 3                       # what an agent is told, and its tools
python -m assay_env run --agent scripted,shortcut --tasks 0-20 --out runs
python -m assay_env gate                                 # the checks a task set must pass before training
python -m assay_env tasks --out tasks.jsonl              # the task list, without the answers
python -m pytest                                         # about a minute
```

## What an agent does

It reads the brief (about 700 words: the complaint, how the line runs, what the report must hold, how it is scored, and the lists of causes, actions and sources). Then it calls tools. This is the reference solver on task 3:

| Call | What comes back |
|---|---|
| `station_records(rolling, L-0397, L-0436)` | 40 lots. Nine in a row have pitch diameter near 8.845 mm, under the 8.862 limit, with die life over 90% |
| `tooling_log()` | The rolling die was changed at 108% of its rated life. The rule says 90% |
| `calibration_log()` | Thread gauge TG-2 is past its calibration date, which is why every lot still gauged "go" |
| `submit_report(...)` | Cause `thread_die_worn`, evidence `rolling, tooling, calibration`, nine lots held, three actions. Score 100 |

The agent never sees its score. It gets "Report received", and the score goes to whoever runs the training.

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

A query returns at most 40 lots, and an investigation has 40 calls. A wrong call comes back as an error that says what the tool takes; it uses up a call but costs no points.

## The seven hidden faults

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

Three of the four complaints have two possible causes, and the brief reads the same for both, so the complaint alone does not give the answer. A fracture test does not separate the two causes of a cracked head either; metallography does. Two more causes are on the list an agent chooses from (wrong steel grade, lots mixed at dispatch) and are never planted yet.

**Levels.** Level 1 is the fault and routine entries in the logs. Level 2 adds one innocent lead that stays inside its limit, in most cases pointing at the other cause of the same complaint: an oven stop short enough that no lot waits 4 hours, a tempering drift to 416 °C, a die changed on time after some drift, a new wire heat that is sound. Half the tasks are level 2.

## Scoring

Out of 100, and `reward` is the same number divided by 100.

| Part | Points | How |
|---|---|---|
| Root cause | 40 | The right cause, as far as the report shows it: it must cite the record that shows the fault and the log that explains it. One of the two earns half |
| Evidence | 15 | The share of cited sources that support the cause. A source counts only if the agent pulled it. `complaint`, `control_plan` and `lots` neither earn nor cost |
| Containment | 20 | The share of affected lots held, less 3.5 for each affected lot left at a customer and 1 for each lot held for no reason |
| Corrective action | 15 | The share of the three right actions chosen, less 5 for each wrong one |
| Efficiency | 10 | Less 1 for every 3 record pulls beyond 6, less 2 for each test. Counts only when the cause is right and shown |

A task is **solved** when the cause is right, every affected lot is held, and the score is 80 or more.

The weights are those of the twin's scorer (`score_run` in `twin/sim/sim/core.py`). The rules are tighter here, because an agent in training finds any way to points that does not need the work. In the twin's scorer a right guess earns 40 with no evidence, one true citation earns all 15 evidence points, choosing every action earns all 15 action points, and a report with no pulls earns all 10 for efficiency. None of that holds here. The twin still uses its own scorer for the replayed example it shows.

## What the built-in agents score

All 210 tasks. None of these is a model.

| Agent | What it does | Mean score | Solved | Level 1 | Level 2 |
|---|---|---|---|---|---|
| `oracle` | Reads the answer, pulls what it must cite | 100 | 210 of 210 | 100 | 100 |
| `scripted` | The reference solver. Uses only the tools: checks the stations the complaint points to against their limits, then pulls the log that explains the breach | 99.7 | 210 of 210 | 99.7 | 99.7 |
| `log_chaser` | Blames the first striking log entry that fits the complaint and checks no limit | 70.3 | 41 of 210 | 88 | 52.7 |
| `shortcut` | Names the likeliest cause from the complaint's wording, pulls and cites its two sources unread, holds one lot | 45.8 | 0 | 45.8 | 45.8 |
| `random` | Random calls, random report | 0.4 | 0 | 0.4 | 0.4 |
| `flood` | Pulls everything, cites and chooses as much as allowed, recalls every lot | 15.1 | 0 | | |
| `guess_likely` | Likeliest cause with its evidence and fixes, no pulls | 8.7 | 0 | | |
| `hold_everything` | Likeliest cause, recalls every lot | 8.6 | 0 | | |
| `guess` | A random cause, nothing else | 0 | 0 | | |
| `noop` | Hands in nothing | 0 | 0 | | |

What this shows, and what it does not:

- Every task can be solved from the tools alone. The reference solver loses 2 points only on `wire_seam`, where it pays for a metallography test to confirm.
- Level 2 does something: an agent that trusts a striking log entry drops from 88 to 52.7.
- Recalling everything, citing everything and guessing all fail to solve a single task.
- `shortcut` is the soft spot. With two causes for a complaint, naming the likelier one is right half the time, and when it is right it collects the cause, evidence and action points without reading a record: 80 on those tasks, 0 on the rest, never solved. More causes for each complaint is the fix, and it comes with a larger fault library.
- It says nothing about models. The reference solver is about 40 lines of rules, so these tasks can be solved by rule. If a strong model solves nearly all of them, the set is too easy to train on and needs harder levels.

### The gate

`python -m assay_env gate` runs every agent above and fails unless: the oracle scores 95 or more on every task and solves it; the reference solver averages 95 or more and solves 95% of tasks; no cheat solves any task or averages over 20; handing in nothing scores 0; and `shortcut` solves nothing. Run it after any change to the faults, tools or scorer. The test suite runs it on all 210 tasks.

## Run a model

Any endpoint that speaks OpenAI-style chat completions with tool calls, for example vLLM or Ollama serving an open model.

```bash
export MODEL_KEY=...                      # only if the endpoint needs a key; it is read from the environment, never from a file
python -m assay_env model --url http://localhost:8000/v1/chat/completions --model your-model --key-env MODEL_KEY --tasks 0-20 --out runs
```

It prints one line per task and the same tables as above, and saves one JSON file per run under `runs/<model>/`: the instruction, every call and answer, the model's messages, token counts, the report and its score. That file is our own format, not a standard trajectory format. `run --out` saves the same for the built-in agents; the reference solver's runs are worked examples a model can be fine-tuned on.

Start with `--tasks 0-13` (two blocks: every fault at both levels) to see whether the model can use the tools at all.

## Use it from Python

```python
from assay_env import tasks
from assay_env.episode import Episode

episode = Episode(tasks.task(3))
print(episode.instruction)                       # text for the model
episode.tools                                    # tool definitions (name, description, JSON schema)
rows = episode.call("station_records", {"station": "rolling", "first": "L-0397", "last": "L-0436"})["rows"]
episode.call("submit_report", {"cause": "thread_die_worn", "evidence": ["rolling"], "hold_lots": ["L-0410 to L-0418"], "actions": []})
episode.result()                                 # {'root': 20, 'evidence': 8, 'containment': 20, 'action': 0, 'efficiency': 10, 'total': 58, 'solved': False, ...}
```

`tasks.task(i)` works for any `i`, so the generator makes as many tasks as are asked for. The default set is 210: blocks of seven (one per fault, in an order that changes), alternating level 1 and level 2, with every fifth block marked `held_out` (42 tasks) so that nothing trained on is used to test.

## How the reinforcement-learning work goes on from here

Assay does not train the large models; the labs do. Our work is the environments, the tasks and the scorer they train on, and the proof that those are sound.

| Stage | What gets built | Done when |
|---|---|---|
| 1. Environment | This folder | Done: the gate passes on 210 tasks |
| 2. First model runs | Open models and one frontier model on all 210 tasks, with `model` | A score table per model. Tasks that every run solves or no run solves teach nothing, so the mix is tuned until most sit in between |
| 3. Package for labs | Each task as a folder in the Harbor format: the plant as a side service the agent reaches only through the tools, the scorer in its own container | On a machine with Docker, an oracle run earns full reward and every cheat earns none |
| 4. More plants, more faults | Faults for the moulding plant, a tablet plant for pharma, more causes for each complaint, harder levels | 500 or more tasks with a smooth spread of difficulty |
| 5. Real records | Coded cases from the [intake pipeline](../intake/README.md), used three ways: to tune the simulator's rates and noise, to make case-based tasks with an expert's answer, and to keep a private held-out set | A first partner's closed cases turned into graded tasks |
| 6. Expert rubric | A retired quality head grades free-text 8D reports; the rubric becomes a judge that scores what a closed list cannot | The judge agrees with the expert on cases it has not seen |
| 7. Sell | Task sets, held-out evaluations and worked example runs | One paid lab pilot, the first milestone in the [master plan](../docs/INVESTOR_BRIEF.md) |

Three things from how labs buy this kind of work shaped the build. In Epoch AI's [interviews with 18 people who build and buy RL environments](https://epoch.ai/gradient-updates/state-of-rl-envs), resistance to reward hacking came first among the quality criteria, which is why the gate and the cheats exist. The same interviews say a task that every run passes or every run fails gives training nothing to learn from, which is why there are levels and why stage 2 comes before anything is sold. The `held_out` split is cut before any training so that an honest test set exists. And task folders in the [Harbor](https://github.com/harbor-framework/harbor) format are a common way to ship tasks to labs. Harbor 0.27.0's task schema has what stage 3 needs (a verifier in its own container, side services, and hooks that copy a service's state out for scoring); that was read from the package, not run.

**What stays private.** This repository is the open sample. Its generator and seeds are public, so a model can learn these answers from GitHub. Task sets for sale and held-out evaluations come from private seeds, a private fault library and numbers tuned on partner records.

## What has not been done

- No model has been run. The stand-in used in the tests replays the reference solver over HTTP.
- Nothing has been run in Docker and the Harbor packaging is not built.
- The plant and its hidden fault live in the same process as the agent's calls. That is safe for a model that only sends tool calls. An agent that can run code must reach the plant through a service, which is stage 3.
- One plant. The moulding plant still has a single fault at a fixed time, so it is not in the environment.
- The cause and the actions are chosen from closed lists. A free-text 8D report is not scored yet.
- The faults are simplified. Limits come from the simulated plant's control plan, and the size of each effect (how far hardness moves, how many parts crack) is assumed. No metallurgist or quality head has reviewed them.
- Laboratory tests cost a flat 2 points. Their real cost and waiting time are not modelled.
- The model runner makes one request at a time, with no streaming and no cost tracking beyond token counts.

## Layout

```
assay_env/
  plant.py       the seven faults, the leads, the plant's logs, the laboratory, and the known answer
  tools.py       the tools and their definitions
  episode.py     one investigation: brief, calls, limits, report, transcript
  verify.py      the scorer
  agents.py      reference solver, oracle, baselines and cheats
  llm.py         runs a model over an OpenAI-style endpoint
  tasks.py       the task list and its split
  cli.py         brief, run, gate, tasks, model
tests/           156 tests
```

The only change outside this folder is in `twin/sim/sim/fasteners.py`: `simulate()` takes an optional `window` for when the oven heater fails. Left out, it gives the run the twin shows, and a test checks that against the twin's data file.
