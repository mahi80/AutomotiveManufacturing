"use client";

// Placeholder machines for the tablet plant. A real .glb model listed in lib/models.ts replaces any of them.
// Row 1 (dispensing to blending) stands behind the belt; row 2 (compression to warehouse) stands in front of it.
// The laboratory is a room of its own beside the aisle.
import * as THREE from "three";
import { useRef, type ReactElement } from "react";
import { useFrame } from "@react-three/fiber";
import { C, Cabinet, Cyl, Part, Rod, Screen, glow } from "./kit";

const STEEL = { c: C.light, m: 0.85, r: 0.25 };          // stainless steel, for boxes
const TANK = { c: C.light, m: 0.6, rough: 0.35 };        // the same, for round vessels: less mirror-like, so they stay light in a dark hall
const PANEL = { c: "#dfe4e9", m: 0.2, r: 0.55 };         // clean-room wall and machine cladding
const DRUM = "#3f6fa8";
const BIN = "#c6ced6"; // the same bins ride the belt

function Dispensing() {
  return (
    <>
      <Part s={[4.2, 2.7, 0.14]} p={[0, 1.35, -3.3]} {...PANEL} />
      <Part s={[0.14, 2.7, 2.2]} p={[-2.1, 1.35, -2.25]} {...PANEL} />
      <Part s={[4.2, 0.18, 2.3]} p={[0, 2.78, -2.2]} c={C.bodyLight} />
      {/* the airflow hood's light */}
      <mesh position={[0, 2.68, -2.2]} rotation={[Math.PI / 2, 0, 0]}>
        <planeGeometry args={[3.6, 1.8]} />
        <meshBasicMaterial color={glow("#dff3ff", 1.5)} toneMapped={false} side={THREE.DoubleSide} />
      </mesh>
      {/* platform balance with a drum on it */}
      <Part s={[1.2, 0.14, 1.0]} p={[0.2, 0.07, -1.9]} {...STEEL} />
      <Cyl rt={0.3} rb={0.3} h={0.9} p={[0.2, 0.59, -1.9]} c={DRUM} m={0.3} rough={0.5} />
      <Part s={[0.1, 1.2, 0.1]} p={[1.0, 0.6, -2.35]} c={C.steelDark} />
      <Screen p={[1.0, 1.25, -2.29]} w={0.42} h={0.26} />
      {[-1.6, -0.85].map((x) => <Cyl key={x} rt={0.3} rb={0.3} h={0.9} p={[x, 0.45, -2.7]} c={DRUM} m={0.3} rough={0.5} />)}
      <Cabinet p={[1.75, 0, -2.75]} />
    </>
  );
}

function Granulator() {
  const blade = useRef<THREE.Mesh>(null);
  useFrame((_, dt) => { if (blade.current) blade.current.rotation.y += dt * 5; });
  return (
    <>
      <Part s={[3.0, 0.3, 2.2]} p={[0, 0.15, -2.3]} c={C.steelDark} m={0.7} r={0.4} />
      <Cyl rt={1.05} rb={0.85} h={1.25} p={[-0.3, 0.95, -2.3]} {...TANK} />
      <Cyl rt={1.08} rb={1.08} h={0.12} p={[-0.3, 1.64, -2.3]} c={C.steel} />
      <Part s={[0.7, 0.85, 0.7]} p={[-0.3, 2.13, -2.3]} c={C.body} />
      {/* the impeller drive's coupling turns while the bowl is mixing */}
      <mesh ref={blade} position={[-0.3, 2.62, -2.3]} castShadow>
        <boxGeometry args={[0.95, 0.08, 0.16]} />
        <meshStandardMaterial color={C.yellow} metalness={0.3} roughness={0.5} />
      </mesh>
      <Rod r={0.15} h={0.75} p={[0.95, 1.15, -2.3]} rot={[0, 0, Math.PI / 2]} c={C.body} m={0.6} rough={0.4} />
      <Part s={[0.5, 0.36, 1.25]} p={[-0.3, 0.98, -1.05]} rot={[0.42, 0, 0]} {...STEEL} />
      {/* binder solution vessel */}
      <Part s={[0.8, 0.8, 0.7]} p={[1.15, 0.7, -1.55]} c={C.bodyLight} />
      <Cyl rt={0.3} rb={0.3} h={0.7} p={[1.15, 1.45, -1.55]} {...TANK} />
      <Cabinet p={[1.95, 0, -2.9]} />
    </>
  );
}

