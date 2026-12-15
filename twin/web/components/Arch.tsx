"use client";

// The architecture in 3D: plant systems on the left, people on the right, data moving between them.
import * as THREE from "three";
import { useEffect, useMemo, useRef, useState, type ComponentRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { CameraControls, Environment, Html, Lightformer, RoundedBox } from "@react-three/drei";
import { Bloom, EffectComposer, ToneMapping, Vignette } from "@react-three/postprocessing";
import { ToneMappingMode } from "postprocessing";
import { KIND_COLOR, LAYERS, LINKS, NODES, STORY, type ArchLink, type ArchNode, type Kind } from "@/lib/arch";
import { go } from "@/lib/nav";
import { CLOUDS, CNODES, CZ, type CloudId } from "@/lib/cloud";
import CloudScene from "./CloudScene";
import { CloudIcon } from "./CloudIcons";
import Account from "./Account";

const NODE = Object.fromEntries(NODES.map((n) => [n.id, n])) as Record<string, ArchNode>;
const glow = (hex: string, k: number) => new THREE.Color(hex).multiplyScalar(k);
const key = (a: string, b: string) => `${a}>${b}`;
const ZONE_COLOR = ["#38bdf8", "#22d3ee", "#a78bfa", "#f472b6", "#e2e8f0"];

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
  const mat = <meshStandardMaterial color={c} emissive={c} emissiveIntensity={on ? 1.3 : 0.45} metalness={0.4} roughness={0.25} toneMapped={false} />;
  const dim = <meshStandardMaterial color="#1b2532" metalness={0.6} roughness={0.3} />;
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
        <meshStandardMaterial color="#121a24" metalness={0.7} roughness={0.35} />
      </mesh>
      <mesh position={[0, 0.31, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.18, 1.32, 64]} />
        <meshBasicMaterial color={glow(c, on ? 3.2 : faded ? 0.5 : 1.4)} toneMapped={false} />
      </mesh>
      <group scale={faded ? 0.92 : 1}><Glyph n={n} on={on} /></group>
      <Html position={[0, 3.1, 0]} center zIndexRange={[20, 0]} style={{ pointerEvents: "none" }}>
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
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[90, 60]} />
        <meshStandardMaterial color="#0b121a" metalness={0.4} roughness={0.55} />
      </mesh>
      <gridHelper args={[90, 45, "#1b2a3a", "#132030"]} position={[0, 0.01, 0]} />
      {LAYERS.map((L, i) => {
        const c = ZONE_COLOR[i], w = 6.6, d = 19.6;
        return (
          <group key={i} position={[L.x, 0.02, 0.6]}>
            <mesh rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[w, d]} />
              <meshBasicMaterial color={c} transparent opacity={0.05} />
            </mesh>
            {/* the zone's outline, like a box on an architecture slide */}
            {([[0, -d / 2, w, 0.06], [0, d / 2, w, 0.06], [-w / 2, 0, 0.06, d], [w / 2, 0, 0.06, d]] as [number, number, number, number][]).map(([x, z, sx, sz], k) => (
              <mesh key={k} position={[x, 0.01, z]}><boxGeometry args={[sx, 0.02, sz]} /><meshBasicMaterial color={glow(c, 1.6)} toneMapped={false} /></mesh>
            ))}
            <mesh position={[0, 0.015, d / 2 - 0.7]}><boxGeometry args={[w, 0.02, 1.4]} /><meshBasicMaterial color={c} transparent opacity={0.22} /></mesh>
            <Html position={[0, 0.1, d / 2 - 0.7]} center zIndexRange={[5, 0]} style={{ pointerEvents: "none" }}>
              <div className="arch-layer"><b>{L.title}</b><span>{L.note}</span></div>
            </Html>
          </group>
        );
      })}
    </>
  );
}

