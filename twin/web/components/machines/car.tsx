"use client";

// Placeholder machines for the car plant: supplier parts to the vehicle yard.
// Row 1 (z = -5) flows +x, row 2 (z = 5) flows -x. A real .glb model listed in lib/models.ts replaces any of them.
import * as THREE from "three";
import { useRef, type ReactElement } from "react";
import { useFrame } from "@react-three/fiber";
import { useTwin } from "@/lib/store";
import { C, Cabinet, Cyl, Part, Rod, glow } from "./kit";
import { CameraGantry } from "./fasteners";

const ROBOT = "#e8a419";

/** A six-axis welding robot. ry turns it to face the body; it welds with a flash of sparks. */
export function Robot({ p, ry = 0, phase = 0, c = ROBOT, tipColor = "#fff2c4" }: { p: [number, number, number]; ry?: number; phase?: number; c?: string; tipColor?: string }) {
  const turn = useRef<THREE.Group>(null), up = useRef<THREE.Group>(null), fore = useRef<THREE.Group>(null), tip = useRef<THREE.Mesh>(null);
  useFrame(({ clock }) => {
    const t = clock.elapsedTime * 1.1 + phase;
    if (turn.current) turn.current.rotation.y = ry + 0.45 * Math.sin(t * 0.7);
    if (up.current) up.current.rotation.z = -0.35 + 0.25 * Math.sin(t);
    if (fore.current) fore.current.rotation.z = 1.1 + 0.3 * Math.sin(t * 1.3 + 1);
    if (tip.current) tip.current.scale.setScalar(Math.sin(t * 5) > 0.55 ? 1 : 0.0001);
  });
  return (
    <group position={p}>
      <Cyl rt={0.32} rb={0.4} h={0.3} p={[0, 0.15, 0]} c={C.steelDark} m={0.7} rough={0.4} />
      <group ref={turn} position={[0, 0.3, 0]}>
        <Cyl rt={0.26} rb={0.3} h={0.42} p={[0, 0.21, 0]} c={c} m={0.3} rough={0.45} />
        <group ref={up} position={[0, 0.5, 0]}>
          <Part s={[0.24, 1.15, 0.26]} p={[0, 0.55, 0]} c={c} m={0.3} r={0.45} />
          <group ref={fore} position={[0, 1.1, 0]}>
            <Part s={[0.2, 0.95, 0.22]} p={[0, 0.45, 0]} c={c} m={0.3} r={0.45} />
            <Part s={[0.34, 0.26, 0.3]} p={[0, 0.98, 0]} c={C.steelDark} m={0.7} r={0.3} />
            <mesh ref={tip} position={[0, 1.18, 0]}>
              <sphereGeometry args={[0.09, 10, 10]} />
              <meshBasicMaterial color={glow(tipColor, 4)} toneMapped={false} />
            </mesh>
          </group>
        </group>
      </group>
    </group>
  );
}

