"use client";

// Placeholder machines for the plants built on the shared line engine (car, tractor, backhoe loader).
// Each station names a kind; one component draws each kind. Everything stays inside about 6 × 5 m so
// the 8.5 m spacing leaves room for labels. The fault station's lamp blinks red at the hidden-fault moment.
import * as THREE from "three";
import { useRef, type ReactElement } from "react";
import { useFrame } from "@react-three/fiber";
import { useTwin } from "@/lib/store";
import { PLANTS } from "@/lib/plants";
import { C, Cabinet, Cyl, Part, Rod, glow } from "./kit";
import { Body, Robot } from "./car";

const YELLOW = "#e8a419";

function Lamp({ id, p }: { id: string; p: [number, number, number] }) {
  const plant = useTwin((s) => s.plant), moment = useTwin((s) => s.moment);
  const fault = moment === 1 && PLANTS[plant].data.capa.station === id;
  const ref = useRef<THREE.Mesh>(null);
  useFrame(({ clock }) => {
    const m = ref.current?.material as THREE.MeshBasicMaterial | undefined;
    if (m) m.color.copy(fault ? glow("#ef4444", Math.sin(clock.elapsedTime * 6) > 0 ? 3.2 : 0.3) : glow("#34d399", 2.2));
  });
  return (
    <group position={p}>
      <Rod r={0.03} h={1.6} p={[0, 0.8, 0]} c={C.steelDark} />
      <mesh ref={ref} position={[0, 1.7, 0]}><sphereGeometry args={[0.13, 14, 14]} /><meshBasicMaterial color={glow("#34d399", 2.2)} toneMapped={false} /></mesh>
    </group>
  );
}

/** What the station is working on: a car body, a tractor or a backhoe loader. */
function Product({ p, painted = false, color }: { p: [number, number, number]; painted?: boolean; color?: string }) {
  const plant = useTwin((s) => s.plant);
  if (plant === "tractor") return <Tractor p={p} color={color ?? (painted ? "#c0392b" : "#6b7480")} />;
  if (plant === "backhoe") return <Backhoe p={p} color={color ?? (painted ? "#e0a31c" : "#6b7480")} />;
  return <Body p={p} color={color ?? (painted ? "#b3262e" : "#b9c2cb")} painted={painted} />;
}

export function Tractor({ p, color = "#c0392b" }: { p: [number, number, number]; color?: string }) {
  return (
    <group position={p}>
      <Part s={[1.5, 0.45, 0.55]} p={[0.1, 0.5, 0]} c={color} m={0.35} r={0.45} radius={0.08} />
      <Part s={[0.5, 0.7, 0.6]} p={[-0.45, 0.95, 0]} c="#2a333e" m={0.4} r={0.5} />
      {[-0.42, 0.42].map((z) => <Rod key={z} r={0.42} h={0.22} p={[-0.45, 0.42, z]} rot={[Math.PI / 2, 0, 0]} c="#0d1116" m={0.2} rough={0.85} />)}
      {[-0.32, 0.32].map((z) => <Rod key={z} r={0.24} h={0.16} p={[0.65, 0.24, z]} rot={[Math.PI / 2, 0, 0]} c="#0d1116" m={0.2} rough={0.85} />)}
    </group>
  );
}

export function Backhoe({ p, color = "#e0a31c" }: { p: [number, number, number]; color?: string }) {
  return (
    <group position={p}>
      <Part s={[1.7, 0.45, 0.7]} p={[0, 0.55, 0]} c={color} m={0.35} r={0.5} radius={0.06} />
      <Part s={[0.55, 0.7, 0.62]} p={[-0.15, 1.12, 0]} c="#2a333e" m={0.4} r={0.4} />
      <Part s={[0.15, 0.15, 0.9]} p={[1.05, 0.45, 0]} c={color} m={0.35} r={0.5} />
      <Part s={[0.3, 0.3, 0.95]} p={[1.15, 0.25, 0]} c="#3b4756" m={0.6} r={0.4} />
      <mesh position={[-1.05, 0.95, 0]} rotation={[0, 0, 0.9]}><boxGeometry args={[0.14, 1.1, 0.14]} /><meshStandardMaterial color={color} metalness={0.35} roughness={0.5} /></mesh>
      {[-0.4, 0.4].map((z) => <Rod key={z} r={0.33} h={0.2} p={[-0.45, 0.33, z]} rot={[Math.PI / 2, 0, 0]} c="#0d1116" m={0.2} rough={0.85} />)}
      {[-0.36, 0.36].map((z) => <Rod key={z} r={0.26} h={0.18} p={[0.55, 0.26, z]} rot={[Math.PI / 2, 0, 0]} c="#0d1116" m={0.2} rough={0.85} />)}
    </group>
  );
}