function Dryer() {
  return (
    <>
      {([[0.6, -1.9], [-0.6, -1.9], [0, -3.05]] as [number, number][]).map(([x, z]) => <Part key={`${x}${z}`} s={[0.12, 0.5, 0.12]} p={[x, 0.25, z]} c={C.steelDark} />)}
      <Cyl rt={0.95} rb={0.5} h={0.9} p={[0, 0.9, -2.4]} {...TANK} />
      <Cyl rt={0.95} rb={0.95} h={1.7} p={[0, 2.2, -2.4]} {...TANK} />
      <Cyl rt={0.65} rb={0.95} h={0.6} p={[0, 3.35, -2.4]} {...TANK} />
      <Rod r={0.2} h={1.5} p={[0.55, 4.1, -2.75]} rot={[0.5, 0, -0.75]} c={C.steel} />
      <mesh position={[0, 2.25, -1.44]}>
        <planeGeometry args={[0.46, 0.8]} />
        <meshStandardMaterial color={C.glass} roughness={0.05} metalness={0.7} />
      </mesh>
      {/* air heater: the glow is the heating coil */}
      <Part s={[1.2, 1.2, 1.1]} p={[-1.8, 0.6, -2.5]} c={C.body} />
      <Part s={[0.62, 0.5, 0.06]} p={[-1.8, 0.66, -1.93]} c="#1a1208" m={0.2} r={0.6} e="#ff7a1a" ei={1.5} />
      <Rod r={0.2} h={0.85} p={[-0.88, 0.62, -2.45]} rot={[0, 0, Math.PI / 2]} c={C.steel} />
      <Cabinet p={[1.75, 0, -2.3]} />
    </>
  );
}

function Blender() {
  const bin = useRef<THREE.Group>(null);
  useFrame((_, dt) => { if (bin.current) bin.current.rotation.x += dt * 0.9; });
  return (
    <>
      {[-1.25, 1.25].map((x) => (
        <group key={x}>
          <Part s={[0.34, 2.3, 0.9]} p={[x, 1.15, -2.4]} c={C.bodyLight} />
          <Part s={[0.6, 0.2, 1.6]} p={[x, 0.1, -2.4]} c={C.steelDark} m={0.7} r={0.4} />
        </group>
      ))}
      <Rod r={0.09} h={2.5} p={[0, 1.8, -2.4]} rot={[0, 0, Math.PI / 2]} c={C.steelDark} />
      {/* the bin tumbles end over end */}
      <group ref={bin} position={[0, 1.8, -2.4]}>
        <Part s={[1.5, 1.2, 1.2]} p={[0, 0, 0]} rot={[0.6, 0, 0]} {...STEEL} radius={0.1} />
        <Part s={[0.5, 0.3, 0.5]} p={[0, 0.62, 0.42]} rot={[0.6, 0, 0]} c={C.steel} />
      </group>
      <Cabinet p={[2.0, 0, -1.9]} />
    </>
  );
}

function Press() {
  const turret = useRef<THREE.Mesh>(null);
  useFrame((_, dt) => { if (turret.current) turret.current.rotation.y += dt * 2.4; });
  return (
    <>
      <Part s={[1.9, 1.0, 1.9]} p={[0, 0.5, 2.2]} {...PANEL} />
      <mesh ref={turret} position={[0, 1.32, 2.2]} castShadow>
        <cylinderGeometry args={[0.72, 0.72, 0.5, 14]} />
        <meshStandardMaterial color={C.light} metalness={0.6} roughness={0.35} flatShading />
      </mesh>
      {([[-0.88, 1.32], [0.88, 1.32], [-0.88, 3.08], [0.88, 3.08]] as [number, number][]).map(([x, z]) => <Part key={`${x}${z}`} s={[0.1, 1.1, 0.1]} p={[x, 1.55, z]} c={C.steelDark} />)}
      <Part s={[1.9, 0.5, 1.9]} p={[0, 2.35, 2.2]} {...PANEL} />
      <Cyl rt={0.5} rb={0.16} h={0.6} p={[0, 2.9, 2.2]} {...TANK} />
      {/* a bin of blend, lifted on a post hoist, feeds the press by gravity */}
      <Part s={[0.26, 4.7, 0.26]} p={[1.3, 2.35, 2.2]} c={C.bodyLight} />
      <Part s={[1.5, 0.2, 0.26]} p={[0.62, 4.55, 2.2]} c={C.bodyLight} />
      <Part s={[0.78, 0.66, 0.78]} p={[0, 4.05, 2.2]} c={BIN} m={0.45} r={0.4} />
      <Cyl rt={0.3} rb={0.1} h={0.42} p={[0, 3.5, 2.2]} {...TANK} />
      {/* tablets run down to the belt through a deduster */}
      <Part s={[0.4, 0.26, 1.2]} p={[0, 1.02, 0.95]} rot={[-0.3, 0, 0]} {...STEEL} />
      <Cyl rt={0.32} rb={0.32} h={0.8} p={[-1.5, 0.4, 2.3]} {...TANK} />
      <Cabinet p={[2.05, 0, 2.9]} />
    </>
  );
}

