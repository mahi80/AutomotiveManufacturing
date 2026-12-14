# Videos

| Video | For | Length | Scenes |
|---|---|---|---|
| `docs/media/assay-for-pharma.mp4` | Pharma quality heads: the tablet plant, a dissolution failure traced to its cause, which batches to hold | 1 min 21 s | `films/pharma.json` |
| `docs/media/assay-for-auto.mp4` | Automotive component plants: the fastener plant, cracked bolts traced to the oven, the moulding plant | 1 min 31 s | `films/auto.json` |
| Not kept in the repo: render with `FILM=ignition` | Plants that run Ignition: how tags, history and alarms feed the twin, and the oven fault traced through tag history. Simulated plant, illustrative tag names, no brand | 1 min 20 s | `films/ignition.json`; its `tagbox` lists show the Ignition tags beside the twin |
| `docs/media/assay-overview.mp4` | AI labs and investors: the first overview, made before the tablet plant | 1 min 44 s | `record.js` |

A film kept in `films/<name>.json` holds its scenes, captions and spoken lines in one file. Make one with `FILM=<name>` in front of each command below: `FILM=pharma node record.js render`, then `FILM=pharma ./voice.sh`.

## Overview video

The overview video at the top of the repository README is filmed from the running twin, so it can be re-made whenever the twin or the pitch changes.

| File | What it holds |
|---|---|
| `record.js` | The scene list, captions and timings. Films each scene frame by frame and joins them |
| `cards.html` | The text cards (the gap, what labs get, what partners get, how records are shared, protections, closing) |
| `bg-f.jpg`, `bg-m.jpg`, `opencv.jpg` | Stills used behind and inside the cards |
| `narrate.py` | The voice-over script: each spoken line with the second it starts at. Speaks them with Kokoro, a free text-to-speech model |
| `voice.sh` | Levels the voice, makes the smaller picture and joins the two into `docs/media/assay-overview.mp4` |
| `check.py` | Plays each spoken line to a speech-to-text model and prints what it heard next to the script |

## Make it again

```bash
cd twin/web && npm install && npm run build && npm start        # the twin on http://localhost:3000
cd twin/video && npm install playwright && npx playwright install chromium
node record.js stills        # only if the plants' look has changed
node record.js preview       # key frames in preview/, to check before the long render
node record.js render        # one .mp4 per scene in out/, then out/overview.mp4
```

Needs `ffmpeg` on the path. Each scene is its own file, so after changing one caption only that scene has to be filmed again: delete `out/<scene>.mp4` and `out/overview.mp4`, then run `render`.

Settings, as environment variables:

| Variable | Use |
|---|---|
| `TWIN_URL` | Where the twin is running, if not `http://127.0.0.1:3000/` |
| `CHROME` | Path to a Chrome or Chromium to use in place of Playwright's own |
| `SOFTWARE_GL=1` | Render 3D on the CPU, for machines with no graphics card (about one second a frame) |

## The voice

The voice is synthetic. `narrate.py` holds the lines; each one is spoken while its caption or card is on screen and uses the words shown there, cut down where reading them all would take longer than the picture lasts.

```bash
pip install kokoro-onnx soundfile
# kokoro-v1.0.onnx and voices-v1.0.bin from github.com/thewh1teagle/kokoro-onnx/releases (tag model-files-v1.0), saved in this folder
./voice.sh                      # speak, level, join: writes ../../docs/media/assay-overview.mp4
VOICE=am_michael ./voice.sh     # another voice
```

| To change | Do this |
|---|---|
| A spoken line | Edit it in `narrate.py` and run `./voice.sh`. The picture is not filmed again. A line that no longer fits its time is reported as `TOO LONG`: shorten it |
| A caption or a scene length | Change `record.js`, film that scene again, then move the line's start time in `narrate.py` to match |
| To a recorded human voice | Read the lines in `narrate.py` at their start times, save the recording as `narration.wav` in this folder, and run `SKIP_SPEECH=1 ./voice.sh` |

`python3 check.py <model folder>` needs `pip install sherpa-onnx` and a Whisper model from github.com/k2-fsa/sherpa-onnx/releases (tag `asr-models`). It catches a wrong or swallowed word. It cannot judge tone, so a person should still listen before the video is published.

## Publishing

The video is 1280 × 720 at 30 frames a second with a mono voice track. To play inside the README, GitHub needs the file uploaded through its web editor (drag `docs/media/assay-overview.mp4` into the README editor or an issue box, then put the link it returns on its own line in the README), and the file must be under 10 MB on a free plan. `voice.sh` encodes to about 9 MB for that reason.

Everything the video claims about partner terms comes from `docs/PARTNER_PROFILES.md`. If those terms change, change `cards.html` to match.
