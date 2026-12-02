# Overview video

The overview video at the top of the repository README is filmed from the running twin, so it can be re-made whenever the twin or the pitch changes.

| File | What it holds |
|---|---|
| `record.js` | The scene list, captions and timings. Films each scene frame by frame and joins them |
| `cards.html` | The text cards (the gap, what labs get, what partners get, how records are shared, protections, closing) |
| `bg-f.jpg`, `bg-m.jpg`, `opencv.jpg` | Stills used behind and inside the cards |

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

The video is 1280 × 720 at 30 frames a second with no sound. To play inside the README, GitHub needs the file uploaded through its web editor (drag it into the README or an issue box) and it must be under 10 MB on a free plan, so the published copy is a smaller encode of `out/overview.mp4`:

```bash
ffmpeg -i out/overview.mp4 -c:v libx264 -preset slower -b:v 640k -pass 1 -an -f null /dev/null
ffmpeg -i out/overview.mp4 -c:v libx264 -preset slower -b:v 640k -pass 2 -an -movflags +faststart ../../docs/media/assay-overview.mp4
```

Everything the video claims about partner terms comes from `docs/PARTNER_PROFILES.md`. If those terms change, change `cards.html` to match.
