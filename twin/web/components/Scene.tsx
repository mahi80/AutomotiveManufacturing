"use client";

import * as THREE from "three";
import { Suspense, useEffect, useMemo, useRef, type ComponentRef } from "react";
import type { ReactElement } from "react";
import { Canvas, useFrame, useThree, type ThreeEvent } from "@react-three/fiber";
import { CameraControls, Environment, Lightformer, useGLTF } from "@react-three/drei";
import { Bloom, EffectComposer, N8AO, ToneMapping, Vignette } from "@react-three/postprocessing";
import { ToneMappingMode } from "postprocessing";
import { LEVEL_COLOR, SX, levelFor, type Level, type Plant, type Track, type V3 } from "@/lib/plants";
import { labels } from "@/lib/labels";
import { MODELS, type ModelSlot } from "@/lib/models";
import { useClaim, usePlant, useTwin } from "@/lib/store";
import { FASTENER_MACHINES } from "./machines/fasteners";
import { C, Part, Rod, glow } from "./machines/kit";
import { MOULDING_MACHINES, MouldingPipes } from "./machines/moulding";
import { TABLET_MACHINES } from "./machines/tablets";
import { STEEL_MACHINES } from "./machines/steel";
import { CAR_MACHINES } from "./machines/car";
import { LineMachine } from "./machines/line";

const MACHINES: Partial<Record<string, Record<string, () => ReactElement>>> = { fasteners: FASTENER_MACHINES, moulding: MOULDING_MACHINES, tablets: TABLET_MACHINES, steel: STEEL_MACHINES, car: CAR_MACHINES };

/** The shapes that make up one carrier: a box, a coil lying on its side, or a car body with its cabin. */
function carrierGeoms(plant: Plant): THREE.BufferGeometry[] {
  const [w, h, d] = plant.carrier.size;
  if (plant.carrier.shape === "coil") return [new THREE.CylinderGeometry(w / 2, w / 2, d, 32).rotateX(Math.PI / 2)];
  if (plant.carrier.shape === "car") return [
    new THREE.BoxGeometry(w, h, d).translate(0, h / 2, 0),
    new THREE.BoxGeometry(w * 0.54, h * 0.8, d * 0.88).translate(-w * 0.05, h * 1.4, 0),
  ];
  if (plant.carrier.shape === "tractor") return [
    new THREE.BoxGeometry(w * 0.85, h * 0.7, d * 0.6).translate(w * 0.05, h * 0.75, 0),
    new THREE.BoxGeometry(w * 0.3, h * 1.1, d * 0.66).translate(-w * 0.25, h * 1.45, 0),
    new THREE.CylinderGeometry(h * 0.7, h * 0.7, d, 18).rotateX(Math.PI / 2).translate(-w * 0.27, h * 0.7, 0),
    new THREE.CylinderGeometry(h * 0.4, h * 0.4, d * 0.9, 16).rotateX(Math.PI / 2).translate(w * 0.36, h * 0.4, 0),
  ];
  if (plant.carrier.shape === "backhoe") return [
    new THREE.BoxGeometry(w * 0.85, h * 0.6, d * 0.7).translate(0, h * 0.8, 0),
    new THREE.BoxGeometry(w * 0.3, h * 1.0, d * 0.6).translate(-w * 0.08, h * 1.6, 0),
    new THREE.BoxGeometry(w * 0.16, h * 0.4, d).translate(w * 0.55, h * 0.4, 0),
    new THREE.BoxGeometry(w * 0.08, h * 1.5, w * 0.08).rotateZ(0.9).translate(-w * 0.58, h * 1.3, 0),
    new THREE.CylinderGeometry(h * 0.5, h * 0.5, d, 16).rotateX(Math.PI / 2).translate(-w * 0.25, h * 0.5, 0),
  ];
  return [new THREE.BoxGeometry(w, h, d)];
}

/* ---------- station state shown in the scene ---------- */