const Coil = () => (
  <>
    <Rod r={1.0} h={1.2} p={[-1.6, 1.1, 0]} rot={[Math.PI / 2, 0, 0]} c="#c9d1d9" m={0.95} rough={0.2} />
    <Part s={[0.4, 1.0, 1.6]} p={[-1.6, 0.5, 0]} c={C.body} />
    {[0, 1, 2].map((i) => <Rod key={i} r={0.18} h={1.5} p={[0.2 + i * 0.5, 1.0 + (i % 2) * 0.32, 0]} rot={[Math.PI / 2, 0, 0]} c={C.steel} m={0.9} rough={0.25} />)}
    <Part s={[1.9, 1.6, 1.8]} p={[0.7, 0.8, 0]} c={C.bodyLight} />
    <Part s={[1.6, 0.04, 1.2]} p={[2.4, 0.85, 0]} c="#c9d1d9" m={0.95} r={0.2} />
    <Cabinet p={[2.2, 0, -1.8]} />
  </>
);

function Blank() {
  const ram = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (ram.current) ram.current.position.y = 2.2 + 0.3 * Math.max(0, Math.sin(clock.elapsedTime * 2.6)); });
  return (
    <>
      {[-0.9, 0.9].map((x) => <Part key={x} s={[0.35, 3.0, 1.8]} p={[x, 1.5, 0]} c={C.body} />)}
      <Part s={[2.2, 0.6, 1.9]} p={[0, 3.1, 0]} c={C.bodyLight} />
      <Part s={[1.4, 0.9, 1.5]} p={[0, 0.45, 0]} c={C.steelDark} m={0.7} r={0.4} />
      <group ref={ram}><Part s={[1.3, 0.5, 1.3]} p={[0, 0, 0]} c={C.steel} m={0.9} r={0.25} /></group>
      {[0, 1, 2, 3, 4].map((i) => <Part key={i} s={[0.9, 0.04, 0.7]} p={[2.1, 0.2 + i * 0.06, 0.6]} c="#c9d1d9" m={0.95} r={0.2} />)}
      <Cabinet p={[-2.2, 0, 1.4]} />
    </>
  );
}

const Rack = () => (
  <>
    {[-1.8, 0, 1.8].map((x, k) => (
      <group key={x} position={[x, 0, -1.6]}>
        {[0.4, 1.3, 2.2].map((y) => <Part key={y} s={[1.5, 0.08, 1.0]} p={[0, y, 0]} c={C.steelDark} m={0.6} r={0.4} />)}
        {[-0.7, 0.7].map((dx) => <Part key={dx} s={[0.08, 2.5, 1.0]} p={[dx, 1.25, 0]} c="#2f79b3" m={0.4} r={0.4} />)}
        {[0.4, 1.3, 2.2].map((y, j) => <Part key={`b${y}`} s={[1.2, 0.35, 0.8]} p={[0, y + 0.22, 0]} c={["#a8845a", "#7f8a96", "#1f9e7b"][(j + k) % 3]} m={0.2} r={0.6} />)}
      </group>
    ))}
    <Part s={[1.2, 0.3, 0.8]} p={[0.4, 0.17, 1.4]} c={C.dark} m={0.5} r={0.4} />
    <Part s={[0.9, 0.5, 0.6]} p={[0.4, 0.58, 1.4]} c="#1f9e7b" m={0.2} r={0.6} />
  </>
);

