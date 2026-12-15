"use client";

// The architecture in 3D: plant systems on the left, people on the right, data moving between them.
import * as THREE from "three";
import { useEffect, useMemo, useRef, useState, type ComponentRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { CameraControls, Environment, Html, Lightformer, RoundedBox } from "@react-three/drei";
import { tint, KIND_COLOR, LAYERS, LINKS, NODES, STORY, type ArchLink, type ArchNode, type Kind } from "@/lib/arch";
import { go } from "@/lib/nav";
import { CLOUDS, type CloudId } from "@/lib/cloud";
import CloudDiagram from "./CloudDiagram";
import InfraTable from "./InfraTable";
import { findItem, pick as cpick, zoneStory } from "@/lib/cloudzones";
import { CloudIcon } from "./CloudIcons";
import Account from "./Account";
import Maya from "./Maya";
import { useTwin } from "@/lib/store";

const NODE = Object.fromEntries(NODES.map((n) => [n.id, n])) as Record<string, ArchNode>;
const glow = tint;
const key = (a: string, b: string) => `${a}>${b}`;
const ZONE_COLOR = ["#0284c7", "#0891b2", "#7c3aed", "#db2777", "#475569"];

interface Focus { nodes: Set<string> | null; links: Set<string> | null }

/* ---------- nodes ---------- */

function Glyph({ n, on }: { n: ArchNode; on: boolean }) {
  const spin = useRef<THREE.Group>(null);
  const pulse = useRef<THREE.Mesh>(null);
  useFrame(({ clock }, dt) => {
    if (spin.current) spin.current.rotation.y += dt * (on ? 0.9 : 0.35);
    if (pulse.current) {
      const t = (clock.elapsedTime * 0.8) % 1;
      pulse.current.scale.setScalar(0.4 + 1.4 * t);
      (pulse.current.material as THREE.MeshBasicMaterial).opacity = 0.7 * (1 - t);
    }
  });
  const c = KIND_COLOR[n.kind];
  const mat = <meshStandardMaterial color={c} emissive={c} emissiveIntensity={on ? 0.35 : 0.08} metalness={0.3} roughness={0.35} />;
  const dim = <meshStandardMaterial color="#94a3b8" metalness={0.6} roughness={0.3} />;
  switch (n.shape) {
    case "db":
      return <group position={[0, 1.4, 0]}>{[0, 0.42, 0.84].map((y) => (
        <mesh key={y} position={[0, y, 0]}><cylinderGeometry args={[0.85, 0.85, 0.3, 40]} />{y === 0.84 ? mat : dim}</mesh>
      ))}{[0.21, 0.63].map((y) => <mesh key={y} position={[0, y, 0]}><torusGeometry args={[0.86, 0.03, 8, 48]} /><meshBasicMaterial color={glow(c, on ? 3 : 1.4)} toneMapped={false} /></mesh>)}</group>;
    case "tower":
      return <group position={[0, 1.2, 0]}>
        <mesh position={[0, 0.3, 0]}><boxGeometry args={[1.1, 0.7, 0.9]} />{dim}</mesh>
        <mesh position={[0, 1.15, 0]}><cylinderGeometry args={[0.04, 0.07, 1.1, 8]} />{mat}</mesh>
        <mesh ref={pulse} position={[0, 1.7, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[0.5, 0.025, 8, 40]} /><meshBasicMaterial color={glow(c, 3)} transparent toneMapped={false} /></mesh>
        <mesh position={[0, 1.72, 0]}><sphereGeometry args={[0.1, 12, 12]} />{mat}</mesh>
      </group>;
    case "screen":
      return <group position={[0, 1.6, 0]}>
        <RoundedBox args={[1.5, 0.95, 0.1]} radius={0.05}>{dim}</RoundedBox>
        <mesh position={[0, 0, 0.06]}><planeGeometry args={[1.35, 0.8]} />{mat}</mesh>
        <mesh position={[0, -0.7, 0]}><boxGeometry args={[0.1, 0.5, 0.1]} />{dim}</mesh>
      </group>;
    case "sheets":
      return <group position={[0, 1.2, 0]}>{[0, 1, 2].map((i) => (
        <mesh key={i} position={[i * 0.12 - 0.12, 0.25 + i * 0.18, i * 0.08]} rotation={[-0.5, 0.2, 0]}><boxGeometry args={[1.0, 0.04, 1.3]} />{i === 2 ? mat : dim}</mesh>
      ))}</group>;
    case "gate":
      return <group position={[0, 1.5, 0]}>
        <group ref={spin}><mesh><cylinderGeometry args={[0.75, 0.75, 0.7, 6]} />{dim}</mesh>
          <mesh><torusGeometry args={[0.78, 0.04, 8, 6]} /><meshBasicMaterial color={glow(c, on ? 3 : 1.5)} toneMapped={false} /></mesh></group>
        {/* the lock: read-only */}
        <mesh position={[0, 0.62, 0]}><torusGeometry args={[0.17, 0.05, 8, 24, Math.PI]} />{mat}</mesh>
        <mesh position={[0, 0.48, 0]}><boxGeometry args={[0.44, 0.3, 0.2]} />{mat}</mesh>
      </group>;
    case "cylinder":
      return <group position={[0, 1.5, 0]}>
        <mesh><cylinderGeometry args={[0.95, 0.95, 1.3, 48]} />{dim}</mesh>
        {[-0.4, 0, 0.4].map((y) => <mesh key={y} position={[0, y, 0]}><torusGeometry args={[0.96, 0.03, 8, 48]} /><meshBasicMaterial color={glow(c, on ? 3 : 1.4)} toneMapped={false} /></mesh>)}
        <mesh position={[0, 0.66, 0]} rotation={[-Math.PI / 2, 0, 0]}><circleGeometry args={[0.95, 48]} />{mat}</mesh>
      </group>;
    case "graph": {
      const pts = [[0, 0.9, 0], [0.8, 0.3, 0.3], [-0.7, 0.4, 0.4], [0.3, -0.5, 0.6], [-0.4, -0.3, -0.7], [0.6, 0.2, -0.7], [-0.1, 0.1, 0]] as [number, number, number][];
      const edges = [[0, 1], [0, 2], [1, 3], [2, 3], [2, 4], [1, 5], [4, 5], [6, 0], [6, 3], [6, 4], [6, 5]];
      return <group position={[0, 1.9, 0]}><group ref={spin}>
        {pts.map((p, i) => <mesh key={i} position={p}><sphereGeometry args={[i === 6 ? 0.2 : 0.13, 16, 16]} />{mat}</mesh>)}
        {edges.map(([a, b], i) => {
          const A = new THREE.Vector3(...pts[a]), B = new THREE.Vector3(...pts[b]);
          const mid = A.clone().add(B).multiplyScalar(0.5), len = A.distanceTo(B);
          const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize());
          return <mesh key={i} position={mid} quaternion={q}><cylinderGeometry args={[0.02, 0.02, len, 6]} /><meshBasicMaterial color={glow(c, on ? 2.4 : 1.2)} toneMapped={false} /></mesh>;
        })}
      </group></group>;
    }
    case "brain":
      return <group position={[0, 1.9, 0]}><group ref={spin}><mesh><torusKnotGeometry args={[0.55, 0.16, 140, 16, 2, 3]} />{mat}</mesh></group></group>;
    case "shield":
      return <group position={[0, 1.8, 0]}><group ref={spin}>
        <mesh><octahedronGeometry args={[0.75, 0]} /><meshStandardMaterial color={c} emissive={c} emissiveIntensity={on ? 0.9 : 0.3} transparent opacity={0.55} metalness={0.3} roughness={0.2} toneMapped={false} /></mesh>
        <mesh><octahedronGeometry args={[0.78, 0]} /><meshBasicMaterial color={glow(c, on ? 3 : 1.5)} wireframe toneMapped={false} /></mesh>
      </group></group>;
    case "plant":
      return <group position={[0, 1.0, 0]}>
        <mesh position={[0, 0.25, 0]}><boxGeometry args={[1.7, 0.5, 1.1]} />{dim}</mesh>
        {[-0.55, 0, 0.55].map((x, i) => <mesh key={x} position={[x, 0.75, 0]}><boxGeometry args={[0.4, 0.5, 0.6]} />{i === 1 ? mat : dim}</mesh>)}
        <mesh position={[0.6, 1.35, -0.2]}><cylinderGeometry args={[0.09, 0.11, 0.8, 10]} />{dim}</mesh>
        <mesh ref={pulse} position={[0, 1.05, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[0.35, 0.02, 8, 30]} /><meshBasicMaterial color={glow("#ef4444", 3)} transparent toneMapped={false} /></mesh>
      </group>;
    case "check":
      return <group position={[0, 1.8, 0]}>
        <mesh rotation={[Math.PI / 2, 0, 0]}><cylinderGeometry args={[0.75, 0.75, 0.14, 40]} />{dim}</mesh>
        <mesh rotation={[0, 0, 0]}><torusGeometry args={[0.76, 0.05, 8, 48]} /><meshBasicMaterial color={glow("#34d399", on ? 3 : 1.6)} toneMapped={false} /></mesh>
        <mesh position={[-0.18, -0.08, 0.09]} rotation={[0, 0, 0.8]}><boxGeometry args={[0.38, 0.1, 0.04]} /><meshBasicMaterial color={glow("#34d399", 2.6)} toneMapped={false} /></mesh>
        <mesh position={[0.14, 0.06, 0.09]} rotation={[0, 0, -0.9]}><boxGeometry args={[0.66, 0.1, 0.04]} /><meshBasicMaterial color={glow("#34d399", 2.6)} toneMapped={false} /></mesh>
      </group>;
    case "bubble":
      return <group position={[0, 1.8, 0]}>
        <RoundedBox args={[1.5, 0.95, 0.4]} radius={0.2}>{dim}</RoundedBox>
        <mesh position={[-0.4, -0.6, 0]} rotation={[0, 0, 0.5]}><coneGeometry args={[0.18, 0.4, 4]} />{dim}</mesh>
        {[-0.38, 0, 0.38].map((x) => <mesh key={x} position={[x, 0, 0.22]}><sphereGeometry args={[0.1, 12, 12]} />{mat}</mesh>)}
      </group>;
  }
}

function Node({ n, focus, pick, picked }: { n: ArchNode; focus: Focus; pick: (id: string) => void; picked: boolean }) {
  const on = picked || (focus.nodes?.has(n.id) ?? false);
  const faded = focus.nodes !== null && !on;
  const c = KIND_COLOR[n.kind];
  return (
    <group position={[n.x, 0, n.z]}
      onClick={(e) => { if (e.delta > 6) return; e.stopPropagation(); pick(n.id); }}
      onPointerOver={() => { document.body.style.cursor = "pointer"; }} onPointerOut={() => { document.body.style.cursor = "auto"; }}>
      <mesh position={[0, 0.15, 0]} receiveShadow>
        <cylinderGeometry args={[1.35, 1.5, 0.3, 48]} />
        <meshStandardMaterial color="#cdd5de" metalness={0.7} roughness={0.35} />
      </mesh>
      <mesh position={[0, 0.31, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.18, 1.32, 64]} />
        <meshBasicMaterial color={glow(c, on ? 3.2 : faded ? 0.5 : 1.4)} toneMapped={false} />
      </mesh>
      <group scale={faded ? 0.92 : 1}><Glyph n={n} on={on} /></group>
      <Html key={`${on}-${faded}`} position={[0, 3.1, 0]} center zIndexRange={[20, 0]} style={{ pointerEvents: "none" }}>
        <div className={`arch-label ${faded ? "opacity-40" : ""}`} style={{ borderColor: on ? c : undefined }}>
          <b>{n.title}</b>
          {!faded && <span>{n.sub}</span>}
        </div>
      </Html>
    </group>
  );
}

/* ---------- links and moving data ---------- */

function curveFor(l: ArchLink) {
  const a = NODE[l.from], b = NODE[l.to];
  const A = new THREE.Vector3(a.x, 1.0, a.z), B = new THREE.Vector3(b.x, 1.0, b.z);
  if (l.dashed) {
    // the optional write-back arcs high over everything, from the engineer back to SAP
    return new THREE.CubicBezierCurve3(A.clone().setY(2.6), new THREE.Vector3(a.x - 6, 7, a.z - 13), new THREE.Vector3(b.x + 6, 7, b.z - 13), B.clone().setY(2.6));
  }
  const mid = A.clone().lerp(B, 0.5).setY(1.0 + 0.25 * A.distanceTo(B) * 0.25);
  return new THREE.QuadraticBezierCurve3(A, mid, B);
}

function Link({ l, focus, showLabel }: { l: ArchLink; focus: Focus; showLabel: boolean }) {
  const curve = useMemo(() => curveFor(l), [l]);
  const tube = useMemo(() => new THREE.TubeGeometry(curve, 64, l.dashed ? 0.03 : 0.05, 8, false), [curve, l.dashed]);
  useEffect(() => () => tube.dispose(), [tube]);
  const on = focus.links?.has(key(l.from, l.to)) ?? false;
  const faded = focus.links !== null && !on;
  const n = l.dashed ? 4 : 7;
  const ref = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const speed = l.kind === "plc" ? 0.32 : 0.2;
  useFrame(({ clock }) => {
    const m = ref.current;
    if (!m) return;
    for (let i = 0; i < n; i++) {
      const t = (clock.elapsedTime * speed * (on ? 1.6 : 1) + i / n) % 1;
      dummy.position.copy(curve.getPointAt(t));
      dummy.scale.setScalar(faded ? 0.0001 : Math.sin(Math.PI * t) * 0.6 + 0.5);
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
    }
    m.instanceMatrix.needsUpdate = true;
  });
  const c = KIND_COLOR[l.kind];
  const mid = useMemo(() => curve.getPointAt(0.5), [curve]);
  return (
    <group>
      <mesh geometry={tube}>
        <meshBasicMaterial color={glow(c, on ? 1.8 : faded ? 0.18 : 0.6)} transparent opacity={l.dashed ? 0.6 : 0.9} toneMapped={false} />
      </mesh>
      <instancedMesh ref={ref} args={[undefined, undefined, n]} frustumCulled={false}>
        <sphereGeometry args={[0.16, 14, 14]} />
        <meshBasicMaterial color={glow(c, on ? 4.2 : 2.6)} toneMapped={false} />
      </instancedMesh>
      {(on || showLabel) && (
        <Html position={[mid.x, mid.y + 0.45, mid.z]} center zIndexRange={[30, 10]} style={{ pointerEvents: "none" }}>
          <div className="arch-flow" style={{ color: c, borderColor: c }}>{l.label}</div>
        </Html>
      )}
    </group>
  );
}

function Floor() {
  return (
    <>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.01, 8]}>
        <planeGeometry args={[140, 110]} />
        <meshStandardMaterial color="#dfe4ea" metalness={0} roughness={0.95} />
      </mesh>
      <gridHelper args={[140, 70, "#c8d0da", "#d4dae2"]} position={[0, 0.0, 8]} />
      {LAYERS.map((L, i) => {
        const c = ZONE_COLOR[i], w = 6.6, d = 19.6;
        return (
          <group key={i} position={[L.x, 0.02, 0.6]}>
            <mesh rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[w, d]} />
              <meshBasicMaterial color={c} transparent opacity={0.08} />
            </mesh>
            {([[0, -d / 2, w, 0.06], [0, d / 2, w, 0.06], [-w / 2, 0, 0.06, d], [w / 2, 0, 0.06, d]] as [number, number, number, number][]).map(([x, z, sx, sz], k) => (
              <mesh key={k} position={[x, 0.01, z]}><boxGeometry args={[sx, 0.02, sz]} /><meshBasicMaterial color={c} /></mesh>
            ))}
            <mesh position={[0, 0.015, d / 2 - 0.7]}><boxGeometry args={[w, 0.02, 1.4]} /><meshBasicMaterial color={c} transparent opacity={0.85} /></mesh>
            <Html position={[0, 0.1, d / 2 - 0.7]} center zIndexRange={[5, 0]} style={{ pointerEvents: "none" }}>
              <div className="arch-layer"><b>{L.title}</b></div>
            </Html>
          </group>
        );
      })}
    </>
  );
}