function useLevel(plant: Plant, id: string): Level {
  const mode = useTwin((s) => s.mode);
  const moment = useTwin((s) => s.moment);
  const agentStep = useTwin((s) => s.agentStep);
  const claim = useClaim();
  const live = useTwin((s) => s.liveTags);
  return levelFor(plant, id, mode, moment, claim, agentStep, live);
}

function Beacon({ plant, id, p }: { plant: Plant; id: string; p: V3 }) {
  const level = useLevel(plant, id);
  const mat = useRef<THREE.MeshBasicMaterial>(null);
  const light = useRef<THREE.PointLight>(null);
  const base = useMemo(() => new THREE.Color(LEVEL_COLOR[level]), [level]);
  useFrame(({ clock }) => {
    const t = clock.elapsedTime;
    const blink = level === "bad" ? (Math.sin(t * 7) > 0 ? 1 : 0.12) : level === "warn" ? 0.6 + 0.4 * Math.sin(t * 3) : 1;
    mat.current?.color.copy(base).multiplyScalar(level === "none" ? 0.4 : 2.8 * blink);
    if (light.current) light.current.intensity = level === "bad" ? 16 * blink : 0;
  });
  return (
    <group position={p}>
      <Rod r={0.035} h={0.9} p={[0, -0.55, 0]} />
      <mesh>
        <cylinderGeometry args={[0.11, 0.11, 0.26, 16]} />
        <meshBasicMaterial ref={mat} toneMapped={false} />
      </mesh>
      <pointLight ref={light} color="#ff3a2a" distance={9} decay={2} intensity={0} />
    </group>
  );
}

function FloorRing({ plant, id }: { plant: Plant; id: string }) {
  const level = useLevel(plant, id);
  const mode = useTwin((s) => s.mode);
  const ring = useRef<THREE.MeshBasicMaterial>(null);
  const base = useMemo(() => new THREE.Color(LEVEL_COLOR[level]), [level]);
  useFrame(({ clock }) => {
    const pulse = level === "bad" || level === "info" ? 0.72 + 0.28 * Math.sin(clock.elapsedTime * 4) : 1;
    ring.current?.color.copy(base).multiplyScalar(2.0 * pulse);
  });
  const show = mode === "live" ? level === "bad" : level !== "none";
  if (!show) return null;
  return (
    <group position={[0, 0.02, 0]} rotation={[-Math.PI / 2, 0, 0]}>
      <mesh>
        <ringGeometry args={[2.78, 2.98, 72]} />
        <meshBasicMaterial ref={ring} toneMapped={false} />
      </mesh>
      <mesh position={[0, 0, -0.005]}>
        <circleGeometry args={[2.78, 56]} />
        <meshBasicMaterial color={LEVEL_COLOR[level]} transparent opacity={0.1} depthWrite={false} />
      </mesh>
    </group>
  );
}

/* ---------- machines: a real model if one is listed, otherwise the placeholder ---------- */

function Glb({ url, scale = 1, rotationY = 0, y = 0 }: ModelSlot) {
  const { scene } = useGLTF(url);
  const obj = useMemo(() => {
    const copy = scene.clone(true);
    copy.traverse((o) => { o.castShadow = true; o.receiveShadow = true; });
    return copy;
  }, [scene]);
  return <primitive object={obj} scale={scale} rotation={[0, rotationY, 0]} position={[0, y, 0]} />;
}

function StationGroup({ plant, id }: { plant: Plant; id: string }) {
  const spot = plant.spots[id];
  const select = useTwin((st) => st.select);
  const slot = MODELS[`${plant.id}/${id}`];
  const Machine = plant.track.kind === "loop" || plant.id === "car" ? MACHINES[plant.id]?.[id] : undefined;
  const machine = Machine ? <Machine /> : <LineMachine kind={plant.station[id].kind} id={id} />;
  const onClick = (e: ThreeEvent<MouseEvent>) => {
    if (e.delta > 6) return;
    e.stopPropagation();
    select(id);
  };
  return (
    <group position={[spot.x, 0, spot.z]}>
      <group
        onClick={onClick}
        onPointerOver={() => { document.body.style.cursor = "pointer"; }}
        onPointerOut={() => { document.body.style.cursor = "auto"; }}
      >
        {slot ? (
          <Suspense fallback={machine}><Glb {...slot} /></Suspense>
        ) : (
          machine
        )}
      </group>
      <Beacon plant={plant} id={id} p={spot.beacon} />
      <FloorRing plant={plant} id={id} />
    </group>
  );
}