function Rig({ target, cloud }: { target: ArchNode | null; cloud: boolean }) {
  const ref = useRef<ComponentRef<typeof CameraControls>>(null);
  useEffect(() => {
    const cc = ref.current;
    if (!cc) return;
    const wide = window.innerWidth >= 1000;
    const tall = window.innerWidth / window.innerHeight < 1;
    if (cloud) {
      if (tall) cc.setLookAt(1, 52, CZ + 40, 1, 0, CZ, true);
      else cc.setLookAt(wide ? -5 : 1, 34, CZ + 32, wide ? -5 : 1, 0, CZ - 0.5, true);
    } else if (target) cc.setLookAt(target.x * 0.6 - 4.5, 24, target.z * 0.5 + 28, target.x * 0.6 - (wide ? 4.5 : 0), 0, target.z * 0.5 + 0.5, true);
    else if (tall) cc.setLookAt(0, 52, 44, 0, 0, 1, true);
    else if (wide) cc.setLookAt(-4.5, 30, 36, -4.5, 0, 0.5, true);
    else cc.setLookAt(0, 32, 38, 0, 0, 0.5, true);
  }, [target, cloud]);
  return <CameraControls ref={ref} makeDefault minDistance={8} maxDistance={80} maxPolarAngle={1.4} smoothTime={0.7} />;
}

/* ---------- the page ---------- */

const KIND_LABEL: Record<Kind, string> = { sap: "SAP records", plc: "Machine values (Ignition)", lab: "Lab and file data", model: "Plant model", ai: "AI and checks", people: "People" };

