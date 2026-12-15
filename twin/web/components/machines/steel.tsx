"use client";

// Placeholder machines for the stainless steel plant: melt shop to coil dispatch.
// Row 1 (z = -5) flows +x, row 2 (z = 5) flows -x. A real .glb model listed in lib/models.ts replaces any of them.
import * as THREE from "three";
import { useMemo, useRef, type ReactElement } from "react";
import { useFrame } from "@react-three/fiber";
import { useTwin } from "@/lib/store";
import { C, Cabinet, Cyl, Part, Rod, glow } from "./kit";
import { CameraGantry } from "./fasteners";

const HOT = "#ff7a1a";
const hotMat = (k = 2.2) => new THREE.MeshStandardMaterial({ color: "#3a1606", emissive: glow(HOT, k), emissiveIntensity: 1, roughness: 0.6, toneMapped: false });

/** A steel coil with its axis along z. */
export function Coil({ p, r = 0.45, w = 0.6, hot = false }: { p: [number, number, number]; r?: number; w?: number; hot?: boolean }) {
  return (
    <group position={p}>
      <Cyl rt={r} rb={r} h={w} p={[0, 0, 0]} rot={[Math.PI / 2, 0, 0]} c={hot ? "#5a2a12" : "#c9d1d9"} m={0.95} rough={hot ? 0.5 : 0.18} e={hot ? HOT : undefined} ei={hot ? 1.4 : 0} seg={32} />
      <Cyl rt={r * 0.34} rb={r * 0.34} h={w + 0.02} p={[0, 0, 0]} rot={[Math.PI / 2, 0, 0]} c="#0b0e12" m={0.3} rough={0.8} />
    </group>
  );
}

/** Sparks thrown up from a point, falling back on arcs. */
function Sparks({ p, n = 26, spread = 1.4, up = 3.2 }: { p: [number, number, number]; n?: number; spread?: number; up?: number }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const seeds = useMemo(() => Array.from({ length: n }, (_, i) => ({ a: (i * 2.399) % (Math.PI * 2), s: 0.45 + ((i * 37) % 11) / 11, o: (i * 0.173) % 1 })), [n]);
  useFrame(({ clock }) => {
    const m = ref.current;
    if (!m) return;
    seeds.forEach((sd, i) => {
      const t = (clock.elapsedTime * 0.9 + sd.o) % 1;
      dummy.position.set(p[0] + Math.cos(sd.a) * spread * sd.s * t, p[1] + up * sd.s * t - 4.2 * t * t, p[2] + Math.sin(sd.a) * spread * sd.s * t);
      dummy.scale.setScalar(t > 0.92 ? 0.0001 : 1 - t * 0.7);
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
    });
    m.instanceMatrix.needsUpdate = true;
  });
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, n]} frustumCulled={false}>
      <sphereGeometry args={[0.045, 6, 6]} />
      <meshBasicMaterial color={glow("#ffc46b", 4)} toneMapped={false} />
    </instancedMesh>
  );
}

function Flicker({ p, base = 30, color = "#ff8a30", distance = 9 }: { p: [number, number, number]; base?: number; color?: string; distance?: number }) {
  const light = useRef<THREE.PointLight>(null);
  useFrame(({ clock }) => {
    if (light.current) light.current.intensity = base * (0.75 + 0.25 * Math.sin(clock.elapsedTime * 13) * Math.sin(clock.elapsedTime * 7.3));
  });
  return <pointLight ref={light} position={p} color={color} intensity={base} distance={distance} decay={2} />;
}