/* ---------- hall, conveyor, parts on the move ---------- */

function Line({ s, p }: { s: V3; p: V3 }) {
  return (
    <mesh position={p}>
      <boxGeometry args={s} />
      <meshStandardMaterial color={C.yellow} roughness={0.6} emissive={C.yellow} emissiveIntensity={0.12} />
    </mesh>
  );
}

function Zone({ cx, cz, w, d }: { cx: number; cz: number; w: number; d: number }) {
  return (
    <>
      <Line s={[w, 0.012, 0.1]} p={[cx, 0.006, cz - d / 2]} />
      <Line s={[w, 0.012, 0.1]} p={[cx, 0.006, cz + d / 2]} />
      <Line s={[0.1, 0.012, d]} p={[cx - w / 2, 0.006, cz]} />
      <Line s={[0.1, 0.012, d]} p={[cx + w / 2, 0.006, cz]} />
    </>
  );
}

function Hall({ track }: { track: Track }) {
  if (track.kind === "snake") {
    const { x0, x1, z0, z1 } = track.bounds, w = x1 - x0;
    const xs = Array.from({ length: 7 }, (_, i) => x0 + (w * (i + 0.5)) / 7);
    return (
      <group>
        <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
          <planeGeometry args={[500, 500]} />
          <meshStandardMaterial color="#9aa3ad" roughness={0.6} metalness={0.15} />
        </mesh>
        <Part s={[w, 4.4, 0.4]} p={[(x0 + x1) / 2, 2.2, z0 - 0.2]} c="#8a939d" m={0.15} r={0.8} />
        <Part s={[0.4, 4.4, z1 - z0]} p={[x1 + 0.2, 2.2, (z0 + z1) / 2]} c="#8a939d" m={0.15} r={0.8} />
        {xs.map((x) => <Part key={x} s={[0.6, 5.4, 0.6]} p={[x, 2.7, z0 + 0.2]} c={C.steelDark} m={0.7} r={0.4} />)}
        {xs.map((x) => (
          <mesh key={`l${x}`} position={[x, 3.7, z0 + 0.03]}>
            <boxGeometry args={[5.2, 0.1, 0.06]} />
            <meshBasicMaterial color={glow("#cfe8ff", 2.4)} toneMapped={false} />
          </mesh>
        ))}
        {track.rows.map((r) => <Line key={`a${r.z}`} s={[Math.abs(r.x1 - r.x0), 0.012, 0.1]} p={[(r.x0 + r.x1) / 2, 0.006, r.z - 3.1]} />)}
        {track.rows.map((r) => <Line key={`b${r.z}`} s={[Math.abs(r.x1 - r.x0), 0.012, 0.1]} p={[(r.x0 + r.x1) / 2, 0.006, r.z + 3.1]} />)}
      </group>
    );
  }
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[400, 400]} />
        <meshStandardMaterial color="#9aa3ad" roughness={0.6} metalness={0.15} />
      </mesh>
      <Line s={[30 * SX, 0.012, 0.12]} p={[0.5 * SX, 0.006, -2.3]} />
      <Line s={[30 * SX, 0.012, 0.12]} p={[0.5 * SX, 0.006, 2.3]} />
      <Part s={[48 * SX, 4.4, 0.4]} p={[3 * SX, 2.2, -11.6]} c="#8a939d" m={0.15} r={0.8} />
      <Part s={[0.4, 4.4, 27]} p={[12.5 * SX + 10.1, 2.2, 1.7]} c="#8a939d" m={0.15} r={0.8} />
      {[-18, -9, 0, 9, 18].map((x) => <Part key={x} s={[0.6, 5.4, 0.6]} p={[x * SX, 2.7, -11.2]} c={C.steelDark} m={0.7} r={0.4} />)}
      {[-13.5, -4.5, 4.5, 13.5].map((x) => x * SX).map((x) => (
        <mesh key={x} position={[x, 3.7, -11.36]}>
          <boxGeometry args={[5.2, 0.1, 0.06]} />
          <meshBasicMaterial color={glow("#cfe8ff", 2.4)} toneMapped={false} />
        </mesh>
      ))}
    </group>
  );
}