const WeldCell = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} />
    <Robot p={[-1.0, 0, -1.8]} ry={0.9} phase={0.3} />
    <Robot p={[1.0, 0, -1.8]} ry={2.2} phase={1.9} />
    <Robot p={[0, 0, 1.9]} ry={-1.57} phase={1.1} />
    {/* safety fence */}
    {[-2.7, 2.7].map((x) => <Part key={x} s={[0.06, 1.8, 4.6]} p={[x, 0.9, 0]} c="#f2c230" m={0.2} r={0.6} shadow={false} />)}
    <Lamp id={id} p={[2.4, 0, -2.2]} />
    <Cabinet p={[-2.3, 0, -2.2]} />
  </>
);

const Closures = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} />
    <Robot p={[-0.8, 0, -1.8]} ry={1.2} phase={0.6} c="#2f79b3" />
    {[0, 1, 2, 3].map((i) => <Part key={i} s={[0.06, 0.6, 0.95]} p={[1.9 + i * 0.16, 0.45, 1.9]} c="#b9c2cb" m={0.85} r={0.35} />)}
    <Part s={[0.9, 1.4, 0.4]} p={[1.2, 0.7, -1.9]} c={C.body} />
    <Lamp id={id} p={[2.4, 0, -1.6]} />
  </>
);

const Gauge = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} />
    {[-1.1, 1.1].map((z) => <Part key={z} s={[0.2, 2.3, 0.2]} p={[0, 1.15, z]} c={C.dark} />)}
    <Part s={[0.2, 0.2, 2.4]} p={[0, 2.3, 0]} c={C.dark} />
    {[-0.6, 0, 0.6].map((x) => (
      <mesh key={x} position={[x, 2.45, 0]}><boxGeometry args={[0.04, 0.04, 2.2]} /><meshBasicMaterial color={glow("#eaf6ff", 2.6)} toneMapped={false} /></mesh>
    ))}
    <Lamp id={id} p={[2.2, 0, -1.6]} />
    <Cabinet p={[-2.2, 0, -1.6]} />
  </>
);

const Dip = ({ id }: { id: string }) => (
  <>
    <Part s={[4.6, 1.0, 2.0]} p={[0, 0.5, 0]} c="#3b4756" />
    <mesh position={[0, 1.01, 0]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[4.3, 1.7]} /><meshStandardMaterial color="#2c6e8e" metalness={0.3} roughness={0.15} /></mesh>
    <Product p={[0.6, 0.7, 0]} />
    <Part s={[5.0, 0.2, 0.3]} p={[0, 3.0, 0]} c={C.steelDark} m={0.7} r={0.4} />
    {[-2.4, 2.4].map((x) => <Part key={x} s={[0.25, 3.0, 0.25]} p={[x, 1.5, -1.2]} c={C.yellow} m={0.2} r={0.5} />)}
    <Lamp id={id} p={[2.6, 0, 1.6]} />
  </>
);

const Seal = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} painted color="#d3d8dd" />
    <Robot p={[-1.0, 0, -1.8]} ry={0.9} phase={0.2} c="#e8eef3" tipColor="#dfe7ee" />
    <Robot p={[1.0, 0, 1.8]} ry={-2.2} phase={1.5} c="#e8eef3" tipColor="#dfe7ee" />
    <Cyl rt={0.3} rb={0.3} h={1.0} p={[2.3, 0.5, -1.6]} c="#59636e" />
    <Lamp id={id} p={[2.4, 0, 1.6]} />
  </>
);

function Booth({ id }: { id: string }) {
  const bell = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (bell.current) bell.current.position.x = 0.9 * Math.sin(clock.elapsedTime * 1.2); });
  return (
    <>
      <Part s={[4.6, 0.4, 2.8]} p={[0, 2.8, 0]} c="#d6dde3" m={0.2} r={0.5} />
      {[-1.35, 1.35].map((z) => (
        <mesh key={z} position={[0, 1.4, z]}><boxGeometry args={[4.6, 2.6, 0.05]} /><meshStandardMaterial color="#a9d8ef" transparent opacity={0.28} roughness={0.05} metalness={0.3} /></mesh>
      ))}
      {[-2.3, 2.3].flatMap((x) => [-1.35, 1.35].map((z) => <Part key={`${x}${z}`} s={[0.14, 2.8, 0.14]} p={[x, 1.4, z]} c="#d6dde3" m={0.2} r={0.5} />))}
      <Product p={[0.3, 0.85, 0]} painted />
      <group ref={bell}>
        <Rod r={0.05} h={1.2} p={[-0.6, 2.05, 0]} c={C.steel} />
        <mesh position={[-0.6, 1.2, 0]}><coneGeometry args={[0.35, 0.4, 16, 1, true]} /><meshBasicMaterial color={glow("#ff9a40", 1.2)} transparent opacity={0.3} toneMapped={false} /></mesh>
      </group>
      <Lamp id={id} p={[2.6, 0, -1.8]} />
    </>
  );
}

