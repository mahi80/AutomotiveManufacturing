// Films a video: scenes from the running twin plus text cards. See README.md in this folder.
//   node record.js stills            background stills for the cards
//   node record.js preview [scene]   key frames only, to check before the full render
//   node record.js render [scene]    one .mp4 per scene (skips finished ones), then joins them
// FILM=pharma (or auto) films films/<name>.json in place of the overview, into out/<name>/.
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');
const { spawn, spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const FILM = process.env.FILM || 'overview';
const DIR = __dirname, OUT = path.join(DIR, 'out', FILM === 'overview' ? '' : FILM), PRE = path.join(DIR, 'preview', FILM === 'overview' ? '' : FILM);
const BASE = process.env.TWIN_URL || 'http://127.0.0.1:3000/', FPS = 30;
const state = (fn) => (page) => page.evaluate(fn);
const drift = state(() => window.__twin.getState().setDrift(true));
const TITLE = { mark: 'Assay', sub: 'Verified industrial know-how', what: 'What we have built · What partners get' };

const CSS = `
  nav[aria-label="Views"] { max-width: 74vw !important; }
  #cap { position: fixed; left: 432px; right: 16px; bottom: 18px; z-index: 99998; display: flex; justify-content: center; pointer-events: none; }
  #cap > div { max-width: 552px; background: rgba(6,10,15,.93); border-left: 4px solid #fbbf24; border-radius: 8px; padding: 10px 16px 11px; color: #f8fafc;
    font: 600 24px/1.27 Inter, ui-sans-serif, system-ui, sans-serif; letter-spacing: -.012em; box-shadow: 0 10px 34px rgba(0,0,0,.5); }
  #title { position: fixed; inset: 0; z-index: 99997; pointer-events: none; display: flex; flex-direction: column; justify-content: center; padding-left: 68px; color: #f8fafc;
    font-family: Inter, ui-sans-serif, system-ui, sans-serif; background: linear-gradient(96deg, rgba(8,12,17,.95) 0%, rgba(8,12,17,.78) 36%, rgba(8,12,17,0) 66%); }
  #title .mark { font-size: 84px; font-weight: 800; letter-spacing: -.03em; line-height: 1; }
  #title .bar { width: 76px; height: 6px; border-radius: 3px; background: #fbbf24; margin: 16px 0 18px; }
  #title .sub { font-size: 28px; line-height: 1.22; font-weight: 600; max-width: 420px; }
  #title .what { font-size: 17px; margin-top: 16px; color: #7dd3fc; font-weight: 600; letter-spacing: .02em; }
  #fade { position: fixed; inset: 0; background: #000; z-index: 99999; pointer-events: none; }
  #tags { position: fixed; right: 14px; top: 104px; z-index: 99996; pointer-events: none; background: rgba(6,10,15,.93); border: 1px solid #334155; border-top: 4px solid #38bdf8;
    border-radius: 8px; padding: 9px 13px 10px; color: #e2e8f0; font: 500 13px/1.5 ui-monospace, Menlo, Consolas, monospace; box-shadow: 0 10px 30px rgba(0,0,0,.5); }
  #tags b { display: block; font: 700 13px/1.3 Inter, ui-sans-serif, system-ui, sans-serif; color: #7dd3fc; margin-bottom: 4px; letter-spacing: .02em; }
`;
const HIDE = 'header, aside, nav[aria-label="Views"], .twin-tag, .twin-note { display: none !important; }';

const OVERVIEW = [
  { name: '01-title', kind: 'twin', url: '?fx=high', hide: true, title: true, dur: 4.0, preview: [2.4], actions: [[0, drift]] },
  { name: '02-problem', kind: 'card', scene: 'problem', dur: 6.8, preview: [6.0] },
  { name: '03-plant', kind: 'twin', url: '?fx=high', dur: 9.0, preview: [3.0, 8.0],
    actions: [[0, drift], [4.6, state(() => window.__twin.getState().select('furnace'))]],
    captions: [[0.3, 4.4, 'We built a virtual plant. Every machine writes records, as a real one does.'],
               [4.8, 8.7, 'Production, quality, maintenance and shipping records, lot by lot.']] },
  { name: '04-fault', kind: 'twin', url: '?fx=high&moment=1', dur: 7.6, preview: [2.6, 6.6],
    actions: [[0, drift], [3.9, state(() => window.__twin.getState().select('oven'))]],
    captions: [[0.3, 3.7, 'Then we hide a fault. An oven fails at night and 8 lots wait too long.'],
               [4.1, 7.3, 'Every release test still passes, so the lots ship.']] },
  { name: '05-investigate', kind: 'twin', url: '?fx=high&mode=agent', dur: 13.8, preview: [0.7, 6.2, 13.0],
    speed: (t) => (t >= 1.0 && t < 11.0 ? 2.5 : 1),
    actions: [[1.0, state(() => window.__twin.getState().playAgent())]],
    captions: [[0.3, 4.4, 'An example investigation starts from the customer complaint alone.'],
               [4.6, 10.2, 'It pulls records, rules causes out and finds the fault.'],
               [10.6, 13.6, 'The simulator planted the fault, so it can score any investigation exactly.']] },
  { name: '06-moulding', kind: 'twin', url: '?fx=high&plant=moulding&moment=1', dur: 11.6, preview: [2.6, 6.6, 10.6],
    actions: [[0, drift], [4.3, state(() => window.__twin.getState().select('camera'))], [8.0, state(() => window.__twin.getState().select('press'))]],
    captions: [[0.3, 4.1, 'A second plant: injection moulding. Scrap climbs at the press overnight.'],
               [4.5, 7.8, 'Camera rejects pass the 3% limit, and nobody stops the press.'],
               [8.2, 11.3, 'Pressure had been climbing for 12 hours. The cause: a skipped mould service.']] },
  { name: '07-opencv', kind: 'card', scene: 'opencv', dur: 5.0, preview: [4.2] },
  { name: '08-labs', kind: 'card', scene: 'labs', dur: 7.6, preview: [6.8] },
  { name: '09-partners', kind: 'card', scene: 'partners', dur: 11.4, preview: [10.6] },
  { name: '10-xray', kind: 'card', scene: 'xray', dur: 8.2, preview: [7.4] },
  { name: '11-share', kind: 'card', scene: 'share', dur: 6.4, preview: [5.6] },
  { name: '12-protect', kind: 'card', scene: 'protect', dur: 6.4, preview: [5.6] },
  { name: '13-closing', kind: 'card', scene: 'closing', dur: 6.0, preview: [5.0] },
];

// A film kept as JSON says what happens in the twin with words, so that narrate.py can read the same file for its lines:
// ["drift"], ["select", station], ["mode", view], ["moment", 0 to 2], ["claim", id], ["playAgent"], each after the second it happens at.
const act = (name, arg) => (name === 'drift' ? drift
  : name === 'click' ? (page) => page.locator('button', { hasText: arg }).first().click({ timeout: 8000 }).catch((e) => console.error('  click failed:', arg, String(e.message).slice(0, 80)))
  : name === 'panel' ? state(() => window.__twin.getState().setPanelOpen(true))
  : (page) => page.evaluate(([n, a]) => {
  const twin = window.__twin.getState();
  ({ select: twin.select, mode: twin.setMode, moment: twin.setMoment, claim: twin.setClaim, playAgent: twin.playAgent })[n](a);
}, [name, arg]));
const fromFile = (file) => JSON.parse(fs.readFileSync(file, 'utf8')).scenes.map((sc) => ({
  ...sc,
  actions: (sc.actions || []).map(([at, name, arg]) => [at, act(name, arg)]),
  speed: sc.speed && ((t) => (sc.speed.find(([from, to]) => t >= from && t < to) || [0, 0, 1])[2]),
}));
const SCENES = FILM === 'overview' ? OVERVIEW : fromFile(path.join(DIR, 'films', FILM + '.json'));

function encoder(file) {
  const tmp = file.replace(/\.mp4$/, '.part.mp4');
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-an',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-r', String(FPS), '-movflags', '+faststart', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
  const done = new Promise((res, rej) => ff.on('exit', (code) => { if (code === 0) { fs.renameSync(tmp, file); res(); } else rej(new Error('ffmpeg exited ' + code)); }));
  return { write: (buf) => new Promise((r) => (ff.stdin.write(buf) ? r() : ff.stdin.once('drain', r))), end: () => { ff.stdin.end(); return done; } };
}

const ramp = (t, a, b) => Math.max(0, Math.min(1, (t - a) / 0.25, (b - t) / 0.25));

// Walks one scene in steps of dt seconds. shoot(t) says whether to take this frame; sink gets the JPEG.
async function film(browser, sc, dt, shoot, sink) {
  const twin = sc.kind === 'twin';
  const ctx = await browser.newContext(twin ? { viewport: { width: 1024, height: 576 }, deviceScaleFactor: 1.25 } : { viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.error('  page error:', String(e.message).slice(0, 200)));
  if (twin) {
    await page.clock.install();
    await page.goto(BASE + sc.url, { waitUntil: 'load' });
    await page.waitForSelector('canvas', { timeout: 60000 });
    await page.addStyleTag({ content: CSS + (sc.hide ? HIDE : '') });
    await page.evaluate((withTitle) => {
      const add = (id, html) => { const el = document.createElement('div'); el.id = id; el.innerHTML = html; document.body.appendChild(el); return el; };
      add('cap', '<div></div>').style.opacity = 0;
      if (withTitle) add('title', `<div class="mark">${withTitle.mark}</div><div class="bar"></div><div class="sub">${withTitle.sub}</div><div class="what">${withTitle.what}</div>`);
      add('fade', '');
      window.__overlay = (text, alpha, black) => {
        const cap = document.getElementById('cap');
        if (text) cap.firstChild.textContent = text;
        cap.style.opacity = alpha;
        document.getElementById('fade').style.opacity = black;
      };
    }, sc.title === true ? TITLE : sc.title || null);
    if (sc.tagbox) await page.evaluate((lines) => {
      const el = document.createElement('div'); el.id = 'tags';
      const head = document.createElement('b'); head.textContent = lines[0]; el.appendChild(head);
      for (const l of lines.slice(1)) { const d = document.createElement('div'); d.textContent = l; el.appendChild(d); }
      document.body.appendChild(el);
    }, sc.tagbox);
    await page.waitForTimeout(7000);                                   // real time: shaders compile, the camera settles
    await page.clock.pauseAt((await page.evaluate(() => Date.now())) + 8000);
  } else {
    await page.goto('file://' + path.join(DIR, 'cards.html'), { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
  }
  const fired = new Set();
  const steps = Math.round(sc.dur / dt);
  for (let i = 0; i < steps; i++) {
    const t = i * dt;
    if (twin) {
      for (const [at, run] of sc.actions || []) if (t >= at && !fired.has(at)) { fired.add(at); await run(page); }
      const cap = (sc.captions || []).find(([a, b]) => t >= a && t < b);
      const black = 1 - Math.min(1, t / 0.3, (sc.dur - t) / 0.3);
      await page.evaluate(([text, alpha, k]) => window.__overlay(text, alpha, k), [cap ? cap[2] : '', cap ? ramp(t, cap[0], cap[1]) : 0, black]);
      await page.clock.fastForward(1000 * dt * (sc.speed ? sc.speed(t) : 1));
    } else {
      await page.evaluate(([s, tt, d]) => window.renderCard(s, tt, d), [sc.scene, t, sc.dur]);
    }
    if (shoot(t)) await sink(await page.screenshot({ type: 'jpeg', quality: 92 }), t);
  }
  await ctx.close();
}

(async () => {
  const [mode = 'render', only] = process.argv.slice(2);
  fs.mkdirSync(OUT, { recursive: true }); fs.mkdirSync(PRE, { recursive: true });
  // SOFTWARE_GL=1 draws the 3D scenes on the CPU, for machines with no graphics card.
  const software = process.env.SOFTWARE_GL ? ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] : [];
  const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined, headless: true, args: [...software, '--allow-file-access-from-files'] });
  const todo = SCENES.filter((s) => !only || s.name.includes(only));

  if (mode === 'stills') {
    for (const [file, url] of [['bg-f.jpg', '?fx=high'], ['bg-m.jpg', '?fx=high&plant=moulding'], ['bg-t.jpg', '?fx=high&plant=tablets']].filter(([file]) => !only || file.includes(only))) {
      await film(browser, { kind: 'twin', url, hide: true, dur: 2 }, 1, (t) => t >= 1, (buf) => fs.writeFileSync(path.join(DIR, file), buf));
      console.log('still', file);
    }
  } else if (mode === 'preview') {
    for (const sc of todo) {
      const want = [...sc.preview];
      const dt = sc.kind === 'twin' && !process.env.FINE ? 0.2 : 1 / FPS;
      await film(browser, sc, dt, (t) => want.length > 0 && t + dt / 2 >= want[0], (buf, t) => {
        fs.writeFileSync(path.join(PRE, `${sc.name}-${want.shift().toFixed(1)}.jpg`), buf);
      });
      console.log('preview', sc.name);
    }
  } else {
    for (const sc of todo) {
      const file = path.join(OUT, sc.name + '.mp4');
      if (fs.existsSync(file)) { console.log('have', sc.name); continue; }
      const t0 = Date.now(), enc = encoder(file);
      await film(browser, sc, 1 / FPS, () => true, (buf) => enc.write(buf));
      await enc.end();
      console.log('done', sc.name, Math.round(sc.dur * FPS), 'frames in', Math.round((Date.now() - t0) / 1000), 's');
    }
    if (!only && SCENES.every((s) => fs.existsSync(path.join(OUT, s.name + '.mp4')))) {
      fs.writeFileSync(path.join(OUT, 'list.txt'), SCENES.map((s) => `file '${s.name}.mp4'`).join('\n') + '\n');
      const tmp = path.join(OUT, FILM + '.part.mp4');
      const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(OUT, 'list.txt'), '-c', 'copy', '-movflags', '+faststart', tmp], { stdio: 'inherit' });
      if (r.status === 0) { fs.renameSync(tmp, path.join(OUT, FILM + '.mp4')); console.log('joined', FILM, SCENES.reduce((n, s) => n + s.dur, 0).toFixed(1), 's'); }
      else console.error('join failed');
    }
  }
  await browser.close();
})().catch((e) => { console.error('FAILED', e); process.exit(1); });