function Conveyor({ from }: { from: number }) {
  const arc = useMemo(
    () => Array.from({ length: 12 }, (_, k) => {
      const a = ((k + 0.5) / 12) * Math.PI;
      return { x: 12.5 * SX + 5 * Math.sin(a), z: -5 * Math.cos(a), r: -a };
    }),
    [],
  );
  const len = 25 * SX - from, cx = from / 2; // row 1 starts where this plant's belt starts
  const len2 = 23 * SX, cx2 = SX;
  return (
    <group>
      <Part s={[len, 0.56, 1.0]} p={[cx, 0.4, -5]} c={C.steelDark} m={0.75} r={0.4} radius={0.03} />
      <Part s={[len, 0.1, 1.3]} p={[cx, 0.75, -5]} c={C.belt} m={0.1} r={0.9} radius={0.02} shadow={false} />
      <Part s={[len, 0.07, 0.05]} p={[cx, 0.86, -5.68]} c={C.steel} m={0.9} r={0.25} shadow={false} radius={0.01} />
      <Part s={[len, 0.07, 0.05]} p={[cx, 0.86, -4.32]} c={C.steel} m={0.9} r={0.25} shadow={false} radius={0.01} />
      {arc.map((g, i) => (
        <group key={i} position={[g.x, 0, g.z]} rotation={[0, g.r, 0]}>
          <Part s={[1.44, 0.56, 1.0]} p={[0, 0.4, 0]} c={C.steelDark} m={0.75} r={0.4} radius={0.03} />
          <Part s={[1.44, 0.1, 1.3]} p={[0, 0.75, 0]} c={C.belt} m={0.1} r={0.9} radius={0.02} shadow={false} />
        </group>
      ))}
      <Part s={[len2, 0.56, 1.0]} p={[cx2, 0.4, 5]} c={C.steelDark} m={0.75} r={0.4} radius={0.03} />
      <Part s={[len2, 0.1, 1.3]} p={[cx2, 0.75, 5]} c={C.belt} m={0.1} r={0.9} radius={0.02} shadow={false} />
      <Part s={[len2, 0.07, 0.05]} p={[cx2, 0.86, 5.68]} c={C.steel} m={0.9} r={0.25} shadow={false} radius={0.01} />
      <Part s={[len2, 0.07, 0.05]} p={[cx2, 0.86, 4.32]} c={C.steel} m={0.9} r={0.25} shadow={false} radius={0.01} />
    </group>
  );
}

/** The belt for a snake track: straight rows and half-circle turns. */
function SnakeConveyor({ track }: { track: Track }) {
  const turns = useMemo(() => track.turns.flatMap((t, k) => Array.from({ length: 14 }, (_, i) => {
    const a = ((i + 0.5) / 14) * Math.PI;
    return { k: `${k}-${i}`, x: t.cx + t.side * t.r * Math.sin(a), z: t.cz - t.r * Math.cos(a), r: -t.side * a };
  })), [track]);
  return (
    <group>
      {track.rows.map((r) => {
        const len = Math.abs(r.x1 - r.x0), cx = (r.x0 + r.x1) / 2;
        return (
          <group key={r.z}>
            <Part s={[len, 0.56, 1.0]} p={[cx, 0.4, r.z]} c={C.steelDark} m={0.75} r={0.4} radius={0.03} />
            <Part s={[len, 0.1, 1.3]} p={[cx, 0.75, r.z]} c={C.belt} m={0.1} r={0.9} radius={0.02} shadow={false} />
          </group>
        );
      })}
      {turns.map((g) => (
        <group key={g.k} position={[g.x, 0, g.z]} rotation={[0, g.r, 0]}>
          <Part s={[1.44, 0.56, 1.0]} p={[0, 0.4, 0]} c={C.steelDark} m={0.75} r={0.4} radius={0.03} />
          <Part s={[1.44, 0.1, 1.3]} p={[0, 0.75, 0]} c={C.belt} m={0.1} r={0.9} radius={0.02} shadow={false} />
        </group>
      ))}
    </group>
  );
}