const Oven = ({ id }: { id: string }) => (
  <>
    <Part s={[5.0, 2.2, 2.4]} p={[0, 1.1, 0]} c={C.bodyLight} />
    {[-1.6, -0.5, 0.6, 1.7].map((x) => <mesh key={x} position={[x, 1.1, 1.21]}><planeGeometry args={[0.7, 0.4]} /><meshBasicMaterial color={glow("#ff9a40", 1.6)} toneMapped={false} /></mesh>)}
    {[-1.6, 1.6].map((x) => <Rod key={x} r={0.18} h={1.6} p={[x, 3.0, -0.6]} c={C.steelDark} />)}
    <Lamp id={id} p={[2.8, 0, 1.6]} />
    <Cabinet p={[-2.7, 0, 1.6]} />
  </>
);

const Tunnel = ({ id }: { id: string }) => (
  <>
    {[-1.8, -0.9, 0, 0.9, 1.8].map((x) => (
      <mesh key={x} position={[x, 0.1, 0]} rotation={[0, Math.PI / 2, 0]}>
        <torusGeometry args={[1.35, 0.04, 8, 40, Math.PI]} />
        <meshBasicMaterial color={glow("#eaf6ff", 2.6)} toneMapped={false} />
      </mesh>
    ))}
    <Product p={[0, 0.85, 0]} painted />
    <Lamp id={id} p={[2.6, 0, -1.6]} />
  </>
);

/** People at a station: simple figures in high-vis vests. */
function Worker({ p, ry = 0 }: { p: [number, number, number]; ry?: number }) {
  return (
    <group position={p} rotation={[0, ry, 0]}>
      <Part s={[0.32, 0.8, 0.22]} p={[0, 0.4, 0]} c="#1c2834" />
      <Part s={[0.4, 0.55, 0.26]} p={[0, 1.08, 0]} c="#f59e0b" m={0.1} r={0.7} />
      <mesh position={[0, 1.55, 0]}><sphereGeometry args={[0.15, 12, 12]} /><meshStandardMaterial color="#d9b08c" roughness={0.7} /></mesh>
      <mesh position={[0, 1.65, 0]}><sphereGeometry args={[0.16, 12, 12, 0, Math.PI * 2, 0, Math.PI / 2]} /><meshStandardMaterial color="#f8fafc" roughness={0.4} /></mesh>
    </group>
  );
}

const Manual = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} painted />
    <Worker p={[-0.6, 0, -1.3]} ry={0.3} />
    <Worker p={[0.8, 0, 1.3]} ry={Math.PI} />
    <Part s={[1.6, 0.9, 0.7]} p={[1.6, 0.45, -1.9]} c="#2f79b3" m={0.3} r={0.5} />
    {[0, 1, 2].map((i) => <Part key={i} s={[0.4, 0.3, 0.4]} p={[1.1 + i * 0.5, 1.05, -1.9]} c={["#a8845a", "#7f8a96", "#1f9e7b"][i]} m={0.2} r={0.6} />)}
    <Lamp id={id} p={[-2.4, 0, -1.8]} />
  </>
);