function Coater() {
  const drum = useRef<THREE.Group>(null);
  useFrame((_, dt) => { if (drum.current) drum.current.rotation.z += dt * 0.8; });
  return (
    <>
      <Part s={[2.6, 2.5, 2.0]} p={[0, 1.25, 2.4]} {...PANEL} radius={0.12} />
      {/* the pan's door: baffles turn behind the glass */}
      <mesh position={[0, 1.4, 3.41]}>
        <circleGeometry args={[0.72, 40]} />
        <meshStandardMaterial color="#0f1820" roughness={0.1} metalness={0.6} />
      </mesh>
      <group ref={drum} position={[0, 1.4, 3.43]}>
        <mesh>
          <torusGeometry args={[0.74, 0.09, 12, 44]} />
          <meshStandardMaterial color={C.steel} metalness={0.9} roughness={0.25} />
        </mesh>
        <Part s={[1.3, 0.07, 0.03]} p={[0, 0, 0]} c={C.steel} shadow={false} />
        <Part s={[0.07, 1.3, 0.03]} p={[0, 0, 0]} c={C.steel} shadow={false} />
      </group>
      <Rod r={0.2} h={1.3} p={[0.7, 3.1, 2.1]} c={C.steel} />
      <Part s={[0.9, 0.9, 0.9]} p={[-1.8, 0.45, 2.4]} c={C.body} />
      <Cyl rt={0.3} rb={0.3} h={0.5} p={[-1.8, 1.15, 2.4]} {...TANK} />
      <Cabinet p={[1.85, 0, 2.9]} />
    </>
  );
}

function Blister() {
  const reel = useRef<THREE.Group>(null);
  useFrame((_, dt) => { if (reel.current) reel.current.rotation.z -= dt * 1.2; });
  return (
    <>
      <Part s={[3.4, 1.0, 1.0]} p={[0, 0.5, 2.1]} c={C.bodyLight} />
      <Part s={[0.9, 1.0, 0.9]} p={[-0.8, 1.5, 2.1]} c={C.body} />
      <Part s={[0.7, 0.7, 0.9]} p={[0.35, 1.35, 2.1]} c={C.steelDark} m={0.7} r={0.4} />
      <Part s={[3.4, 0.06, 1.0]} p={[0, 2.06, 2.1]} c={C.steel} m={0.9} r={0.25} shadow={false} />
      {/* the reel of foil unwinds into the forming station */}
      <group ref={reel} position={[-1.95, 1.65, 2.1]}>
        <Rod r={0.5} h={0.4} p={[0, 0, 0]} rot={[Math.PI / 2, 0, 0]} c="#d8dde2" m={0.9} rough={0.2} />
        <Part s={[1.04, 0.1, 0.44]} p={[0, 0, 0]} c={C.dark} shadow={false} />
      </group>
      {/* cartoner, and the chute that puts cartons on the belt */}
      <Part s={[1.1, 1.3, 1.1]} p={[1.85, 0.65, 2.1]} {...PANEL} />
      <Part s={[0.5, 0.2, 1.2]} p={[1.85, 0.98, 0.95]} rot={[-0.25, 0, 0]} {...STEEL} />
      <Cabinet p={[-0.2, 0, 3.2]} />
    </>
  );
}