/** Bins of bolts, single covers, or bins of tablets, riding the belt. */
function Carriers({ plant }: { plant: Plant }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const moment = useTwin((s) => s.moment);
  const covers = plant.id === "moulding";
  const { count, y, color, metal, rough } = plant.carrier;
  const geoms = useMemo(() => carrierGeoms(plant), [plant]);
  useEffect(() => () => geoms.forEach((g) => g.dispose()), [geoms]);
  const extra = useRef<(THREE.InstancedMesh | null)[]>([]);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tint = useMemo(() => ({ good: new THREE.Color(color), bad: new THREE.Color("#e5484d") }), [color]);
  const travelled = useRef(0);
  useFrame((_, dt) => {
    const mesh = ref.current;
    if (!mesh) return;
    const span = plant.track.len - plant.beltFrom;
    travelled.current += Math.min(dt, 0.05) * 1.5;
    for (let i = 0; i < count; i++) {
      const d = plant.beltFrom + (((i * span) / count + travelled.current) % span);
      const [x, z, r] = plant.track.at(d);
      const reject = covers && moment === 1 && i % 5 === 0; // during the scrap spike the camera takes these off the belt
      const hidden = (plant.hideAfter !== null && moment === plant.hideAfter.moment && d > plant.hideAfter.d) || (reject && plant.rejectAt !== null && d > plant.rejectAt);
      dummy.position.set(x, y, z);
      dummy.rotation.set(0, r, 0);
      dummy.scale.setScalar(hidden ? 0.0001 : 1);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
      mesh.setColorAt(i, reject ? tint.bad : tint.good);
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    for (const m of extra.current) {
      if (!m) continue;
      m.instanceMatrix.copy(mesh.instanceMatrix);
      m.instanceMatrix.needsUpdate = true;
      for (let i = 0; i < count; i++) m.setColorAt(i, tint.good);
      if (m.instanceColor) m.instanceColor.needsUpdate = true;
    }
  });
  return (
    <>
      {geoms.map((g, k) => (
        <instancedMesh key={k} ref={(el) => { if (k === 0) ref.current = el; else extra.current[k - 1] = el; }} args={[g, undefined, count]} castShadow receiveShadow frustumCulled={false}>
          <meshStandardMaterial color="#ffffff" metalness={metal} roughness={rough} />
        </instancedMesh>
      ))}
    </>
  );
}

/** Lots or scrap bins that the story points at: waiting, suspect or held. */
function Marks({ plant }: { plant: Plant }) {
  const moment = useTwin((s) => s.moment);
  const mode = useTwin((s) => s.mode);
  const agentStep = useTwin((s) => s.agentStep);
  const markGeoms = useMemo(() => carrierGeoms(plant), [plant]);
  const spot = plant.marks[moment], info = plant.data.marks[moment];
  if (!spot || !info) return null;
  const held = moment === 2 && (mode === "capa" || (mode === "agent" && agentStep >= plant.data.agent.steps.length - 1));
  const scrap = plant.id === "moulding" && moment === 1;
  const color = held ? LEVEL_COLOR.info : scrap ? LEVEL_COLOR.bad : LEVEL_COLOR.warn;
  const body = plant.id === "moulding" ? (scrap ? C.red : C.carton) : plant.carrier.color;
  const [w, h, d] = plant.id === "tablets" || plant.carrier.shape ? plant.carrier.size : [0.8, 0.5, 0.62];
  return (
    <group>
      {Array.from({ length: info.count }, (_, i) => (
        <group key={i} position={spot.at(i)}>
          {plant.carrier.shape ? markGeoms.map((g, k) => (
            <mesh key={k} geometry={g} position={[0, plant.carrier.shape === "car" ? -h / 2 : 0, 0]} castShadow receiveShadow>
              <meshStandardMaterial color={body} metalness={0.6} roughness={0.4} emissive={color} emissiveIntensity={0.45} />
            </mesh>
          )) : <mesh castShadow receiveShadow>
            <boxGeometry args={[w, h, d]} />
            <meshStandardMaterial color={body} metalness={plant.id === "moulding" ? 0.15 : 0.5} roughness={0.5} emissive={color} emissiveIntensity={0.45} />
          </mesh>}
          {scrap ? null : (
            <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.015 - h / 2, 0]}>
              <ringGeometry args={[0.58, 0.7, 36]} />
              <meshBasicMaterial color={glow(color, 2.2)} toneMapped={false} />
            </mesh>
          )}
        </group>
      ))}
    </group>
  );
}