/** A car body shell, for jigs, booths and the yard. */
export function Body({ p, color = "#b9c2cb", ry = 0, painted = false }: { p: [number, number, number]; color?: string; ry?: number; painted?: boolean }) {
  return (
    <group position={p} rotation={[0, ry, 0]}>
      <Part s={[1.6, 0.42, 0.76]} p={[0, 0.21, 0]} c={color} m={painted ? 0.55 : 0.85} r={painted ? 0.22 : 0.35} radius={0.12} />
      <Part s={[0.86, 0.34, 0.68]} p={[-0.08, 0.58, 0]} c={color} m={painted ? 0.55 : 0.85} r={painted ? 0.22 : 0.35} radius={0.12} />
      <mesh position={[0.36, 0.58, 0]} rotation={[0, 0, -0.5]}>
        <planeGeometry args={[0.36, 0.6]} />
        <meshStandardMaterial color="#1c2834" metalness={0.8} roughness={0.1} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
}

function Wheel({ p }: { p: [number, number, number] }) {
  return <Rod r={0.17} h={0.14} p={p} rot={[Math.PI / 2, 0, 0]} c="#0d1116" m={0.2} rough={0.85} />;
}

function PartsStore() {
  const agv = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (agv.current) agv.current.position.x = 1.6 * Math.sin(clock.elapsedTime * 0.4); });
  const bins = ["#2f79b3", "#1f9e7b", "#a8845a", "#7f8a96"];
  return (
    <>
      {[-1.8, 0, 1.8].map((x, k) => (
        <group key={x} position={[x, 0, -2.4]}>
          {[0.5, 1.4, 2.3].map((y) => <Part key={y} s={[1.6, 0.08, 1.0]} p={[0, y - 0.1, 0]} c={C.steelDark} m={0.6} r={0.4} />)}
          {[-0.75, 0.75].map((dx) => <Part key={dx} s={[0.08, 2.6, 1.0]} p={[dx, 1.3, 0]} c="#2f79b3" m={0.4} r={0.4} />)}
          {[0.5, 1.4, 2.3].flatMap((y, j) => [-0.4, 0.4].map((dx, i) => (
            <Part key={`${y}${dx}`} s={[0.62, 0.4, 0.8]} p={[dx, y + 0.17, 0]} c={bins[(i + j + k) % 4]} m={0.2} r={0.6} />
          )))}
        </group>
      ))}
      <group ref={agv} position={[0, 0, 0]}>
        <Part s={[1.2, 0.3, 0.8]} p={[0, 0.17, 0]} c={C.dark} m={0.5} r={0.4} />
        <mesh position={[0, 0.34, 0.41]}><planeGeometry args={[1.0, 0.06]} /><meshBasicMaterial color={glow("#38bdf8", 2)} toneMapped={false} /></mesh>
        <Part s={[0.9, 0.5, 0.6]} p={[0, 0.58, 0]} c="#1f9e7b" m={0.2} r={0.6} />
      </group>
      <Cabinet p={[2.4, 0, 1.2]} />
    </>
  );
}