function Hoist({ id }: { id: string }) {
  const hook = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (hook.current) hook.current.position.y = 0.15 * Math.sin(clock.elapsedTime * 1.2); });
  return (
    <>
      <Part s={[5.6, 0.25, 0.3]} p={[0, 3.4, 0]} c={C.yellow} m={0.2} r={0.5} />
      {[-2.6, 2.6].map((x) => <Part key={x} s={[0.25, 3.4, 0.25]} p={[x, 1.7, -1.2]} c={C.yellow} m={0.2} r={0.5} />)}
      {[-2.6, 2.6].map((x) => <Part key={`t${x}`} s={[0.2, 0.2, 1.3]} p={[x, 3.4, -0.6]} c={C.yellow} m={0.2} r={0.5} />)}
      <group ref={hook}>
        <Rod r={0.03} h={1.4} p={[0.3, 2.6, 0]} c={C.steelDark} />
        <Part s={[0.7, 0.5, 0.6]} p={[0.3, 1.7, 0]} c="#3a434d" m={0.8} r={0.35} />
      </group>
      <Product p={[0, 0.85, 0]} painted />
      <Worker p={[-1.2, 0, 1.4]} ry={Math.PI} />
      <Lamp id={id} p={[2.4, 0, 1.8]} />
    </>
  );
}

const Marriage = ({ id }: { id: string }) => (
  <>
    <Part s={[5.6, 0.2, 0.3]} p={[0, 3.3, 0]} c={C.steelDark} m={0.7} r={0.4} />
    {[-2.6, 2.6].map((x) => <Part key={x} s={[0.25, 3.3, 0.25]} p={[x, 1.65, -1.1]} c={C.yellow} m={0.2} r={0.5} />)}
    <Product p={[0, 1.55, 0]} painted />
    <Part s={[1.1, 0.25, 0.8]} p={[0.1, 0.15, 0]} c={C.dark} m={0.5} r={0.4} />
    <Part s={[0.7, 0.55, 0.6]} p={[0.1, 0.6, 0]} c="#3a434d" m={0.8} r={0.35} />
    <Worker p={[-1.4, 0, 1.3]} ry={Math.PI} />
    <Lamp id={id} p={[2.4, 0, 1.8]} />
  </>
);

const Wheels = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} painted />
    {[0, 1, 2, 3, 4].map((i) => <Rod key={i} r={0.36} h={0.24} p={[-2.2, 0.15 + i * 0.25, 1.9]} c="#0d1116" m={0.2} rough={0.85} />)}
    <Part s={[0.5, 1.6, 0.5]} p={[1.6, 0.8, -1.8]} c="#2f79b3" m={0.3} r={0.5} />
    <Part s={[1.2, 0.15, 0.2]} p={[1.0, 1.4, -1.8]} c={C.steel} m={0.8} r={0.3} />
    <Worker p={[0.9, 0, 1.4]} ry={Math.PI} />
    <Lamp id={id} p={[2.4, 0, 1.8]} />
  </>
);

const Test = ({ id }: { id: string }) => (
  <>
    <Part s={[3.0, 0.25, 1.6]} p={[0, 0.12, 0]} c={C.steelDark} m={0.7} r={0.4} />
    {[-0.8, 0.8].map((x) => <Rod key={x} r={0.18} h={1.4} p={[x, 0.28, 0]} rot={[Math.PI / 2, 0, 0]} c={C.steel} m={0.9} rough={0.25} />)}
    <Product p={[0, 0.5, 0]} painted />
    <Part s={[0.9, 1.8, 0.6]} p={[2.3, 0.9, -1.6]} c={C.body} />
    <mesh position={[2.3, 1.3, -1.29]}><planeGeometry args={[0.7, 0.5]} /><meshBasicMaterial color={glow("#38bdf8", 1.4)} toneMapped={false} /></mesh>
    <Worker p={[-2.0, 0, -1.4]} ry={0.4} />
    <Lamp id={id} p={[-2.6, 0, 1.6]} />
  </>
);

function Dyno({ id }: { id: string }) {
  const roll = useRef<THREE.Group>(null);
  useFrame((_, dt) => { if (roll.current) roll.current.rotation.z -= dt * 4; });
  return (
    <>
      <Part s={[3.6, 0.3, 2.0]} p={[0, 0.15, 0]} c={C.steelDark} m={0.7} r={0.4} />
      <group ref={roll} position={[-0.6, 0.32, 0]}><Rod r={0.22} h={1.8} p={[0, 0, 0]} rot={[Math.PI / 2, 0, 0]} c={C.steel} m={0.9} rough={0.25} /></group>
      <Product p={[0, 0.55, 0]} painted />
      <Part s={[1.2, 2.2, 0.8]} p={[2.4, 1.1, -1.4]} c={C.body} />
      <mesh position={[2.4, 1.5, -0.99]}><planeGeometry args={[0.9, 0.6]} /><meshBasicMaterial color={glow("#34d399", 1.3)} toneMapped={false} /></mesh>
      <Lamp id={id} p={[-2.6, 0, -1.6]} />
    </>
  );
}

