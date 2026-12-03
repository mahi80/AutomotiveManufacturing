# Virtual plant twin

A 3D twin of three simulated plants: two automotive, one pharma. It shows, in a way anyone can follow, what Assay builds for AI labs: a plant that leaves realistic quality records, a hidden fault, and an exact score for whoever investigates it.

Everything here is simulated. No partner data is used.

| Plant | Product | Hidden fault | How it surfaces |
|---|---|---|---|
| Fasteners | M10 bolts, grade 10.9 | The baking oven's heater fails at night and plating keeps running. 8 lots wait more than 4 hours for hydrogen-relief baking | Every release test passes. Customer A finds cracked bolts two days after tightening |
| Moulding | Fuse-box covers, 4-cavity mould | The mould is run about 10,000 shots past its 50,000-shot service. Vents on cavities 3 and 4 block | The camera at the press sees short shots and burn marks rising. The customer finds incomplete clip towers on the underside, where the camera does not look |
| Tablets | Metformin 500 mg film-coated tablets | The granulator's timer card fails and operators time the kneading by hand. 11 batches are kneaded for 338 to 404 seconds against a validated 180 to 240 | Every in-process check passes. Three days later the quality control laboratory reports one batch out of specification: 74% dissolved at 30 minutes against a limit of not less than 80%. By then 4 of the 11 batches are at depots |

The tablet plant's specification and validated ranges are made up for this model. They are not a pharmacopoeial monograph and not any company's process.

## What you can look at

| View | What it shows |
|---|---|
| Live | Machines working, parts moving, a tag on anything abnormal. Tap a machine for its records |
| Yield and scrap | First-pass yield, scrap and cost of poor quality by station. Top defects, and rejects by cavity at the moulding camera |
| FMEA risk | Severity × occurrence × detection for each station. Occurrence moves when the records show the failure happening |
| Deviations and CAPA | The plant's rules checked against the records (control-plan rules, or validated ranges in the tablet plant), then the CAPA record after the complaint or the failed result |
| Warranty trace | A failed lot followed back through every station. The tablet plant calls it Batch trace |
| AI investigation | A replay of an example investigation, scored by the simulator |

Each plant has three moments: a normal shift, the fault at night, and the moment it comes to light. That is a customer rejection in the two automotive plants and a result out of specification in the tablet plant. Machine panels show records, a run chart with its limit, and a camera feed where there is a camera.

The tablet plant's laboratory stands off the line, beside the aisle: samples go to it, batches do not.

## How it fits together

```
twin/sim   Python   plant simulators  ->  records, rule checks, score, camera frames
                    python -m sim.export
                          |
                          v
            web/lib/plants/data/*.json    (every number on screen comes from here)
                          |
                          v
twin/web   Next.js + React Three Fiber    3D scene, panels, charts
```

| Path | What it holds |
|---|---|
| `sim/sim/fasteners.py`, `sim/sim/moulding.py`, `sim/sim/tablets.py` | The three plants: `simulate()` makes the records and the hidden truth, `snapshot()` makes what the twin shows. The fastener and tablet simulators are also what the [environments for agents](../environments/README.md) are built on |
| `sim/sim/core.py` | Clocks, yield maths and `score_run()`, the scorer |
| `sim/sim/vision.py` | OpenCV defect detection on generated images of a bolt and a moulded cover |
| `sim/sim/api.py` | FastAPI service: records, rule checks, scoring, camera stream |
| `sim/sim/export.py` | Writes the snapshots for the web app and checks the story holds together |
| `web/lib/plants/` | Snapshot types, floor layout for each plant, generated data |
| `web/components/` | `Scene.tsx` (3D), `machines/` (placeholder machines, one file a plant), `Hud.tsx` (panels), `Labels.tsx` (tags) |
| `video/` | The overview video: scene script and text cards, filmed from the running twin. It was made before the tablet plant and shows the first two plants. See [video/README.md](video/README.md) |

### Adding a plant

1. Write `sim/sim/<plant>.py` with `simulate()`, `records()`, `rule_breaches()` and `snapshot()`, and add it to `export.py` and `api.py`.
2. Run `python -m sim.export`. It writes `web/lib/plants/data/<plant>.json` and checks the story.
3. In `web/lib/plants/`, add the plant's name to `PlantId` in `types.ts` and its floor positions to `index.ts`. A station without a position stops the app with a clear message.
4. Draw its machines in `web/components/machines/<plant>.tsx` and list them in `Scene.tsx`.

The panels, charts, tags and camera moves need no change: they read the snapshot.

## Run it

Web app (Node 20 or newer):

```bash
cd twin/web
npm install
npm run dev          # http://localhost:3000
```

Simulator (Python 3.12 or newer). The web app runs without it; start it for the live camera feed and the API:

```bash
cd twin/sim
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m sim.export                 # rewrite the snapshots after changing a simulator; also runs the story checks
python -m sim.vision                 # self-test: the detector against 300 generated frames for each part
uvicorn sim.api:app --port 8000
```

