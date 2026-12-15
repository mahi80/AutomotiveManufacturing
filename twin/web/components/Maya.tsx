"use client";

// Maya: a guide that follows the user's clicks, says what each block means for them, suggests the next step,
// listens (speech to text) and can read her answers aloud.
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type PointerEvent as RPE } from "react";
import { advise, localAnswer, type Action, type Chip, type Ctx } from "@/lib/maya";
import { useTwin } from "@/lib/store";
import { api, plantApi } from "@/lib/live";
import { go } from "@/lib/nav";
import MayaAvatar from "./MayaAvatar";

type Msg = { who: "maya" | "you"; title?: string; text: string; chips?: Chip[] };

// The browser's speech recognition, where it exists (Chrome, Edge, Safari).
type Rec = { lang: string; interimResults: boolean; continuous: boolean; start: () => void; stop: () => void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null; onend: (() => void) | null; onerror: (() => void) | null };
const Recognition = (): (new () => Rec) | null => {
  if (typeof window === "undefined") return null;
  const w = window as unknown as { SpeechRecognition?: new () => Rec; webkitSpeechRecognition?: new () => Rec };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
};

let onTalk: (on: boolean) => void = () => {};
function speak(text: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.onstart = () => onTalk(true);
  u.onend = () => onTalk(false);
  u.onerror = () => onTalk(false);
  const vs = window.speechSynthesis.getVoices();
  u.voice = vs.find((v) => /female|zira|heera|samantha|google uk english female/i.test(v.name) && v.lang.startsWith("en"))
    ?? vs.find((v) => v.lang === "en-IN") ?? vs.find((v) => v.lang.startsWith("en")) ?? null;
  window.speechSynthesis.speak(u);
}

export function runAction(a: Action) {
  const s = useTwin.getState();
  switch (a.kind) {
    case "plant": go(a.plant); break;
    case "home": go("home"); break;
    case "arch":
      if (s.view !== "arch") go("arch");
      if (a.section) setTimeout(() => window.dispatchEvent(new CustomEvent("maya-section", { detail: a.section })), 50);
      break;
    case "mode": s.setMode(a.mode); break;
    case "moment": s.setMoment(a.moment); break;
    case "station": s.select(a.id || null); break;
    case "play":
      if (s.view === "arch") window.dispatchEvent(new CustomEvent("maya-play"));
      else if (s.mode === "agent") s.playAgent();
      break;
    case "ask": break; // handled by the panel
  }
}