const Yard = () => {
  const plant = useTwin((s) => s.plant);
  const colors = plant === "car" ? ["#b3262e", "#d9dee3", "#1d2a3a", "#b3262e", "#d9dee3", "#6c7782"] : Array(6).fill(undefined);
  return (
    <>
      {colors.map((c, i) => <Product key={i} p={[-2.2 + (i % 3) * 2.1, plant === "car" ? 0.12 : 0, 1.3 + Math.floor(i / 3) * 1.5]} painted color={c} />)}
      <group position={[0, 0, -2.0]}>
        <Part s={[5.0, 0.2, 1.4]} p={[0, 1.05, 0]} c="#59636e" m={0.5} r={0.4} />
        <Part s={[1.4, 1.5, 1.5]} p={[3.0, 1.2, 0]} c="#2f79b3" m={0.5} r={0.35} radius={0.12} />
        {[-1.8, -0.6, 2.8].flatMap((x) => [-0.65, 0.65].map((z) => <Rod key={`${x}${z}`} r={0.42} h={0.26} p={[x, 0.42, z]} rot={[Math.PI / 2, 0, 0]} c="#0d1116" m={0.2} rough={0.8} />))}
      </group>
    </>
  );
};

function Machining({ id }: { id: string }) {
  const spindle = useRef<THREE.Group>(null);
  useFrame((_, dt) => { if (spindle.current) spindle.current.rotation.y += dt * 8; });
  return (
    <>
      {[-1.3, 1.3].map((x) => (
        <group key={x} position={[x, 0, -0.2]}>
          <Part s={[2.0, 2.4, 1.9]} p={[0, 1.2, 0]} c="#d6dde3" m={0.2} r={0.5} radius={0.06} />
          <mesh position={[0, 1.4, 0.96]}><planeGeometry args={[1.3, 1.0]} /><meshStandardMaterial color="#86b9d4" transparent opacity={0.45} metalness={0.3} roughness={0.1} /></mesh>
          <group ref={x < 0 ? spindle : undefined} position={[0, 1.6, 0.3]}><Cyl rt={0.08} rb={0.08} h={0.5} p={[0, 0, 0]} c={C.steel} /></group>
        </group>
      ))}
      <Part s={[1.0, 0.5, 0.8]} p={[0, 0.25, 1.8]} c="#7f8a96" m={0.6} r={0.4} />
      <Lamp id={id} p={[2.6, 0, 1.6]} />
    </>
  );
}

const Torque = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} />
    <Part s={[0.25, 3.0, 0.25]} p={[-1.6, 1.5, -1.6]} c={C.yellow} m={0.2} r={0.5} />
    <Part s={[1.8, 0.2, 0.2]} p={[-0.8, 3.0, -1.6]} c={C.yellow} m={0.2} r={0.5} />
    <Rod r={0.12} h={1.2} p={[0, 2.3, -1.6]} c="#2f79b3" />
    <Part s={[0.4, 0.4, 0.4]} p={[0, 1.6, -1.6]} c={C.dark} />
    <Part s={[0.9, 1.6, 0.6]} p={[2.0, 0.8, -1.6]} c={C.body} />
    <mesh position={[2.0, 1.2, -1.29]}><planeGeometry args={[0.7, 0.45]} /><meshBasicMaterial color={glow("#38bdf8", 1.3)} toneMapped={false} /></mesh>
    <Worker p={[0.9, 0, 1.3]} ry={Math.PI} />
    <Lamp id={id} p={[2.6, 0, 1.6]} />
  </>
);