function PressLine() {
  const rams = useRef<THREE.Group>(null);
  useFrame(({ clock }) => {
    rams.current?.children.forEach((r, i) => { r.position.y = 2.15 + 0.35 * Math.max(0, Math.sin(clock.elapsedTime * 2.4 - i * 0.9)); });
  });
  const xs = [-2.0, -0.65, 0.7, 2.05];
  return (
    <>
      {xs.map((x) => (
        <group key={x} position={[x, 0, -0.6]}>
          <Part s={[0.3, 3.2, 1.7]} p={[-0.48, 1.6, 0]} c={C.body} />
          <Part s={[0.3, 3.2, 1.7]} p={[0.48, 1.6, 0]} c={C.body} />
          <Part s={[1.3, 0.7, 1.8]} p={[0, 3.35, 0]} c={C.bodyLight} />
          <Part s={[1.32, 0.08, 1.82]} p={[0, 3.0, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
          <Part s={[0.8, 0.9, 1.4]} p={[0, 0.45, 0]} c={C.steelDark} m={0.7} r={0.4} />
          <Part s={[0.7, 0.04, 0.9]} p={[0, 0.93, 0]} c="#c9d1d9" m={0.95} r={0.15} />
        </group>
      ))}
      <group ref={rams}>
        {xs.map((x) => <group key={x} position={[x, 2.15, -0.6]}><Part s={[0.62, 0.5, 1.3]} p={[0, 0, 0]} c={C.steel} m={0.9} r={0.25} /></group>)}
      </group>
      {/* stacked panels at the end of the line */}
      {[0, 1, 2, 3].map((i) => <Part key={i} s={[0.9, 0.05, 1.1]} p={[2.9, 0.3 + i * 0.07, 1.3]} c="#c9d1d9" m={0.95} r={0.2} />)}
      <Cabinet p={[-2.6, 0, 1.4]} />
    </>
  );
}

function Framing() {
  return (
    <>
      <Body p={[0, 0.85, 0]} />
      {/* framing jig */}
      {[[-1.1, -0.85], [1.1, -0.85], [-1.1, 0.85], [1.1, 0.85]].map(([x, z]) => <Part key={`${x}${z}`} s={[0.16, 2.3, 0.16]} p={[x, 1.15, z]} c={C.steel} m={0.85} r={0.3} />)}
      <Part s={[2.4, 0.16, 1.86]} p={[0, 2.3, 0]} c="#2f79b3" m={0.4} r={0.4} />
      <Robot p={[-1.3, 0, -1.9]} ry={0.6} phase={0} />
      <Robot p={[1.3, 0, -1.9]} ry={2.5} phase={1.7} />
      <Robot p={[-1.3, 0, 1.9]} ry={-0.6} phase={0.9} />
      <Robot p={[1.3, 0, 1.9]} ry={-2.5} phase={2.6} />
      {/* laser gauge arch */}
      <Part s={[0.2, 2.0, 0.2]} p={[2.3, 1.0, -1.1]} c={C.dark} />
      <Part s={[0.2, 2.0, 0.2]} p={[2.3, 1.0, 1.1]} c={C.dark} />
      <Part s={[0.2, 0.2, 2.4]} p={[2.3, 2.0, 0]} c={C.dark} />
      <mesh position={[2.3, 1.9, 0]}><boxGeometry args={[0.03, 0.03, 2.1]} /><meshBasicMaterial color={glow("#ef4444", 3)} toneMapped={false} /></mesh>
    </>
  );
}

/** Additional welding: robot R-14 and its tip dresser, which jams on the night of the fault. */
function Respot() {
  const moment = useTwin((s) => s.moment);
  const plant = useTwin((s) => s.plant);
  const fault = plant === "car" && moment === 1;
  const lamp = useRef<THREE.Mesh>(null);
  useFrame(({ clock }) => {
    const m = lamp.current?.material as THREE.MeshBasicMaterial | undefined;
    if (m) m.color.copy(fault ? glow("#ef4444", Math.sin(clock.elapsedTime * 6) > 0 ? 3.2 : 0.3) : glow("#34d399", 2.4));
  });
  return (
    <>
      <Body p={[0, 0.85, 0]} />
      <Robot p={[-0.9, 0, -1.8]} ry={0.9} phase={0.4} />
      <Robot p={[0.9, 0, -1.8]} ry={2.3} phase={2.1} tipColor={fault ? "#ffd29a" : "#fff2c4"} />
      <Robot p={[0, 0, 1.9]} ry={-1.57} phase={1.2} />
      {/* tip dresser on a stand beside R-14, with its status lamp */}
      <Part s={[0.5, 1.1, 0.5]} p={[1.8, 0.55, -2.3]} c={C.dark} m={0.6} r={0.4} />
      <Cyl rt={0.18} rb={0.18} h={0.14} p={[1.8, 1.18, -2.3]} c={C.steel} />
      <Rod r={0.03} h={0.5} p={[1.8, 1.5, -2.05]} c={C.steelDark} />
      <mesh ref={lamp} position={[1.8, 1.8, -2.05]}>
        <sphereGeometry args={[0.12, 14, 14]} />
        <meshBasicMaterial color={glow("#34d399", 2.4)} toneMapped={false} />
      </mesh>
      {/* doors, hood and trunk lids waiting to be fitted */}
      {[0, 1, 2].map((i) => <Part key={i} s={[0.06, 0.55, 0.9]} p={[-2.2 + i * 0.14, 0.4, 2.2]} c="#b9c2cb" m={0.85} r={0.35} />)}
      <Cabinet p={[-2.4, 0, -1.3]} />
    </>
  );
}

function PaintShop() {
  const bell = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (bell.current) bell.current.position.x = 0.9 * Math.sin(clock.elapsedTime * 1.2); });
  return (
    <>
      {/* booth with glass walls */}
      <Part s={[4.6, 0.4, 2.6]} p={[0, 2.8, 0]} c="#d6dde3" m={0.2} r={0.5} />
      {[-1.25, 1.25].map((z) => (
        <mesh key={z} position={[0, 1.4, z]}>
          <boxGeometry args={[4.6, 2.6, 0.05]} />
          <meshStandardMaterial color="#a9d8ef" transparent opacity={0.28} roughness={0.05} metalness={0.3} />
        </mesh>
      ))}
      {[-2.3, 2.3].flatMap((x) => [-1.25, 1.25].map((z) => <Part key={`${x}${z}`} s={[0.14, 2.8, 0.14]} p={[x, 1.4, z]} c="#d6dde3" m={0.2} r={0.5} />))}
      <Body p={[0.4, 0.85, 0]} color="#b3262e" painted />
      <group ref={bell}>
        <Rod r={0.05} h={1.2} p={[-0.6, 2.05, 0]} c={C.steel} />
        <mesh position={[-0.6, 1.4, 0]}><sphereGeometry args={[0.14, 12, 12]} /><meshStandardMaterial color="#e8eef3" metalness={0.8} roughness={0.2} /></mesh>
        <mesh position={[-0.6, 1.2, 0]}><coneGeometry args={[0.35, 0.4, 16, 1, true]} /><meshBasicMaterial color={glow("#ff6b6b", 1.4)} transparent opacity={0.35} toneMapped={false} /></mesh>
      </group>
      {/* curing oven behind the booth */}
      <Part s={[3.0, 1.8, 1.6]} p={[0, 0.9, 2.5]} c={C.bodyLight} />
      <mesh position={[0, 0.95, 1.69]}><planeGeometry args={[2.4, 0.5]} /><meshBasicMaterial color={glow("#ff9a40", 1.6)} toneMapped={false} /></mesh>
      <Rod r={0.2} h={2.0} p={[1.1, 2.8, 2.6]} c={C.steelDark} />
    </>
  );
}