function MeltShop() {
  const ladle = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (ladle.current) ladle.current.position.x = 1.1 + 0.5 * Math.sin(clock.elapsedTime * 0.35); });
  const melt = useMemo(() => hotMat(3.2), []);
  return (
    <>
      {/* electric arc furnace */}
      <Part s={[3.0, 0.5, 3.0]} p={[-1.2, 0.25, -1.4]} c={C.steelDark} m={0.7} r={0.45} />
      <Cyl rt={1.25} rb={1.1} h={1.5} p={[-1.2, 1.25, -1.4]} c="#4a5460" m={0.75} rough={0.4} seg={36} />
      <mesh position={[-1.2, 2.0, -1.4]} castShadow>
        <sphereGeometry args={[1.3, 32, 14, 0, Math.PI * 2, 0, Math.PI / 2]} />
        <meshStandardMaterial color="#5e6a77" metalness={0.7} roughness={0.42} />
      </mesh>
      <mesh position={[-1.2, 2.02, -1.4]} rotation={[-Math.PI / 2, 0, 0]} material={melt}><ringGeometry args={[1.12, 1.27, 40]} /></mesh>
      {[0, 1, 2].map((i) => {
        const a = (i / 3) * Math.PI * 2 + 0.4;
        return <Rod key={i} r={0.13} h={2.4} p={[-1.2 + 0.42 * Math.cos(a), 3.6, -1.4 + 0.42 * Math.sin(a)]} c="#2b2f35" m={0.4} rough={0.6} />;
      })}
      <Part s={[0.4, 0.3, 2.6]} p={[-1.2, 4.6, -2.3]} c={C.yellow} m={0.2} r={0.5} />
      <Part s={[0.4, 4.6, 0.4]} p={[-1.2, 2.3, -3.5]} c={C.bodyLight} />
      <Sparks p={[-1.2, 2.3, -1.4]} />
      <Flicker p={[-1.2, 3.0, -0.2]} base={36} />
      {/* ladle on the crane */}
      <Part s={[5.6, 0.32, 0.34]} p={[0.2, 4.7, -0.2]} c={C.yellow} m={0.2} r={0.5} />
      {[-2.5, 2.9].map((x) => <Part key={x} s={[0.3, 4.7, 0.3]} p={[x, 2.35, -0.2]} c={C.bodyLight} />)}
      <group ref={ladle} position={[1.1, 0, -0.2]}>
        <Rod r={0.04} h={1.3} p={[-0.35, 3.95, 0]} c={C.steelDark} />
        <Rod r={0.04} h={1.3} p={[0.35, 3.95, 0]} c={C.steelDark} />
        <Cyl rt={0.72} rb={0.56} h={1.1} p={[0, 2.75, 0]} c="#3c434c" m={0.6} rough={0.55} seg={28} />
        <mesh position={[0, 3.31, 0]} rotation={[-Math.PI / 2, 0, 0]} material={melt}><circleGeometry args={[0.66, 28]} /></mesh>
      </group>
      {/* spectrometer cabin */}
      <Part s={[1.2, 1.6, 1.0]} p={[2.0, 0.8, -2.6]} c={C.body} />
      <mesh position={[2.0, 1.1, -2.09]}><planeGeometry args={[0.8, 0.5]} /><meshStandardMaterial color={C.glass} emissive="#38bdf8" emissiveIntensity={0.4} /></mesh>
      <Cabinet p={[2.3, 0, 1.1]} />
    </>
  );
}

function Caster() {
  const slab = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (slab.current) slab.current.position.x = ((clock.elapsedTime * 0.35) % 1) * 0.6; });
  const segs = useMemo(() => Array.from({ length: 12 }, (_, i) => {
    const a = (i / 11) * (Math.PI / 2);
    return { x: -2.0 + 2.2 * (1 - Math.cos(a)), y: 3.0 - 2.05 * Math.sin(a), r: -a, k: 3.2 - i * 0.16 };
  }), []);
  const mats = useMemo(() => segs.map((s) => hotMat(s.k)), [segs]);
  const flat = useMemo(() => hotMat(1.7), []);
  return (
    <>
      {/* tundish and mould on a tower */}
      <Part s={[1.6, 0.6, 1.3]} p={[-2.0, 3.55, -0.2]} c="#3c434c" m={0.6} r={0.5} />
      <mesh position={[-2.0, 3.86, -0.2]} rotation={[-Math.PI / 2, 0, 0]} material={mats[0]}><planeGeometry args={[1.3, 1.0]} /></mesh>
      {[-1.3, 1.3].map((z) => <Part key={z} s={[0.3, 4.0, 0.3]} p={[-2.5, 2.0, z - 0.2]} c={C.bodyLight} />)}
      {[-1.3, 1.3].map((z) => <Part key={`b${z}`} s={[0.3, 2.6, 0.3]} p={[-0.6, 1.3, z - 0.2]} c={C.bodyLight} />)}
      <Part s={[2.4, 0.22, 2.9]} p={[-1.6, 4.0, -0.2]} c={C.yellow} m={0.2} r={0.5} />
      {/* the strand bends from vertical to horizontal */}
      {segs.map((s, i) => (
        <mesh key={i} position={[s.x, s.y, 0]} rotation={[0, 0, s.r]} material={mats[i]} castShadow>
          <boxGeometry args={[0.32, 0.28, 1.0]} />
        </mesh>
      ))}
      <group ref={slab}>
        <mesh position={[1.25, 0.95, 0]} material={flat} castShadow><boxGeometry args={[2.3, 0.26, 1.0]} /></mesh>
      </group>
      {Array.from({ length: 9 }, (_, i) => <Rod key={i} r={0.1} h={1.4} p={[0.25 + i * 0.32, 0.72, 0]} rot={[Math.PI / 2, 0, 0]} c={C.steelDark} />)}
      <Part s={[3.0, 0.5, 1.6]} p={[1.3, 0.3, 0]} c={C.steelDark} m={0.7} r={0.45} />
      <Flicker p={[0, 1.8, 1.3]} base={18} />
      <Cabinet p={[1.6, 0, -1.9]} />
    </>
  );
}