const Hydraulic = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} painted />
    <Part s={[1.4, 1.2, 0.9]} p={[-1.9, 0.6, -1.7]} c="#2f79b3" m={0.3} r={0.5} />
    {[0, 1, 2].map((i) => <Cyl key={i} rt={0.09} rb={0.09} h={1.1} p={[1.4 + i * 0.35, 0.55, -1.9]} c="#c9d1d9" m={0.9} rough={0.2} />)}
    <Worker p={[0.6, 0, 1.4]} ry={Math.PI} />
    <Lamp id={id} p={[2.6, 0, 1.6]} />
  </>
);

function Hose({ id }: { id: string }) {
  const jaw = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (jaw.current) jaw.current.scale.setScalar(1 - 0.12 * Math.max(0, Math.sin(clock.elapsedTime * 3))); });
  return (
    <>
      <Part s={[1.2, 1.0, 1.0]} p={[-1.8, 0.5, -1.4]} c={C.body} />
      <group ref={jaw} position={[-1.8, 1.3, -1.4]}><Cyl rt={0.35} rb={0.35} h={0.5} p={[0, 0, 0]} c={C.steel} m={0.9} rough={0.25} /></group>
      {[0, 1, 2, 3].map((i) => (
        <mesh key={i} position={[0.2, 0.6 + i * 0.25, -1.9]} rotation={[0, 0, Math.PI / 2]}><torusGeometry args={[0.35, 0.03, 8, 24]} /><meshStandardMaterial color="#111" roughness={0.7} /></mesh>
      ))}
      <Product p={[0.6, 0.85, 0.6]} painted />
      <Worker p={[-1.0, 0, -0.4]} ry={-1.2} />
      <Lamp id={id} p={[-2.6, 0, -0.2]} />
    </>
  );
}

const Cab = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} painted />
    <Part s={[1.1, 1.2, 1.0]} p={[-1.8, 0.6, -1.7]} c="#2a333e" m={0.4} r={0.4} />
    <mesh position={[-1.8, 0.7, -1.19]}><planeGeometry args={[0.8, 0.6]} /><meshStandardMaterial color="#86b9d4" transparent opacity={0.5} metalness={0.3} roughness={0.1} /></mesh>
    <Worker p={[0.8, 0, 1.4]} ry={Math.PI} />
    <Lamp id={id} p={[2.6, 0, 1.6]} />
  </>
);

const Fill = ({ id }: { id: string }) => (
  <>
    <Product p={[0, 0.85, 0]} painted />
    {[["#7a5a1c", -2.0], ["#1f9e7b", -1.4], ["#2f79b3", -0.8]].map(([c, x]) => <Cyl key={x as number} rt={0.25} rb={0.25} h={1.4} p={[x as number, 0.7, -1.9]} c={c as string} m={0.4} rough={0.4} />)}
    <Part s={[0.6, 1.8, 0.5]} p={[0.6, 0.9, -1.9]} c={C.body} />
    <Rod r={0.03} h={1.6} p={[0.6, 1.4, -1.1]} rot={[Math.PI / 2.5, 0, 0]} c="#111" />
    <Lamp id={id} p={[2.6, 0, 1.6]} />
  </>
);

const KINDS: Record<string, (p: { id: string }) => ReactElement> = {
  coil: Coil, blank: Blank, rack: Rack, weldcell: WeldCell, closures: Closures, gauge: Gauge, dip: Dip, seal: Seal, booth: Booth, oven: Oven,
  tunnel: Tunnel, manual: Manual, hoist: Hoist, marriage: Marriage, wheels: Wheels, test: Test, dyno: Dyno, yard: Yard, machining: Machining,
  torque: Torque, hydraulic: Hydraulic, hose: Hose, cab: Cab, fill: Fill, press: Blank, framing: WeldCell, respot: WeldCell,
};

const cache = new Map<string, () => ReactElement>();
/** The machine for a station of a line-engine plant, by its kind. Cached, so React keeps the same component. */
export function lineMachine(kind: string | undefined, id: string): () => ReactElement {
  const key = `${kind}/${id}`;
  let M = cache.get(key);
  if (!M) {
    const K = KINDS[kind ?? ""] ?? Manual;
    const Made = () => <K id={id} />;
    Made.displayName = `Line_${key}`;
    M = Made;
    cache.set(key, M);
  }
  return M;
}

export { YELLOW };