function Trace({ plant }: { plant: Plant }) {
  const mode = useTwin((s) => s.mode);
  const claim = useClaim();
  const dot = useRef<THREE.Mesh>(null);
  const tube = useMemo(() => {
    const pts: THREE.Vector3[] = [];
    for (let d = 0; d <= plant.track.len; d += 0.5) { const [x, z] = plant.track.at(d); pts.push(new THREE.Vector3(x, 1.72, z)); }
    return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 360, 0.045, 8, false);
  }, [plant]);
  useEffect(() => () => tube.dispose(), [tube]);
  useFrame(({ clock }) => {
    if (!dot.current) return;
    const [x, z] = plant.track.at((clock.elapsedTime * 9) % plant.track.len);
    dot.current.position.set(x, 1.72, z);
  });
  if (mode !== "warranty" || !claim) return null;
  return (
    <group>
      <mesh geometry={tube}><meshBasicMaterial color={glow("#38bdf8", 1.8)} toneMapped={false} /></mesh>
      <mesh ref={dot}>
        <sphereGeometry args={[0.2, 18, 18]} />
        <meshBasicMaterial color={glow("#e0f2fe", 3.2)} toneMapped={false} />
      </mesh>
    </group>
  );
}

function PlantFloor({ plant }: { plant: Plant }) {
  return (
    <>
      {plant.marks.map((m, i) => (m ? <Zone key={i} {...m.zone} /> : null))}
      {plant.track.kind === "loop" ? <Conveyor from={plant.beltFrom} /> : <SnakeConveyor track={plant.track} />}
      <Carriers plant={plant} />
      <Marks plant={plant} />
      <Trace plant={plant} />
      {plant.id === "moulding" ? <MouldingPipes /> : null}
      {plant.data.stations.map((s) => <StationGroup key={s.id} plant={plant} id={s.id} />)}
    </>
  );
}

/* ---------- light, camera, effects ---------- */