export default function Arch() {
  const [step, setStep] = useState(-1);
  const [playing, setPlaying] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const [labels, setLabels] = useState(false);
  const [section, setSection] = useState<"flow" | "cloud">("flow");
  const [cloud, setCloud] = useState<CloudId>("azure");
  const [cpick, setCpick] = useState<string | null>(null);
  const cnode = cpick ? CNODES.find((n) => n.id === cpick)! : null;

  const [voice, setVoice] = useState(true);
  const canSpeak = typeof window !== "undefined" && "speechSynthesis" in window;
  const said = useRef<string>("");

  // Read the current step (or the clicked block) aloud, and move on when the voice finishes.
  useEffect(() => {
    const st0 = step >= 0 ? STORY[step] : null;
    const n0 = picked ? NODE[picked] : null;
    const c0 = cpick ? CNODES.find((n) => n.id === cpick)! : null;
    const text = c0 ? `${c0.role}: ${c0.services[cloud].name}. ${c0.why}` : n0 ? `${n0.title}. ${n0.what} ${n0.safe}` : st0 ? `Step ${step + 1}. ${st0.title}. ${st0.text}` : "";
    let timer: ReturnType<typeof setTimeout> | undefined;
    const next = () => {
      if (!playing || n0) return;
      timer = setTimeout(() => setStep((s) => { if (s >= STORY.length - 1) { setPlaying(false); return s; } return s + 1; }), 900);
    };
    if (voice && canSpeak && text) {
      if (said.current !== text) {
        said.current = text;
        window.speechSynthesis.cancel();
        const u = new SpeechSynthesisUtterance(text);
        const vs = window.speechSynthesis.getVoices();
        u.voice = vs.find((v) => v.lang === "en-IN") ?? vs.find((v) => v.lang === "en-GB") ?? vs.find((v) => v.lang.startsWith("en")) ?? null;
        u.rate = 1;
        u.onend = next;
        window.speechSynthesis.speak(u);
      }
    } else if (playing && !n0) {
      timer = setTimeout(next, Math.max(5000, text.length * 55));
    }
    return () => { if (timer) clearTimeout(timer); };
  }, [step, picked, playing, voice, canSpeak, cpick, cloud]);
  useEffect(() => () => { if (canSpeak) window.speechSynthesis.cancel(); }, [canSpeak]);
  const toggleVoice = () => { if (voice && canSpeak) window.speechSynthesis.cancel(); said.current = ""; setVoice((v) => !v); };

  const st = step >= 0 ? STORY[step] : null;
  const focus: Focus = picked
    ? { nodes: new Set([picked]), links: new Set(LINKS.filter((l) => l.from === picked || l.to === picked).map((l) => key(l.from, l.to))) }
    : st ? { nodes: new Set(st.nodes), links: new Set(st.links.map(([a, b]) => key(a, b))) } : { nodes: null, links: null };
  const node = picked ? NODE[picked] : null;
  const camTarget = node;

  const start = () => { said.current = ""; setSection("flow"); setCpick(null); setPicked(null); setStep(0); setPlaying(true); };
  const move = (d: number) => { setPicked(null); setPlaying(false); setStep((s) => Math.max(0, Math.min(STORY.length - 1, s + d))); };

  return (
    <main className="relative h-dvh w-full overflow-hidden bg-[#070c12] text-slate-100">
      <div className="absolute inset-0">
        <Canvas dpr={[1, 1.75]} camera={{ position: [-7, 22, 30], fov: 40, near: 0.5, far: 300 }} onPointerMissed={() => { setPicked(null); setCpick(null); }}>
          <color attach="background" args={["#070c12"]} />
          <fog attach="fog" args={["#070c12", 55, 120]} />
          <ambientLight intensity={0.35} />
          <directionalLight position={[10, 20, 12]} intensity={1.2} />
          <Environment resolution={128} frames={1}>
            <Lightformer form="rect" intensity={2.4} position={[0, 14, 0]} target={[0, 0, 0]} scale={[40, 10, 1]} />
            <Lightformer form="rect" intensity={1.2} color="#bfd9ff" position={[-20, 6, 14]} target={[0, 1, 0]} scale={[16, 7, 1]} />
          </Environment>
          <Floor />
          {LINKS.map((l) => <Link key={key(l.from, l.to)} l={l} focus={focus} showLabel={labels} />)}
          {NODES.map((n) => <Node key={n.id} n={n} focus={focus} pick={(id) => { setPlaying(false); setPicked(id); }} picked={picked === n.id} />)}
          <CloudScene cloud={cloud} picked={cpick} pick={(id) => { setPlaying(false); setSection("cloud"); setCpick(id); }} />
          <Rig target={camTarget} cloud={section === "cloud"} />
          <EffectComposer multisampling={4}>
            <Bloom mipmapBlur luminanceThreshold={1} intensity={0.85} radius={0.7} />
            <Vignette eskil={false} offset={0.2} darkness={0.6} />
            <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
          </EffectComposer>
        </Canvas>
      </div>

      <header className="pointer-events-none absolute inset-x-0 top-0 z-30 flex flex-wrap items-start justify-between gap-3 p-3 lg:p-4">
        <div className="pointer-events-auto rounded-lg border border-slate-700 border-l-[3px] border-l-sky-400 bg-slate-950/90 px-3 py-2 backdrop-blur">
          <button type="button" onClick={() => go("home")} className="rounded bg-slate-800 px-2 py-1 text-xs font-semibold text-slate-200 hover:bg-slate-700 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"><span aria-hidden>←</span> All plants</button>
          <h1 className="mt-1.5 text-lg font-semibold leading-tight text-slate-50 lg:text-xl">How plant data reaches the AI</h1>
          <p className="text-xs text-slate-400">Read-only by design: nothing is written to SAP or the PLCs</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <div className="flex rounded-lg bg-slate-900 p-0.5" role="group" aria-label="Section">
              {([["flow", "Data flow"], ["cloud", "Cloud deployment"]] as const).map(([id, label]) => (
                <button key={id} type="button" aria-pressed={section === id} onClick={() => { setSection(id); setCpick(null); setPicked(null); setPlaying(false); setStep(-1); if (canSpeak) window.speechSynthesis.cancel(); }}
                  className={`rounded-md px-2.5 py-1 text-xs font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 ${section === id ? "bg-slate-100 text-slate-950" : "text-slate-300 hover:text-white"}`}>{label}</button>
              ))}
            </div>
            {section === "cloud" && (
              <div className="flex rounded-lg bg-slate-900 p-0.5" role="group" aria-label="Cloud">
                {CLOUDS.map((c) => (
                  <button key={c.id} type="button" aria-pressed={cloud === c.id} onClick={() => setCloud(c.id)}
                    className={`rounded-md px-2.5 py-1 text-xs font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 ${cloud === c.id ? "text-slate-950" : "text-slate-300 hover:text-white"}`} style={cloud === c.id ? { background: c.color } : undefined}>{c.label}</button>
                ))}
              </div>
            )}
          </div>
        </div>
        <div className="pointer-events-auto flex flex-wrap items-center gap-2">
          <Account />
          <button type="button" onClick={start} className="rounded-full bg-sky-400 px-4 py-1.5 text-sm font-semibold text-slate-950 hover:bg-sky-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white">{step >= 0 ? "Replay the story" : "Play the story"}</button>
          {canSpeak && <button type="button" onClick={toggleVoice} aria-pressed={voice} className={`rounded-full border px-3 py-1.5 text-sm font-semibold ${voice ? "border-emerald-400 text-emerald-200" : "border-slate-600 text-slate-300 hover:text-white"}`}>{voice ? "Voice on" : "Voice off"}</button>}
          <button type="button" onClick={() => setLabels((v) => !v)} aria-pressed={labels} className={`rounded-full border px-3 py-1.5 text-sm font-semibold ${labels ? "border-sky-400 text-sky-200" : "border-slate-600 text-slate-300 hover:text-white"}`}>Show what flows</button>
        </div>
      </header>

      <aside className="absolute inset-x-0 bottom-0 z-30 max-h-[46dvh] overflow-y-auto border-t border-slate-700 bg-slate-950/95 px-4 py-3 twin-scroll lg:inset-x-auto lg:bottom-4 lg:left-4 lg:top-auto lg:w-[400px] lg:max-h-[62dvh] lg:rounded-xl lg:border lg:bg-slate-950/88 lg:backdrop-blur">
        {section === "cloud" ? (cnode ? (
          <div>
            <p className="text-xs font-semibold" style={{ color: CLOUDS.find((c) => c.id === cloud)!.color }}>{cnode.role}</p>
            <div className="mt-1 flex items-center gap-2.5"><CloudIcon k={cnode.services[cloud].icon} size={36} /><h2 className="text-lg font-semibold leading-tight text-slate-50">{cnode.services[cloud].name}</h2></div>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">{cnode.why}</p>
            <h3 className="mt-3 text-[13px] font-semibold text-slate-200">In each cloud</h3>
            <ul className="mt-1.5 space-y-1.5 text-sm">
              {CLOUDS.map((c) => (
                <li key={c.id} className="flex items-center gap-2"><CloudIcon k={cnode.services[c.id].icon} size={20} /><span className="w-24 text-xs font-semibold" style={{ color: c.color }}>{c.label}</span><span className="text-slate-300">{cnode.services[c.id].name}</span></li>
              ))}
            </ul>
            <button type="button" onClick={() => setCpick(null)} className="mt-3 text-sm text-sky-300 underline">Back to the deployment</button>
          </div>
        ) : (
          <div>
            <h2 className="text-lg font-semibold text-slate-50">Runs in your own {CLOUDS.find((c) => c.id === cloud)!.label} account</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-relaxed text-slate-300">
              <li>A small connector in the plant reads SAP and Ignition and sends out over a private link. No inbound ports at the plant.</li>
              <li>The solution runs as containers on a private network. Database, storage, model and secrets have no public address.</li>
              <li>Your staff sign in with their existing accounts. Secrets are read by the containers&apos; own identity.</li>
              <li>The language model runs in your account, in a region you choose. Your records are not used to train it.</li>
              <li>The same design runs on Azure, AWS or Google Cloud; switch above to compare.</li>
            </ul>
            <p className="mt-3 text-sm text-slate-400">Click any service for what it does and its equivalent in the other clouds.</p>
          </div>
        )) : node ? (
          <div>
            <p className="text-xs font-semibold" style={{ color: KIND_COLOR[node.kind] }}>{LAYERS[node.layer].title}</p>
            <h2 className="mt-0.5 text-lg font-semibold text-slate-50">{node.title}</h2>
            <p className="mt-1 text-sm text-slate-300">{node.what}</p>
            <h3 className="mt-3 text-[13px] font-semibold text-slate-200">What data</h3>
            <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-slate-300">{node.data.map((d) => <li key={d}>{d}</li>)}</ul>
            <h3 className="mt-3 text-[13px] font-semibold text-slate-200">How we connect</h3>
            <p className="mt-1 text-sm text-slate-300">{node.how}</p>
            <h3 className="mt-3 text-[13px] font-semibold text-slate-200">Safety</h3>
            <p className="mt-1 rounded border border-emerald-700/50 bg-emerald-500/10 px-2.5 py-1.5 text-sm text-emerald-100">{node.safe}</p>
            <button type="button" onClick={() => setPicked(null)} className="mt-3 text-sm text-sky-300 underline">Back to the overview</button>
          </div>
        ) : st ? (
          <div>
            <p className="text-xs font-semibold text-sky-300">Step {step + 1} of {STORY.length}</p>
            <h2 className="mt-0.5 text-lg font-semibold text-slate-50">{st.title}</h2>
            <p className="mt-1 text-sm leading-relaxed text-slate-300">{st.text}</p>
            <div className="mt-3 flex items-center gap-2">
              <button type="button" onClick={() => move(-1)} disabled={step === 0} className="rounded border border-slate-600 px-3 py-1 text-sm text-slate-200 disabled:opacity-40">Previous</button>
              <button type="button" onClick={() => setPlaying((p) => !p)} className="rounded border border-slate-600 px-3 py-1 text-sm text-slate-200">{playing ? "Pause" : "Play"}</button>
              <button type="button" onClick={() => move(1)} disabled={step === STORY.length - 1} className="rounded bg-sky-400 px-3 py-1 text-sm font-semibold text-slate-950 disabled:opacity-40">Next</button>
              <button type="button" onClick={() => { setStep(-1); setPlaying(false); if (canSpeak) window.speechSynthesis.cancel(); }} className="ml-auto text-sm text-slate-400 underline">Overview</button>
            </div>
            <div className="mt-3 flex gap-1" aria-hidden>{STORY.map((_, i) => <span key={i} className={`h-1 flex-1 rounded ${i <= step ? "bg-sky-400" : "bg-slate-700"}`} />)}</div>
          </div>
        ) : (
          <div>
            <h2 className="text-lg font-semibold text-slate-50">From the shop floor to a signed 8D</h2>
            <p className="mt-1 text-sm leading-relaxed text-slate-300">Your systems stay as they are. Read-only connectors bring SAP records and Ignition machine values into one plant model. The AI agent investigates over that model, every claim is checked against a record, and a person approves the result.</p>
            <p className="mt-2 text-sm text-slate-400">Press <b className="text-slate-200">Play the story</b> to follow one complaint end to end, or click any block for what it holds and how it connects.</p>
            <h3 className="mt-3 text-[13px] font-semibold text-slate-200">Colours show the kind of data</h3>
            <ul className="mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1 text-[13px] text-slate-300">
              {(Object.keys(KIND_LABEL) as Kind[]).map((k) => (
                <li key={k} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: KIND_COLOR[k] }} />{KIND_LABEL[k]}</li>
              ))}
            </ul>
            <p className="mt-3 text-xs text-slate-500">Setup target: about four weeks per plant once read-only access is granted. A target, not a guarantee.</p>
          </div>
        )}
      </aside>
    </main>
  );
}