/** Fit the whole section into the free part of the screen, whatever its size. */
function Rig({ section, panel }: { section: "flow" | "cloud" | "infra"; panel: boolean }) {
  const ref = useRef<ComponentRef<typeof CameraControls>>(null);
  const size = useThree((s) => s.size);
  useEffect(() => {
    const cc = ref.current;
    if (!cc) return;
    const aspect = size.width / Math.max(1, size.height);
    const side = panel && size.width >= 900 ? Math.min(0.45, 440 / size.width) : 0;
    const bottom = panel && size.width < 900 ? 0.42 : 0;
    const tanV = Math.tan((40 * Math.PI) / 360);
    const W = section === "flow" ? 42 : 46, D = section === "flow" ? 24 : 26;
    const el = (52 * Math.PI) / 180;
    const distW = (W / 2) / (tanV * aspect * (1 - side)) + D * 0.35;
    const distD = (D * Math.sin(el) * 0.62) / (tanV * (1 - bottom));
    const dist = Math.min(110, Math.max(distW, distD) * 1.04);
    const tx = -side * dist * tanV * aspect, tz = (section === "flow" ? 0.6 : 0) + bottom * dist * tanV * 0.9;
    cc.setLookAt(tx, dist * Math.sin(el), tz + dist * Math.cos(el), tx, 0, tz, true);
  }, [section, panel, size.width, size.height]);
  return <CameraControls ref={ref} makeDefault minDistance={8} maxDistance={140} maxPolarAngle={1.35} smoothTime={0.8} />;
}