To show the OpenCV feed in the camera panels, start the web app with the simulator's address:

```bash
NEXT_PUBLIC_SIM_URL=http://localhost:8000 npm run dev
```

To put it online, deploy `twin/web` to any Next.js host (set the project root to `twin/web`) and the simulator to any Python host. The API allows requests from any origin, which is only suitable for a local demo. Restrict it before hosting.

## Links straight into a view

`/?plant=moulding&moment=1&station=camera`

| Parameter | Values |
|---|---|
| `plant` | `fasteners`, `moulding`, `tablets` |
| `moment` | `0` normal shift, `1` fault at night, `2` customer rejection (tablets: result out of specification) |
| `mode` | `live`, `yield`, `fmea`, `capa`, `warranty`, `agent` |
| `station` | Fasteners: `wire`, `heading`, `rolling`, `furnace`, `plating`, `oven`, `inspect`, `dispatch`. Moulding: `resin`, `dryer`, `press`, `camera`, `assembly`, `inspect`, `dispatch`, `toolroom`. Tablets: `dispensing`, `granulation`, `drying`, `blending`, `compression`, `coating`, `packing`, `qc`, `warehouse` |
| `fx` | `high`, `medium`, `low` (graphics quality; phones default to medium) |
| `drift` | `1` turns on a slow camera orbit, for screen recordings |

For scripted recordings and browser tests the app's state is reachable as `window.__twin`, for example `window.__twin.getState().select("oven")`.

## API

| Call | Returns |
|---|---|
| `GET /plants/{plant}/records` | Everything the plant recorded. The true cause is never included |
| `GET /plants/{plant}/breaches` | Control-plan rules checked against the records |
| `GET /plants/{plant}/twin` | The snapshot the 3D twin displays |
| `POST /plants/{plant}/score` | The score for one investigation |
| `GET /vision/frame.jpg?part=bolt` | One inspected camera frame (`bolt` or `cover`) |
| `GET /vision/stream?part=cover` | The camera feed as MJPEG |
| `WS /events?part=bolt` | One inspection result at a time |

`seed` and `fault` are optional on the plant calls. `fault=none` runs a clean plant. A plant the service does not have answers 404.

```bash
curl -X POST localhost:8000/plants/fasteners/score -H 'Content-Type: application/json' -d '{
  "cause": "bake_delay", "cited": ["oven", "maintenance"],
  "held": ["L-0409", "L-0410", "L-0411", "L-0412", "L-0413", "L-0414", "L-0415"],
  "actions": ["alarm_on_wait"], "pulls": 9, "tests": 1 }'
```

Scoring: root cause 40, evidence 15, containment 20, corrective action 15, efficiency 10. Containment loses 3.5 points for each affected lot left at a customer.

## Real machine models

The machines are placeholders built from simple shapes. To use a real model, put a `.glb` file in `web/public/models` and add a line to `web/lib/models.ts`:

```ts
"moulding/press": { url: "/models/moulding-press.glb", scale: 1, rotationY: 0 },
```

That station then shows the model. Records, tags, beacons and camera moves stay as they are.

## What is real and what is not

| Item | Status |
|---|---|
| Plant data | Simulated with a fixed seed. No partner data |
| AI investigation | A scripted example run, replayed. The scorer is real code, but no AI model has been run against it yet. The fastener and tablet plants are also environments an agent can work in, with more faults and a stricter scorer: see [environments](../environments/README.md) |
| Camera detection | Real OpenCV code on generated images. It gets 300 of 300 test frames right for each part, which says nothing about a real camera in a real plant. The tablet plant has no camera station |
| Costs | Part values, machine-hour rate and the cost of each customer escape are assumptions |
| FMEA | Shows the classic risk number. AIAG-VDA action priority, which many customers now ask for, is not built. The tablet plant shows the same number with a note on [ICH Q9(R1)](https://fda.gov/media/167721/download), the quality risk management guideline, whose 2023 revision asks for less subjective risk scores |
| Rules | The two automotive plants use control-plan rules. The tablet plant checks its batch records against validated ranges and raises a deviation. Its ranges and its specification are made up, as said above. Nothing here is a validated GMP system: there is no audit trail, electronic signature or access control |
| Machines | Placeholder shapes, not vendor models |
| A live plant | Not connected to any real MES, QMS or camera |

## Next steps

1. Replace the placeholder machines with real `.glb` models.
2. Done for the fastener and tablet plants in [environments](../environments/README.md): tools to pull records and order tests, and seven and eight hidden faults drawn by seed. Still to do: the same for the moulding plant, which has one fault at a fixed time, and a first run with a real model.
3. Show more of the tablet plant's faults here. The twin tells one story, kneading beyond the validated time. The environment has seven more, among them a market complaint about capped tablets and a laboratory error.
4. Give the tablet plant a camera station, as the other two plants have.
5. Calibrate the simulators against records from the first partners.