const DAY_BG = new THREE.Color("#b6bec7"), NIGHT_BG = new THREE.Color("#2b323b"), bg = new THREE.Color();
function Mood() {
  const plant = usePlant();
  const night = useTwin((s) => plant.data.moments[s.moment].night);
  const sun = useRef<THREE.DirectionalLight>(null);
  const hemi = useRef<THREE.HemisphereLight>(null);
  const work = useRef<THREE.Group>(null);
  const k = useRef(0);
  useFrame(({ scene }, dt) => {
    k.current += ((night ? 1 : 0) - k.current) * Math.min(1, dt * 2);
    const day = 1 - k.current;
    if (sun.current) sun.current.intensity = 0.75 + 2.4 * day;
    if (hemi.current) hemi.current.intensity = 0.24 + 0.48 * day;
    work.current?.children.forEach((l) => { (l as THREE.PointLight).intensity = 22 * k.current; });
    scene.environmentIntensity = 0.42 + 0.75 * day;
    // grey hall by day, dim at night
    bg.copy(DAY_BG).lerp(NIGHT_BG, k.current);
    if (scene.background instanceof THREE.Color) scene.background.copy(bg);
    if (scene.fog) scene.fog.color.copy(bg);
  });
  return (
    <>
      <hemisphereLight ref={hemi} args={["#e6eefb", "#6b7480", 0.5]} />
      <directionalLight ref={sun} position={[-16, 30, 20]} color="#fff1dc" intensity={2.6} castShadow shadow-mapSize={[2048, 2048]} shadow-bias={-0.0004} shadow-normalBias={0.03}>
        <orthographicCamera attach="shadow-camera" args={[-30, 30, 24, -24, 1, 90]} />
      </directionalLight>
      <group ref={work}>
        {plant.nightLights.map((p) => <pointLight key={p.join()} position={p} color="#bcd7ff" distance={20} decay={2} intensity={0} />)}
      </group>
    </>
  );
}

function orbit(t: V3, dist: number, azDeg: number, elDeg: number): [number, number, number, number, number, number] {
  const az = (azDeg * Math.PI) / 180, el = (elDeg * Math.PI) / 180;
  return [t[0] + dist * Math.cos(el) * Math.sin(az), t[1] + dist * Math.sin(el), t[2] + dist * Math.cos(el) * Math.cos(az), t[0], t[1], t[2]];
}

function Rig() {
  const ref = useRef<ComponentRef<typeof CameraControls>>(null);
  const first = useRef(true);
  const size = useThree((s) => s.size);
  const plant = usePlant();
  const selected = useTwin((s) => s.selected);
  const mode = useTwin((s) => s.mode);
  const moment = useTwin((s) => s.moment);
  const agentStep = useTwin((s) => s.agentStep);
  const drift = useTwin((s) => s.drift);
  const tall = size.width / Math.max(1, size.height) < 1.05;
  const panelOpen = useTwin((s) => s.panelOpen);
  const wide = size.width >= 1000 && panelOpen;

  useEffect(() => {
    const cc = ref.current;
    if (!cc) return;
    const cam = cc.camera as THREE.PerspectiveCamera;
    if (cam.fov !== (tall ? 50 : 38)) {
      cam.fov = tall ? 50 : 38;
      cam.updateProjectionMatrix();
    }
    // Fit the view to the free part of the screen: on wide screens the panel covers the left side.
    const aspect = size.width / Math.max(1, size.height);
    const panel = wide ? Math.min(0.42, 432 / size.width) : 0;
    const tanV = Math.tan(((tall ? 50 : 38) * Math.PI) / 360);
    const fit = (need: number, min: number, max: number) => Math.min(max, Math.max(min, need / (2 * tanV * aspect * (1 - panel))));
    const y = 0.8;
    const lift = 0.05; // the scene sits this share of the view height above the middle: lower on a phone than it used to, to clear the two-row top bar
    const steps = plant.data.agent.steps;
    const station = (id: string) => {
      const s = plant.spots[id];
      const dist = tall ? fit(15, 18, 30) : fit(16, 15, 30);
      return { v: orbit([s.x, y, s.z], dist, tall ? -24 : -26, s.el ?? (tall ? 34 : 28)), dist };
    };
    let view: { v: [number, number, number, number, number, number]; dist: number };
    if (selected && plant.spots[selected]) view = station(selected);
    else if (mode === "agent" && agentStep >= 0 && agentStep < steps.length) view = station(steps[agentStep].station);
    else if (moment === 1 && (mode === "live" || mode === "capa")) {
      const need = plant.nightView.need ?? 15;
      const dist = tall ? fit(need - 1, 17, 30) : fit(need, 14, 30);
      view = { v: orbit(plant.nightView.target, dist, plant.nightView.az, plant.nightView.el ?? (tall ? 36 : 30)), dist };
    } else {
      const o = plant.track.overview, snakeTrack = plant.track.kind === "snake";
      const dist = tall ? fit(o.needTall, 40, snakeTrack ? 130 : 90) : fit(o.need, 40, snakeTrack ? 140 : 110);
      view = { v: tall ? orbit([o.target[0] + 0.5, 0, o.target[2]], dist, -68, 42) : orbit(o.target, dist, -24, snakeTrack ? 44 : 36), dist };
    }
    const animate = !first.current;
    first.current = false;
    cc.setFocalOffset(-(panel / 2) * 2 * view.dist * tanV * aspect, lift * 2 * view.dist * tanV, 0, animate);
    cc.setLookAt(...view.v, animate);
  }, [plant, selected, mode, moment, agentStep, tall, wide, size.width, size.height]);

  useFrame((_, dt) => { if (drift) ref.current?.rotate(dt * 0.028, 0, true); });

  return <CameraControls ref={ref} makeDefault minDistance={7} maxDistance={plant.track.kind === "snake" ? 150 : 95} maxPolarAngle={1.45} smoothTime={0.55} />;
}