function Assembly() {
  const carrier = useRef<THREE.Group>(null);
  useFrame(({ clock }) => { if (carrier.current) carrier.current.position.y = 0.08 * Math.sin(clock.elapsedTime * 1.4); });
  return (
    <>
      {/* overhead hanger rail */}
      <Part s={[5.6, 0.2, 0.3]} p={[0, 3.3, 0]} c={C.steelDark} m={0.7} r={0.4} />
      {[-2.6, 2.6].map((x) => <Part key={x} s={[0.25, 3.3, 0.25]} p={[x, 1.65, -1.1]} c={C.yellow} m={0.2} r={0.5} />)}
      <Part s={[0.2, 0.2, 1.2]} p={[-2.6, 3.3, -0.55]} c={C.yellow} m={0.2} r={0.5} />
      <Part s={[0.2, 0.2, 1.2]} p={[2.6, 3.3, -0.55]} c={C.yellow} m={0.2} r={0.5} />
      <group ref={carrier}>
        <Rod r={0.04} h={1.2} p={[-0.5, 2.6, 0]} c={C.steelDark} />
        <Rod r={0.04} h={1.2} p={[0.5, 2.6, 0]} c={C.steelDark} />
        <Body p={[0, 1.55, 0]} color="#b3262e" painted />
      </group>
      {/* engine on an AGV waiting for the marriage */}
      <Part s={[1.0, 0.25, 0.8]} p={[0.2, 0.15, 0]} c={C.dark} m={0.5} r={0.4} />
      <Part s={[0.6, 0.5, 0.55]} p={[0.2, 0.55, 0]} c="#3a434d" m={0.8} r={0.35} />
      {/* wheels and seats beside the line */}
      {[0, 1, 2, 3].map((i) => <Wheel key={i} p={[-2.0, 0.2 + i * 0.15, 2.0]} />)}
      {[0, 1].map((i) => <Part key={i} s={[0.5, 0.7, 0.5]} p={[1.7 + i * 0.6, 0.35, 2.0]} c="#1c2229" m={0.1} r={0.8} />)}
      <Cabinet p={[2.0, 0, -2.2]} />
    </>
  );
}