function HotMill() {
  const rolls = useRef<THREE.Group>(null);
  const coil = useRef<THREE.Group>(null);
  useFrame((_, dt) => {
    rolls.current?.children.forEach((r) => { r.rotation.y += dt * 6; });
    if (coil.current) coil.current.rotation.z -= dt * 2.5;
  });
  const strip = useMemo(() => hotMat(2.0), []);
  return (
    <>
      <mesh position={[-0.9, 0.95, 0]} material={strip}><boxGeometry args={[4.6, 0.06, 0.9]} /></mesh>
      {[-1.9, -0.1].map((x) => (
        <group key={x} position={[x, 0, 0]}>
          <Part s={[0.9, 3.0, 0.45]} p={[0, 1.5, -1.0]} c={C.body} />
          <Part s={[0.9, 3.0, 0.45]} p={[0, 1.5, 1.0]} c={C.body} />
          <Part s={[1.0, 0.5, 2.6]} p={[0, 3.2, 0]} c={C.bodyLight} />
          <Part s={[1.02, 0.08, 2.62]} p={[0, 2.92, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
        </group>
      ))}
      <group ref={rolls}>
        {[-1.9, -0.1].flatMap((x) => [1.27, 0.63].map((y) => (
          <group key={`${x}${y}`} position={[x, y, 0]} rotation={[Math.PI / 2, 0, 0]}>
            <Rod r={y > 1 ? 0.28 : 0.13} h={1.6} p={[0, 0, 0]} c={C.steel} m={0.9} rough={0.2} />
          </group>
        )))}
      </group>
      <group ref={coil} position={[1.6, 1.25, 0]}>
        <Coil p={[0, 0, 0]} r={0.46} w={0.9} hot />
      </group>
      <Part s={[1.2, 0.6, 1.4]} p={[1.6, 0.3, 0]} c={C.steelDark} m={0.7} r={0.45} />
      <Flicker p={[-1.0, 1.6, 1.5]} base={14} />
      <Cabinet p={[0.8, 0, -2.0]} />
    </>
  );
}

function Hapl() {
  const inner = useMemo(() => hotMat(1.6), []);
  return (
    <>
      <Part s={[3.4, 0.5, 2.5]} p={[-0.6, 2.3, 0]} c={C.bodyLight} />
      <Part s={[3.4, 1.85, 0.4]} p={[-0.6, 0.93, -1.05]} />
      <Part s={[3.4, 1.85, 0.4]} p={[-0.6, 0.93, 1.05]} />
      <mesh position={[-0.6, 1.45, 0]} material={inner}><boxGeometry args={[3.3, 1.0, 1.65]} /></mesh>
      <Part s={[3.44, 0.1, 2.54]} p={[-0.6, 2.02, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      <Rod r={0.22} h={2.0} p={[-1.6, 3.4, -0.5]} c={C.steelDark} />
      {/* pickling tanks */}
      {[-1.6, 0, 1.6].map((x) => (
        <group key={x} position={[x, 0, -2.55]}>
          <Part s={[1.4, 0.9, 1.3]} p={[0, 0.45, 0]} c="#2c5e55" m={0.2} r={0.5} />
          <mesh position={[0, 0.91, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[1.22, 1.12]} />
            <meshStandardMaterial color="#59d1a8" emissive="#2fbf8f" emissiveIntensity={0.6} roughness={0.1} metalness={0.2} transparent opacity={0.85} />
          </mesh>
          <Rod r={0.08} h={1.4} p={[0.5, 1.6, -0.45]} c={C.steelDark} />
        </group>
      ))}
      <Part s={[4.8, 0.14, 0.14]} p={[0, 2.35, -3.0]} c={C.steelDark} />
      <Cabinet p={[1.9, 0, 1.6]} />
    </>
  );
}

function ColdMill() {
  const un = useRef<THREE.Group>(null), re = useRef<THREE.Group>(null), cl = useRef<THREE.Group>(null);
  useFrame((_, dt) => {
    if (un.current) un.current.rotation.z += dt * 1.6;
    if (re.current) re.current.rotation.z += dt * 1.6;
    cl.current?.children.forEach((r, i) => { r.rotation.y += dt * (i % 2 ? 9 : -9); });
  });
  return (
    <>
      <mesh position={[0, 1.22, 0]}>
        <boxGeometry args={[3.8, 0.03, 0.72]} />
        <meshStandardMaterial color="#dfe6ec" metalness={1} roughness={0.08} />
      </mesh>
      <group ref={un} position={[1.95, 1.22, 0]}><Coil p={[0, 0, 0]} r={0.48} w={0.75} /></group>
      <group ref={re} position={[-1.95, 1.22, 0]}><Coil p={[0, 0, 0]} r={0.4} w={0.75} /></group>
      <Part s={[1.2, 0.7, 1.2]} p={[1.95, 0.35, 0]} c={C.steelDark} m={0.7} r={0.45} />
      <Part s={[1.2, 0.7, 1.2]} p={[-1.95, 0.35, 0]} c={C.steelDark} m={0.7} r={0.45} />
      {/* 20-high cluster mill housing */}
      <Part s={[1.3, 3.3, 0.5]} p={[0, 1.65, -0.95]} c={C.body} />
      <Part s={[1.3, 3.3, 0.5]} p={[0, 1.65, 0.95]} c={C.body} />
      <Part s={[1.4, 0.55, 2.5]} p={[0, 3.55, 0]} c={C.bodyLight} />
      <Part s={[1.42, 0.08, 2.52]} p={[0, 3.25, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      <group ref={cl}>
        {[[-0.32, 1.55], [0, 1.6], [0.32, 1.55], [-0.2, 1.38], [0.2, 1.38], [0, 1.3], [-0.32, 0.89], [0, 0.84], [0.32, 0.89], [-0.2, 1.06], [0.2, 1.06], [0, 1.14]].map(([x, y]) => (
          <group key={`${x}${y}`} position={[x, y, 0.72]} rotation={[Math.PI / 2, 0, 0]}>
            <Rod r={0.085} h={0.12} p={[0, 0, 0]} c={C.steel} m={0.95} rough={0.15} />
          </group>
        ))}
      </group>
      <Cabinet p={[-0.6, 0, -2.0]} />
    </>
  );
}

/** Cold annealing furnace: five zones; zone 3's burner trips on the night of the fault. */
function AnnealLine() {
  const moment = useTwin((s) => s.moment);
  const plant = useTwin((s) => s.plant);
  const fault = plant === "steel" && moment === 1;
  const mats = useMemo(() => [0, 1, 2, 3, 4].map(() => hotMat(2)), []);
  const beacons = useRef<THREE.Mesh[]>([]);
  const k = useRef([1, 1, 1, 1, 1]);
  useFrame(({ clock }, dt) => {
    mats.forEach((m, i) => {
      const target = fault && i === 2 ? 0.1 : 1;
      k.current[i] += (target - k.current[i]) * Math.min(1, dt * 2);
      (m.emissive as THREE.Color).copy(glow(HOT, 0.25 + 1.9 * k.current[i]));
    });
    beacons.current.forEach((b, i) => {
      const mat = b.material as THREE.MeshBasicMaterial;
      const off = fault && i === 2;
      mat.color.copy(off ? glow("#ef4444", Math.sin(clock.elapsedTime * 6) > 0 ? 3 : 0.4) : glow("#ffb347", 2.4));
    });
  });
  const zx = [-2.2, -1.1, 0, 1.1, 2.2];
  return (
    <>
      <mesh position={[0, 1.3, 0]}>
        <boxGeometry args={[6.2, 0.03, 0.7]} />
        <meshStandardMaterial color="#dfe6ec" metalness={1} roughness={0.1} />
      </mesh>
      {zx.map((x, i) => (
        <group key={x} position={[x, 0, 0]}>
          <mesh position={[0, 1.3, 0]} material={mats[i]}><boxGeometry args={[1.04, 1.0, 1.45]} /></mesh>
          <Part s={[1.08, 2.0, 0.34]} p={[0, 1.0, -0.92]} c={C.body} />
          <Part s={[1.08, 2.0, 0.34]} p={[0, 1.0, 0.92]} c={C.body} />
          <Part s={[1.08, 0.42, 2.18]} p={[0, 2.2, 0]} c={C.bodyLight} />
          <Rod r={0.1} h={0.7} p={[0, 2.75, 0.55]} c={C.steelDark} />
          <mesh ref={(el) => { if (el) beacons.current[i] = el; }} position={[0, 3.15, 0.55]}>
            <sphereGeometry args={[0.13, 14, 14]} />
            <meshBasicMaterial color={glow("#ffb347", 2.4)} toneMapped={false} />
          </mesh>
        </group>
      ))}
      <Part s={[6.24, 0.1, 2.22]} p={[0, 1.99, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      <Rod r={0.26} h={3.0} p={[-2.9, 3.4, -0.7]} c={C.steelDark} />
      <Cabinet p={[2.5, 0, 2.0]} />
      <pointLight position={[0, 1.4, 1.8]} color="#ff9a40" intensity={fault ? 10 : 22} distance={8} decay={2} />
    </>
  );
}

function Lab() {
  const head = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (head.current) head.current.position.y = 1.55 + 0.2 * Math.sin(clock.elapsedTime * 0.8); });
  return (
    <>
      <CameraGantry />
      <Part s={[3.0, 2.2, 2.0]} p={[0, 1.1, -2.9]} c={C.body} />
      <Part s={[3.04, 0.12, 2.04]} p={[0, 2.26, -2.9]} c="#2f79b3" m={0.4} r={0.4} shadow={false} />
      <mesh position={[0, 1.3, -1.89]}>
        <planeGeometry args={[2.2, 1.1]} />
        <meshStandardMaterial color={C.glass} roughness={0.05} metalness={0.6} emissive="#38bdf8" emissiveIntensity={0.3} side={THREE.DoubleSide} transparent opacity={0.7} />
      </mesh>
      {/* tensile tester inside the lab */}
      <Rod r={0.06} h={1.6} p={[-0.3, 1.2, -2.6]} c={C.steel} />
      <Rod r={0.06} h={1.6} p={[0.3, 1.2, -2.6]} c={C.steel} />
      <group ref={head} position={[0, 1.55, -2.6]}><Part s={[0.8, 0.14, 0.22]} p={[0, 0, 0]} c={C.yellow} m={0.2} r={0.5} /></group>
    </>
  );
}

function CoilYard() {
  const hook = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (hook.current) hook.current.position.x = -0.4 + 1.6 * Math.sin(clock.elapsedTime * 0.3); });
  return (
    <>
      {[[-1.9, 1.9], [-0.8, 1.9], [0.3, 1.9], [-1.35, 2.95], [-0.25, 2.95], [0.85, 2.95]].map(([x, z]) => (
        <group key={`${x}${z}`}>
          <Part s={[0.9, 0.22, 0.7]} p={[x, 0.11, z]} c={C.wood} m={0.05} r={0.85} radius={0.02} />
          <Coil p={[x, 0.66, z]} r={0.44} w={0.62} />
        </group>
      ))}
      {/* gantry crane over the yard */}
      {[-2.8, 2.2].map((x) => <Part key={x} s={[0.25, 4.0, 0.25]} p={[x, 2.0, 2.4]} c={C.yellow} m={0.2} r={0.5} />)}
      <Part s={[5.3, 0.3, 0.3]} p={[-0.3, 4.0, 2.4]} c={C.yellow} m={0.2} r={0.5} />
      <group ref={hook} position={[0, 0, 2.4]}>
        <Rod r={0.03} h={1.6} p={[0, 3.1, 0]} c={C.steelDark} />
        <Part s={[0.5, 0.18, 0.3]} p={[0, 2.25, 0]} c={C.steelDark} />
      </group>
      {/* flatbed trailer with two coils */}
      <group position={[-3.3, 0, 4.4]}>
        <Part s={[2.0, 0.25, 4.4]} p={[0, 0.95, -0.6]} c="#59636e" m={0.5} r={0.4} />
        <Part s={[2.1, 1.6, 1.4]} p={[0, 1.4, 2.4]} c="#2f79b3" m={0.5} r={0.35} radius={0.12} />
        <Coil p={[0, 1.52, -1.6]} r={0.44} w={0.62} />
        <Coil p={[0, 1.52, 0.0]} r={0.44} w={0.62} />
        {([[-1, -2.3], [1, -2.3], [-1, 0.1], [1, 0.1], [-1, 2.4], [1, 2.4]] as [number, number][]).map(([sx, z]) => (
          <Rod key={`${sx}${z}`} r={0.46} h={0.3} p={[sx * 1.0, 0.46, z]} rot={[0, 0, Math.PI / 2]} c="#0d1116" m={0.2} rough={0.8} />
        ))}
      </group>
    </>
  );
}

export const STEEL_MACHINES: Record<string, () => ReactElement> = {
  melt: MeltShop, caster: Caster, hotmill: HotMill, hapl: Hapl, crm: ColdMill, cal: AnnealLine, inspect: Lab, dispatch: CoilYard,
};