function LabelProjector() {
  const v = useMemo(() => new THREE.Vector3(), []);
  useFrame(({ camera, size }) => {
    labels.forEach(({ el, pos }) => {
      v.set(pos[0], pos[1], pos[2]).project(camera);
      const on = v.z > -1 && v.z < 1 && Math.abs(v.x) < 1.2 && Math.abs(v.y) < 1.2;
      el.style.display = on ? "" : "none";
      if (!on) return;
      const x = (v.x * 0.5 + 0.5) * size.width, y = (-v.y * 0.5 + 0.5) * size.height;
      el.style.transform = `translate(-50%, -50%) translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
      el.style.zIndex = String(2000 - Math.round(v.z * 1000));
    });
  });
  return null;
}

function Effects() {
  const fx = useTwin((s) => s.fx);
  if (fx === "low") return null;
  if (fx === "high") {
    return (
      <EffectComposer multisampling={4}>
        <N8AO aoRadius={1.6} intensity={2.4} distanceFalloff={1} halfRes />
        <Bloom mipmapBlur luminanceThreshold={1} intensity={0.7} radius={0.7} />
        <Vignette eskil={false} offset={0.18} darkness={0.55} />
        <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
      </EffectComposer>
    );
  }
  return (
    <EffectComposer multisampling={4}>
      <Bloom mipmapBlur luminanceThreshold={1} intensity={0.7} radius={0.7} />
      <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
    </EffectComposer>
  );
}

export default function Scene() {
  const plant = usePlant();
  return (
    <Canvas
      shadows
      dpr={[1, 1.75]}
      camera={{ position: [-16, 26, 40], fov: 38, near: 0.5, far: 400 }}
      gl={{ antialias: true, powerPreference: "high-performance" }}
    >
      <color attach="background" args={["#b6bec7"]} />
      <fog attach="fog" args={["#b6bec7", 80, 190]} />
      <Mood />
      <Environment resolution={256} frames={1}>
        <Lightformer form="rect" intensity={3.2} position={[0, 14, 0]} target={[0, 0, 0]} scale={[34, 9, 1]} />
        <Lightformer form="rect" intensity={1.8} color="#bfd9ff" position={[-18, 6, 14]} target={[0, 1, 0]} scale={[16, 7, 1]} />
        <Lightformer form="rect" intensity={1.3} color="#ffd9b0" position={[18, 5, -12]} target={[0, 1, 0]} scale={[14, 6, 1]} />
        <Lightformer form="ring" intensity={2.2} position={[0, 9, 16]} target={[0, 1, 0]} scale={3.5} />
      </Environment>
      <Hall track={plant.track} />
      <PlantFloor key={plant.id} plant={plant} />
      <Rig />
      <LabelProjector />
      <Effects />
    </Canvas>
  );
}