function FinalInspection() {
  return (
    <>
      <CameraGantry />
      {/* light tunnel */}
      {[-1.6, -0.8, 0, 0.8].map((x) => (
        <group key={x} position={[x - 0.4, 0, 2.6]}>
          <mesh position={[0, 1.4, 0]} rotation={[0, 0, Math.PI / 2]}>
            <torusGeometry args={[1.2, 0.04, 8, 40, Math.PI]} />
            <meshBasicMaterial color={glow("#eaf6ff", 2.6)} toneMapped={false} />
          </mesh>
        </group>
      ))}
      <Body p={[-0.8, 0.25, 2.6]} color="#b3262e" painted />
      {/* roller test bench */}
      <Part s={[2.0, 0.2, 1.4]} p={[-0.6, 0.1, -2.6]} c={C.steelDark} m={0.7} r={0.4} />
      <Rod r={0.15} h={1.2} p={[-1.1, 0.25, -2.6]} rot={[Math.PI / 2, 0, 0]} c={C.steel} />
      <Rod r={0.15} h={1.2} p={[-0.1, 0.25, -2.6]} rot={[Math.PI / 2, 0, 0]} c={C.steel} />
      <Cabinet p={[1.3, 0, -2.6]} />
    </>
  );
}

function VehicleYard() {
  const colors = ["#b3262e", "#d9dee3", "#1d2a3a", "#b3262e", "#d9dee3", "#6c7782"];
  return (
    <>
      {colors.map((c, i) => (
        <group key={i}>
          <Body p={[-2.2 + (i % 3) * 1.85, 0.12, 2.0 + Math.floor(i / 3) * 1.1]} color={c} painted />
          {[-0.5, 0.5].flatMap((x) => [-0.4, 0.4].map((z) => <Wheel key={`${x}${z}`} p={[-2.2 + (i % 3) * 1.85 + x, 0.17, 2.0 + Math.floor(i / 3) * 1.1 + z]} />))}
        </group>
      ))}
      {/* car carrier */}
      <group position={[-3.6, 0, -1.6]} rotation={[0, Math.PI / 2, 0]}>
        <Part s={[5.0, 0.2, 1.4]} p={[0, 1.05, 0]} c="#59636e" m={0.5} r={0.4} />
        <Part s={[4.4, 0.12, 1.4]} p={[-0.2, 2.25, 0]} c="#59636e" m={0.5} r={0.4} />
        <Part s={[1.4, 1.5, 1.5]} p={[3.1, 1.2, 0]} c="#2f79b3" m={0.5} r={0.35} radius={0.12} />
        <Body p={[-1.2, 1.15, 0]} color="#d9dee3" painted />
        <Body p={[0.8, 1.15, 0]} color="#1d2a3a" painted />
        <Body p={[-0.6, 2.31, 0]} color="#b3262e" painted />
        {[-2, -1, 2.8].flatMap((x) => [-0.65, 0.65].map((z) => <Rod key={`${x}${z}`} r={0.42} h={0.26} p={[x, 0.42, z]} rot={[Math.PI / 2, 0, 0]} c="#0d1116" m={0.2} rough={0.8} />))}
      </group>
    </>
  );
}

export const CAR_MACHINES: Record<string, () => ReactElement> = {
  parts: PartsStore, press: PressLine, body: Framing, respot: Respot, paint: PaintShop, assembly: Assembly, inspect: FinalInspection, ship: VehicleYard,
};