function Lab() {
  return (
    <>
      {/* a room off the line: samples come here, batches do not */}
      <Part s={[3.9, 0.04, 1.9]} p={[0, 0.02, 0]} c="#aeb7c0" m={0.1} r={0.7} shadow={false} />
      <Part s={[3.9, 1.0, 0.1]} p={[0, 0.5, -0.9]} {...PANEL} />
      <Part s={[3.9, 1.05, 0.06]} p={[0, 1.55, -0.9]} c={C.glass} m={0.6} r={0.1} />
      <Part s={[3.9, 0.1, 0.1]} p={[0, 2.13, -0.9]} {...PANEL} />
      <Part s={[0.1, 2.18, 1.9]} p={[1.9, 1.09, 0]} {...PANEL} />
      <Part s={[3.0, 0.9, 0.7]} p={[-0.3, 0.45, -0.45]} {...PANEL} />
      <Part s={[3.06, 0.06, 0.76]} p={[-0.3, 0.93, -0.45]} c={C.dark} m={0.4} r={0.5} />
      {/* chromatograph: a stack of modules and its screen */}
      {[0, 1, 2, 3].map((k) => <Part key={k} s={[0.5, 0.24, 0.5]} p={[-1.25, 1.09 + 0.26 * k, -0.45]} c="#e9edf1" m={0.2} r={0.5} />)}
      <Part s={[0.06, 0.3, 0.06]} p={[-0.6, 1.1, -0.5]} c={C.dark} />
      <Screen p={[-0.6, 1.42, -0.46]} w={0.5} h={0.34} />
      {/* dissolution tester: six vessels in a water bath under the drive head */}
      <Part s={[1.2, 0.34, 0.6]} p={[0.5, 1.13, -0.45]} c={C.glass} m={0.5} r={0.1} />
      {[0, 1, 2].flatMap((i) => [0, 1].map((j) => <Rod key={`${i}${j}`} r={0.03} h={0.34} p={[0.15 + 0.35 * i, 1.46, -0.6 + 0.3 * j]} c={C.steel} />))}
      <Part s={[1.2, 0.18, 0.6]} p={[0.5, 1.72, -0.45]} c={C.body} />
      <Part s={[0.1, 0.8, 0.1]} p={[1.14, 1.36, -0.2]} c={C.steelDark} />
      {/* sample trolley: bottles waiting for their test */}
      <Part s={[0.9, 0.7, 0.5]} p={[0.95, 0.35, 0.5]} {...STEEL} />
      {[-0.25, 0, 0.25].map((x) => <Cyl key={x} rt={0.08} rb={0.08} h={0.24} p={[0.95 + x, 0.82, 0.5]} c="#b8742a" m={0.1} rough={0.3} />)}
      <Cabinet p={[-1.5, 0, 0.55]} />
    </>
  );
}

function Warehouse() {
  const bays = [-1.4, 0.2];
  return (
    <>
      {/* racking: quarantine below, released above */}
      {[1.7, 2.7].flatMap((z) => [-2.2, -0.6, 1.0].map((x) => <Part key={`${x}${z}`} s={[0.1, 3.0, 0.1]} p={[x, 1.5, z]} c={C.bin} m={0.5} r={0.4} />))}
      {[1.7, 2.7].flatMap((z) => [0.16, 1.5, 2.84].map((y) => <Part key={`${y}${z}`} s={[3.3, 0.1, 0.1]} p={[-0.6, y, z]} c={C.yellow} m={0.25} r={0.5} />))}
      {bays.flatMap((x) => [0.67, 2.01].map((y) => <Part key={`${x}${y}`} s={[1.25, 0.9, 0.9]} p={[x, y, 2.2]} c={C.carton} m={0.05} r={0.85} />))}
      {/* a pallet made up for the next supply day */}
      <Part s={[1.2, 0.14, 1.0]} p={[-1.0, 0.07, 4.1]} c={C.wood} m={0.05} r={0.9} />
      <Part s={[1.1, 0.8, 0.9]} p={[-1.0, 0.54, 4.1]} c={C.carton} m={0.05} r={0.85} />
      <Cabinet p={[1.6, 0, 1.9]} />
    </>
  );
}

export const TABLET_MACHINES: Record<string, () => ReactElement> = {
  dispensing: Dispensing, granulation: Granulator, drying: Dryer, blending: Blender, compression: Press,
  coating: Coater, packing: Blister, qc: Lab, warehouse: Warehouse,
};