export default function Maya({ className = "" }: { className?: string }) {
  const view = useTwin((s) => s.view), plant = useTwin((s) => s.plant), mode = useTwin((s) => s.mode);
  const moment = useTwin((s) => s.moment), selected = useTwin((s) => s.selected), agentStep = useTwin((s) => s.agentStep);
  const arch = useTwin((s) => s.archCtx);
  const ctx: Ctx = useMemo(() => ({ view, plant, mode, moment, selected, agentStep, arch }), [view, plant, mode, moment, selected, agentStep, arch]);
  const tip = useMemo(() => advise(ctx), [ctx]);

  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(false);
  // Drag: Maya can be moved anywhere; the spot is remembered in this browser.
  const [off, setOff] = useState<{ x: number; y: number }>(() => {
    try { const v = JSON.parse(localStorage.getItem("maya-pos") ?? "null"); if (v && typeof v.x === "number") return v; } catch { /* no storage */ }
    return { x: 0, y: 0 };
  });
  const root = useRef<HTMLDivElement>(null);
  const drag = useRef<{ sx: number; sy: number; ox: number; oy: number; moved: boolean } | null>(null);
  const clamp = (o: { x: number; y: number }) => {
    const el = root.current;
    if (!el) return o;
    const r = el.getBoundingClientRect(), bx = r.left - off.x, by = r.top - off.y; // where it sits with no offset
    const x = Math.min(window.innerWidth - 8 - r.width - bx, Math.max(8 - bx, o.x));
    const y = Math.min(window.innerHeight - 8 - r.height - by, Math.max(8 - by, o.y));
    return { x, y };
  };
  const down = (e: RPE) => {
    if ((e.target as HTMLElement).closest("[data-nodrag]")) return;
    drag.current = { sx: e.clientX, sy: e.clientY, ox: off.x, oy: off.y, moved: false };
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  };
  const move = (e: RPE) => {
    const d = drag.current;
    if (!d) return;
    const dx = e.clientX - d.sx, dy = e.clientY - d.sy;
    if (!d.moved && Math.hypot(dx, dy) < 5) return;
    d.moved = true;
    setOff(clamp({ x: d.ox + dx, y: d.oy + dy }));
  };
  const up = () => {
    const d = drag.current;
    drag.current = null;
    if (d?.moved) { try { localStorage.setItem("maya-pos", JSON.stringify(off)); } catch { /* no storage */ } }
    return d?.moved ?? false;
  };
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [voice, setVoice] = useState(false);
  const [listening, setListening] = useState(false);
  const rec = useRef<Rec | null>(null);
  const last = useRef("");
  const end = useRef<HTMLDivElement>(null);
  const canListen = !!Recognition();
  const [talking, setTalking] = useState(false);
  const [moving, setMoving] = useState(false);
  useEffect(() => { onTalk = setTalking; return () => { onTalk = () => {}; }; }, []);

  // A new click or view: Maya adds her advice once; a dot on her button says she has something new.
  useEffect(() => {
    if (last.current === tip.key) return;
    last.current = tip.key;
    setMsgs((m) => [...m.slice(-30), { who: "maya", title: tip.title, text: tip.text, chips: tip.chips }]);
    setUnread(true);
    setMoving(true);
    const t = setTimeout(() => setMoving(false), 1800);
    if (voice && open) speak(`${tip.title}. ${tip.text}`);
    return () => clearTimeout(t);
  }, [tip, voice, open]);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs, busy, open]);

  const ask = async (q: string) => {
    const question = q.trim();
    if (!question || busy) return;
    setOpen(true);
    setMsgs((m) => [...m, { who: "you", text: question }]);
    let answer = localAnswer(question, ctx);
    // in a plant, questions about lots, limits, OEE, complaints and alarms are answered from that plant's database
    if (ctx.view === "plant" && !/save|worth|roi|cost|benefit|secure|safe|setup|cloud|azure|aws|gcp/i.test(question)) {
      setBusy(true);
      try {
        const r = await plantApi.ask(ctx.plant, question);
        if (r.answer) answer = r.answer + (r.sql.length ? `\n\nSource: ${r.sql.join(", ")} · ${r.rows} rows` : "");
      } catch { /* fall through */ }
      setBusy(false);
    }
    if (!answer) {
      setBusy(true);
      try {
        const r = await api.chat(question);
        answer = r.answer;
        if (r.investigation) useTwin.setState({ investigation: r.investigation, mode: "feed", plant: "fasteners", view: "plant" });
      } catch {
        answer = "I can answer questions about this page, its benefits, security, setup time and the clouds. Questions about specific lots and complaints need the live service, which runs on the fastener plant.";
      }
      setBusy(false);
    }
    setMsgs((m) => [...m, { who: "maya", text: answer! }]);
    if (voice) speak(answer!);
  };

  const chip = (c: Chip) => { if (c.action.kind === "ask") ask(c.action.q); else runAction(c.action); };

  const listen = () => {
    const R = Recognition();
    if (!R) return;
    if (listening) { rec.current?.stop(); return; }
    const r = new R();
    r.lang = "en-IN"; r.interimResults = true; r.continuous = false;
    let heard = "";
    r.onresult = (e) => {
      heard = Array.from(e.results).map((x) => x[0].transcript).join(" ");
      setText(heard);
    };
    r.onend = () => { setListening(false); if (heard.trim()) { ask(heard); setText(""); } };
    r.onerror = () => setListening(false);
    rec.current = r;
    setListening(true);
    r.start();
  };

  const live = talking || moving;
  // keep her on screen when she opens, closes or the window changes size
  useLayoutEffect(() => { setOff((o) => clamp(o)); }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const f = () => setOff((o) => clamp(o)); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); });
  const style = { transform: `translate(${off.x}px, ${off.y}px)`, touchAction: "none" as const };
  if (!open) {
    return (
      <div ref={root} style={style} className={`z-40 ${className}`}>
        <button type="button" title="Drag to move" onClick={(e) => { if (e.detail === 0) { setOpen(true); setUnread(false); } }} onPointerDown={down} onPointerMove={move} onPointerUp={() => { if (!up()) { setOpen(true); setUnread(false); } }}
          className="relative flex cursor-grab items-center gap-2 rounded-full border border-slate-200 bg-white py-1 pl-1 pr-4 text-sm font-semibold text-slate-800 shadow-xl hover:border-violet-300 active:cursor-grabbing">
          <MayaAvatar size={52} talking={live} />
          <span className="flex flex-col items-start leading-tight"><span>Ask Maya</span><span className="text-[11px] font-normal text-slate-500">{unread ? "Has a tip for you" : "Your guide"}</span></span>
          {unread && <span aria-hidden className="absolute left-10 top-1 h-3 w-3 rounded-full border-2 border-white bg-fuchsia-500" />}
        </button>
      </div>
    );
  }

  return (
    <section ref={root} style={style} aria-label="Maya, your guide" className={`z-40 flex h-[min(540px,70dvh)] w-[min(400px,calc(100vw-1.5rem))] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white text-slate-800 shadow-2xl ${className}`}>
      <header onPointerDown={down} onPointerMove={move} onPointerUp={up} title="Drag to move" className="flex cursor-grab items-center gap-2.5 border-b border-slate-100 bg-gradient-to-r from-violet-50 to-sky-50 px-3 py-2 active:cursor-grabbing">
        <MayaAvatar size={48} talking={live} />
        <div className="min-w-0 flex-1"><p className="text-sm font-semibold text-slate-900">Maya</p><p className="truncate text-[11px] text-slate-500">Your guide · follows your clicks</p></div>
        <button data-nodrag type="button" onClick={() => { if (voice) window.speechSynthesis?.cancel(); setVoice((v) => !v); }} aria-pressed={voice}
          className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${voice ? "border-emerald-500 bg-emerald-50 text-emerald-700" : "border-slate-300 text-slate-500"}`}>{voice ? "Voice on" : "Voice off"}</button>
        <button data-nodrag type="button" onClick={() => { setOpen(false); window.speechSynthesis?.cancel(); }} aria-label="Close Maya" className="rounded-md px-2 text-lg text-slate-400 hover:text-slate-700">×</button>
      </header>
      <div className="twin-scroll min-h-0 flex-1 space-y-2.5 overflow-y-auto bg-slate-50/60 px-3 py-3 text-sm">
        {msgs.map((m, i) => m.who === "you" ? (
          <p key={i} className="ml-10 rounded-2xl rounded-br-sm bg-sky-600 px-3 py-2 text-white">{m.text}</p>
        ) : (
          <div key={i} className="mr-6 rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-3 py-2 shadow-sm">
            {m.title && <p className="text-[13px] font-semibold text-violet-700">{m.title}</p>}
            <p className="whitespace-pre-line leading-relaxed text-slate-700">{m.text}</p>
            {m.chips && m.chips.length > 0 && i === msgs.length - 1 && (
              <div className="mt-2 flex flex-wrap gap-1.5">{m.chips.map((c) => (
                <button key={c.label} type="button" onClick={() => chip(c)} className="rounded-full border border-violet-200 bg-violet-50 px-2.5 py-1 text-xs font-semibold text-violet-800 hover:bg-violet-100">{c.label}</button>
              ))}</div>
            )}
          </div>
        ))}
        {busy && <p className="mr-6 rounded-2xl bg-white px-3 py-2 text-slate-400 shadow-sm">Checking…</p>}
        <div ref={end} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); ask(text); setText(""); }} className="flex items-center gap-2 border-t border-slate-100 p-2">
        {canListen && (
          <button type="button" onClick={listen} aria-pressed={listening} aria-label={listening ? "Stop listening" : "Speak your question"}
            className={`grid h-9 w-9 flex-none place-items-center rounded-full border ${listening ? "maya-listen border-rose-400 bg-rose-50 text-rose-600" : "border-slate-300 text-slate-600 hover:border-violet-400"}`}>
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
          </button>
        )}
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder={listening ? "Listening…" : "Ask Maya anything"}
          className="min-w-0 flex-1 rounded-full border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:border-violet-400 focus:outline-none" />
        <button type="submit" disabled={busy || !text.trim()} className="rounded-full bg-violet-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">Ask</button>
      </form>
    </section>
  );
}