/* ---------- the page ---------- */

const KIND_LABEL: Record<Kind, string> = { sap: "SAP records", plc: "Machine values (Ignition)", lab: "Lab and file data", model: "Plant model", ai: "AI and checks", people: "People" };
const btnSeg = "rounded-md px-2.5 py-1 text-xs font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-500";

export default function Arch() {
  const [section, setSection] = useState<"flow" | "cloud" | "infra">("flow");
  const [cloud, setCloud] = useState<CloudId>("azure");
  const [step, setStep] = useState(-1);
  const [playing, setPlaying] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const [labels, setLabels] = useState(false);
  const [panel, setPanel] = useState(() => typeof window === "undefined" || window.innerWidth >= 1500);
  const [voice, setVoice] = useState(true);
  const canSpeak = typeof window !== "undefined" && "speechSynthesis" in window;
  const said = useRef<string>("");

  const story = useMemo(() => (section === "flow" ? STORY : zoneStory(cloud)), [section, cloud]);
  const st = step >= 0 ? story[step] : null;
  const node = section === "flow" && picked ? NODE[picked] : null;
  const found = section === "cloud" && picked ? findItem(picked) : null;

  const hush = () => { if (canSpeak) window.speechSynthesis.cancel(); said.current = ""; };
  const reset = () => { hush(); setPicked(null); setPlaying(false); setStep(-1); };

  // Read the current step, or the clicked block, aloud; during a tour, move on when the voice finishes.
  useEffect(() => {
    const text = found ? `${cpick(found.item.name, cloud)}. ${found.item.what}`
      : node ? `${node.title}. ${node.what} ${node.safe}`
      : st ? `Step ${step + 1}. ${st.title}. ${st.text}` : "";
    let timer: ReturnType<typeof setTimeout> | undefined;
    const next = () => {
      if (!playing || picked) return;
      timer = setTimeout(() => setStep((s) => { if (s >= story.length - 1) { setPlaying(false); return s; } return s + 1; }), 900);
    };
    if (voice && canSpeak && text) {
      if (said.current !== text) {
        said.current = text;
        window.speechSynthesis.cancel();
        const u = new SpeechSynthesisUtterance(text);
        const vs = window.speechSynthesis.getVoices();
        u.voice = vs.find((v) => v.lang === "en-IN") ?? vs.find((v) => v.lang === "en-GB") ?? vs.find((v) => v.lang.startsWith("en")) ?? null;
        u.onend = next;
        window.speechSynthesis.speak(u);
      }
    } else if (playing && !picked) {
      timer = setTimeout(next, Math.max(5000, text.length * 55));
    }
    return () => { if (timer) clearTimeout(timer); };
  }, [step, picked, playing, voice, canSpeak, cloud, story, st, node, found]);
  useEffect(() => () => { if (canSpeak) window.speechSynthesis.cancel(); }, [canSpeak]);

  // Tell Maya where we are, and let her start the tour or switch tabs.
  useEffect(() => { useTwin.getState().setArchCtx({ section, cloud, picked, step }); }, [section, cloud, picked, step]);
  useEffect(() => {
    const play = () => start();
    const sec = (e: Event) => { const id = (e as CustomEvent).detail as "flow" | "cloud" | "infra"; reset(); setSection(id); };
    window.addEventListener("maya-play", play);
    window.addEventListener("maya-section", sec);
    return () => { window.removeEventListener("maya-play", play); window.removeEventListener("maya-section", sec); };
  });

  const toggleVoice = () => { hush(); setVoice((v) => !v); };
  const start = () => { hush(); setPicked(null); setStep(0); setPlaying(true); };
  const move = (d: number) => { setPicked(null); setPlaying(false); setStep((s) => Math.max(0, Math.min(story.length - 1, s + d))); };
  const pick = (id: string) => { setPlaying(false); setPicked(id); };

  // What is lit: a clicked block with its links, or the current step of the tour.
  let nodes: Set<string> | null = null, links: Set<string> | null = null;
  if (picked && section === "cloud") {
    nodes = found ? new Set([found.zone.id]) : null;
  } else if (picked) {
    const ls = LINKS.filter((l) => l.from === picked || l.to === picked);
    links = new Set(ls.map((l) => key(l.from, l.to)));
    nodes = new Set([picked, ...ls.flatMap((l) => [l.from, l.to])]);
  } else if (st) {
    nodes = new Set(st.nodes);
    links = new Set(st.links.map(([a, b]) => key(a, b)));
  }
  const focus: Focus = { nodes: picked && section === "flow" ? new Set([picked]) : nodes, links };
  const cl = CLOUDS.find((c) => c.id === cloud)!;

  const Controls = ({ compact }: { compact?: boolean }) => (
    <div className={`flex items-center gap-2 ${compact ? "" : "mt-3"}`}>
      <button type="button" onClick={() => move(-1)} disabled={step <= 0} className="rounded border border-slate-300 bg-white px-3 py-1 text-sm text-slate-700 disabled:opacity-40">Previous</button>
      <button type="button" onClick={() => (step < 0 ? start() : setPlaying((p) => !p))} className="rounded border border-slate-300 bg-white px-3 py-1 text-sm text-slate-700">{playing ? "Pause" : "Play"}</button>
      <button type="button" onClick={() => (step < 0 ? setStep(0) : move(1))} disabled={step === story.length - 1} className="rounded bg-sky-600 px-3 py-1 text-sm font-semibold text-white disabled:opacity-40">Next</button>
      {step >= 0 && <button type="button" onClick={reset} className="ml-auto text-sm text-slate-500 underline">Overview</button>}
    </div>
  );

  return (
    <main className="arch-light relative h-dvh w-full overflow-hidden bg-[#e8ecf1] text-slate-800">
      {section === "infra" ? (
        <div className="absolute bottom-2 left-2 right-2 top-[64px]">
          <InfraTable cloud={cloud} />
        </div>
      ) : section === "cloud" ? (
        <div className={`absolute bottom-2 right-2 top-[64px] ${panel ? "left-2 lg:left-[420px]" : "left-2"}`}>
          <CloudDiagram cloud={cloud} zones={nodes} flows={st ? new Set(st.links.map(([a]) => a)) : null} picked={picked} onPick={pick} />
        </div>
      ) : (
      <div className="absolute inset-0">
        <Canvas dpr={[1, 1.75]} camera={{ position: [0, 40, 34], fov: 40, near: 0.5, far: 400 }} onPointerMissed={() => setPicked(null)}>
          <color attach="background" args={["#e8ecf1"]} />
          <fog attach="fog" args={["#e8ecf1", 90, 200]} />
          <ambientLight intensity={0.9} />
          <directionalLight position={[10, 24, 14]} intensity={1.3} />
          <Environment resolution={64} frames={1}>
            <Lightformer form="rect" intensity={2} position={[0, 14, 0]} target={[0, 0, 0]} scale={[40, 10, 1]} />
          </Environment>
          <Floor />
          {LINKS.map((l) => <Link key={key(l.from, l.to)} l={l} focus={focus} showLabel={labels} />)}
          {NODES.map((n) => <Node key={n.id} n={n} focus={focus} pick={pick} picked={picked === n.id} />)}
          <Rig section={section} panel={panel} />
        </Canvas>
      </div>

      )}
      <header className="pointer-events-none absolute inset-x-0 top-0 z-30 flex flex-wrap items-start justify-between gap-2 p-3">
        <div className="pointer-events-auto flex flex-wrap items-center gap-2 rounded-xl border border-slate-300 bg-white/95 px-2.5 py-2 shadow-sm">
          <button type="button" onClick={() => go("home")} className="rounded-md bg-slate-100 px-2 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-200"><span aria-hidden>←</span> All plants</button>
          <h1 className="px-1 text-base font-semibold text-slate-900">Architecture</h1>
          <div className="flex rounded-lg bg-slate-100 p-0.5" role="tablist" aria-label="Architecture views">
            {([["flow", "How data flows"], ["cloud", "Cloud deployment"], ["infra", "Infra requirements"]] as const).map(([id, label]) => (
              <button key={id} type="button" role="tab" aria-selected={section === id} onClick={() => { reset(); setSection(id); }}
                className={`${btnSeg} ${section === id ? "bg-white text-slate-900 shadow" : "text-slate-500 hover:text-slate-800"}`}>{label}</button>
            ))}
          </div>
          {section !== "flow" && (
            <div className="flex rounded-lg bg-slate-100 p-0.5" role="group" aria-label="Cloud">
              {CLOUDS.map((c) => (
                <button key={c.id} type="button" aria-pressed={cloud === c.id} onClick={() => { hush(); setCloud(c.id); }}
                  className={`${btnSeg} ${cloud === c.id ? "text-white" : "text-slate-500 hover:text-slate-800"}`} style={cloud === c.id ? { background: c.color } : undefined}>{c.label}</button>
              ))}
            </div>
          )}
        </div>
        <div className="pointer-events-auto flex flex-wrap items-center gap-2">
          <Account className="!border-slate-300 !bg-white [&_span]:!text-slate-600" />
          {section !== "infra" && <>
          <button type="button" onClick={start} className="rounded-full bg-sky-600 px-4 py-1.5 text-sm font-semibold text-white shadow-sm hover:bg-sky-500">{step >= 0 ? "Replay the tour" : "Play the tour"}</button>
          {canSpeak && <button type="button" onClick={toggleVoice} aria-pressed={voice} className={`rounded-full border px-3 py-1.5 text-sm font-semibold ${voice ? "border-emerald-600 bg-emerald-50 text-emerald-700" : "border-slate-300 bg-white text-slate-500"}`}>{voice ? "Voice on" : "Voice off"}</button>}
          <button type="button" onClick={() => setLabels((v) => !v)} aria-pressed={labels} className={`rounded-full border px-3 py-1.5 text-sm font-semibold ${labels ? "border-sky-600 bg-sky-50 text-sky-700" : "border-slate-300 bg-white text-slate-600"}`}>Label the flows</button>
          <button type="button" onClick={() => setPanel((v) => !v)} aria-expanded={panel} className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-600">{panel ? "Hide guide" : "Show guide"}</button>
          </>}
        </div>
      </header>

      {section === "infra" ? null : panel ? (
        <aside className="twin-scroll absolute inset-x-0 bottom-0 z-30 max-h-[42dvh] overflow-y-auto border-t border-slate-300 bg-white/97 px-4 py-3 shadow-lg lg:inset-x-auto lg:bottom-3 lg:left-3 lg:top-auto lg:max-h-[70dvh] lg:w-[400px] lg:rounded-xl lg:border">
          <button type="button" onClick={() => setPanel(false)} aria-label="Hide guide" className="float-right -mr-1 -mt-1 rounded px-2 text-lg leading-none text-slate-400 hover:text-slate-700">×</button>
          {found ? (
            <div>
              <p className="text-xs font-semibold" style={{ color: found.zone.tone }}>{found.zone.title}</p>
              <div className="mt-1 flex items-center gap-2.5"><CloudIcon k={cpick(found.item.icon, cloud)} size={34} /><h2 className="text-lg font-semibold leading-tight text-slate-900">{cpick(found.item.name, cloud)}</h2></div>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{found.item.what}</p>
              {typeof found.item.name === "object" && (<>
                <h3 className="mt-3 text-[13px] font-semibold text-slate-800">In each cloud</h3>
                <ul className="mt-1.5 space-y-1.5 text-sm">
                  {CLOUDS.map((c) => (
                    <li key={c.id} className="flex items-center gap-2"><CloudIcon k={cpick(found.item.icon, c.id)} size={20} /><span className="w-24 text-xs font-semibold" style={{ color: c.color }}>{c.label}</span><span className="text-slate-700">{cpick(found.item.name, c.id)}</span></li>
                  ))}
                </ul>
              </>)}
              <button type="button" onClick={() => setPicked(null)} className="mt-3 text-sm text-sky-700 underline">Back</button>
            </div>
          ) : node ? (
            <div>
              <p className="text-xs font-semibold" style={{ color: KIND_COLOR[node.kind] }}>{LAYERS[node.layer].title}</p>
              <h2 className="mt-0.5 text-lg font-semibold text-slate-900">{node.title}</h2>
              <p className="mt-1 text-sm text-slate-600">{node.what}</p>
              <h3 className="mt-3 text-[13px] font-semibold text-slate-800">What data</h3>
              <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-slate-600">{node.data.map((d) => <li key={d}>{d}</li>)}</ul>
              <h3 className="mt-3 text-[13px] font-semibold text-slate-800">How we connect</h3>
              <p className="mt-1 text-sm text-slate-600">{node.how}</p>
              <h3 className="mt-3 text-[13px] font-semibold text-slate-800">Safety</h3>
              <p className="mt-1 rounded border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-sm text-emerald-800">{node.safe}</p>
              <button type="button" onClick={() => setPicked(null)} className="mt-3 text-sm text-sky-700 underline">Back</button>
            </div>
          ) : st ? (
            <div>
              <p className="text-xs font-semibold text-sky-700">Step {step + 1} of {story.length}</p>
              <h2 className="mt-0.5 text-lg font-semibold text-slate-900">{st.title}</h2>
              <p className="mt-1 text-sm leading-relaxed text-slate-600">{st.text}</p>
              <Controls />
              <div className="mt-3 flex gap-1" aria-hidden>{story.map((_, i) => <span key={i} className={`h-1 flex-1 rounded ${i <= step ? "bg-sky-600" : "bg-slate-200"}`} />)}</div>
            </div>
          ) : section === "cloud" ? (
            <div>
              <h2 className="text-lg font-semibold text-slate-900">Runs in your own {cl.label} account</h2>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-relaxed text-slate-600">
                <li>A small connector in the plant reads SAP and Ignition and sends out over a private link. No inbound ports at the plant.</li>
                <li>The solution runs as containers on a private network. Database, storage, model and secrets have no public address.</li>
                <li>Staff sign in with their existing accounts. The language model runs in your account; your records are not used to train it.</li>
              </ul>
              <p className="mt-2 text-sm text-slate-500">Press <b className="text-slate-700">Play the tour</b> for a narrated walk-through, or click any service.</p>
              <Controls />
            </div>
          ) : (
            <div>
              <h2 className="text-lg font-semibold text-slate-900">From the shop floor to a signed 8D</h2>
              <p className="mt-1 text-sm leading-relaxed text-slate-600">Your systems stay as they are. Read-only connectors bring SAP records and Ignition machine values into one plant model. The AI investigates over that model, every claim is checked against a record, and a person approves.</p>
              <p className="mt-2 text-sm text-slate-500">Press <b className="text-slate-700">Play the tour</b> to follow one complaint end to end with narration, or click any block.</p>
              <h3 className="mt-3 text-[13px] font-semibold text-slate-800">The moving dots are data; colour shows the kind</h3>
              <ul className="mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1 text-[13px] text-slate-600">
                {(Object.keys(KIND_LABEL) as Kind[]).map((k) => (
                  <li key={k} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: KIND_COLOR[k] }} />{KIND_LABEL[k]}</li>
                ))}
              </ul>
              <Controls />
            </div>
          )}
        </aside>
      ) : st && !picked ? (
        <div className="absolute inset-x-3 bottom-3 z-30 mx-auto max-w-3xl rounded-xl border border-slate-300 bg-white/97 px-4 py-2.5 shadow-lg">
          <p className="text-xs font-semibold text-sky-700">Step {step + 1} of {story.length} · {st.title}</p>
          <p className="mt-0.5 text-sm leading-snug text-slate-700">{st.text}</p>
          <Controls />
        </div>
      ) : null}
      <Maya className={`absolute right-3 ${st && !panel ? "bottom-36" : "bottom-3"}`} />
    </main>
  );
}
