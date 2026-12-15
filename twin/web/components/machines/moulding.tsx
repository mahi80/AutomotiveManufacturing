"use client";

// Placeholder machines for the moulding plant. A real .glb model listed in lib/models.ts replaces any of them.
import * as THREE from "three";
import { useRef, type ReactElement } from "react";
import { useFrame } from "@react-three/fiber";
import { useTwin } from "@/lib/store";
import { CameraGantry, Dispatch } from "./fasteners";
import { SX } from "@/lib/plants";
import { C, Cabinet, Cyl, Part, Rod, Screen, glow, smooth } from "./kit";

const HALF = Math.PI / 2;

function Pallet({ p, w = 1.3, d = 1.1 }: { p: [number, number, number]; w?: number; d?: number }) {
  return <Part s={[w, 0.16, d]} p={[p[0], 0.08, p[2]]} c={C.wood} m={0.05} r={0.85} radius={0.02} />;
}

function Octabin({ x, z, open = false }: { x: number; z: number; open?: boolean }) {
  return (
    <group position={[x, 0, z]}>
      <Pallet p={[0, 0, 0]} w={1.35} d={1.35} />
      <Cyl rt={0.64} rb={0.64} h={1.3} p={[0, 0.81, 0]} c="#d8d2c4" m={0.02} rough={0.85} seg={8} />
      <Cyl rt={0.66} rb={0.66} h={0.07} p={[0, 0.42, 0]} c="#2f79b3" m={0.3} rough={0.5} seg={8} />
      <Cyl rt={0.66} rb={0.66} h={0.07} p={[0, 1.2, 0]} c="#2f79b3" m={0.3} rough={0.5} seg={8} />
      {open ? <Cyl rt={0.56} rb={0.56} h={0.05} p={[0, 1.45, 0]} c="#1b1f25" m={0.1} rough={0.7} seg={8} /> : <Cyl rt={0.66} rb={0.66} h={0.06} p={[0, 1.49, 0]} c="#c9c2b2" m={0.02} rough={0.9} seg={8} />}
    </group>
  );
}

function ResinStore() {
  return (
    <>
      <Octabin x={0.1} z={0} open />
      <Octabin x={-1.6} z={-1.7} />
      <Octabin x={0} z={-1.9} />
      <group position={[1.75, 0, -1.6]}>
        <Pallet p={[0, 0, 0]} />
        {[0, 1, 2, 3].flatMap((l) => [0, 1].map((i) => (
          <Part key={`${l}${i}`} s={[0.6, 0.2, 0.95]} p={[-0.31 + i * 0.62, 0.27 + l * 0.21, l % 2 ? 0.03 : -0.03]} c="#e6e0d2" m={0.02} r={0.9} radius={0.08} />
        )))}
      </group>
      {[-2.4, -0.8, 0.8, 2.4].map((x) => <Part key={x} s={[0.12, 2.9, 0.12]} p={[x, 1.45, -3.5]} c={C.yellow} m={0.25} r={0.5} />)}
      <Part s={[4.95, 0.12, 0.9]} p={[0, 1.7, -3.5]} c={C.yellow} m={0.25} r={0.5} />
      <Part s={[4.95, 0.12, 0.12]} p={[0, 2.9, -3.5]} c={C.yellow} m={0.25} r={0.5} />
      {[-1.6, 0, 1.6].map((x) => <Cyl key={x} rt={0.5} rb={0.5} h={0.95} p={[x, 2.24, -3.5]} c="#d8d2c4" m={0.02} rough={0.85} seg={8} />)}
      {/* suction lance and the pipe that carries granules to the dryer */}
      <Rod r={0.055} h={2.85} p={[0.1, 2.78, 0]} />
      <Part s={[0.34, 0.5, 0.34]} p={[0.1, 1.55, 0]} c={C.steelDark} m={0.7} r={0.4} />
      <Cabinet p={[2.0, 0, 0.9]} />
    </>
  );
}

function Dryer() {
  return (
    <>
      {([[-0.62, -0.62], [0.62, -0.62], [-0.62, 0.62], [0.62, 0.62]] as [number, number][]).map(([x, z]) => (
        <Part key={`${x}${z}`} s={[0.12, 2.0, 0.12]} p={[x, 1.0, z]} c={C.steel} m={0.85} r={0.3} />
      ))}
      <Part s={[1.5, 0.1, 1.5]} p={[0, 1.95, 0]} c={C.steelDark} m={0.7} r={0.4} />
      <Cyl rt={0.82} rb={0.82} h={1.6} p={[0, 2.8, 0]} c="#aab4bf" m={0.85} rough={0.28} />
      <Cyl rt={0.82} rb={0.16} h={0.85} p={[0, 1.58, 0]} c="#aab4bf" m={0.85} rough={0.28} />
      <Cyl rt={0.845} rb={0.845} h={0.1} p={[0, 2.35, 0]} c={C.yellow} m={0.2} rough={0.55} />
      <Cyl rt={0.845} rb={0.845} h={0.1} p={[0, 3.3, 0]} c={C.yellow} m={0.2} rough={0.55} />
      <Cyl rt={0.5} rb={0.82} h={0.22} p={[0, 3.71, 0]} c="#aab4bf" m={0.85} rough={0.28} />
      <Cyl rt={0.3} rb={0.3} h={0.5} p={[0, 4.05, 0]} c={C.bodyLight} m={0.6} rough={0.4} />
      {/* hot-air unit */}
      <Part s={[1.0, 1.7, 0.9]} p={[1.5, 0.85, 0.45]} c={C.light} m={0.25} r={0.5} />
      <Screen p={[1.5, 1.3, 0.905]} w={0.46} h={0.3} />
      <Rod r={0.085} h={1.25} p={[0.98, 2.0, 0.35]} rot={[0, 0, 0.95]} c={C.dark} m={0.3} rough={0.7} />
      <Rod r={0.085} h={0.9} p={[1.02, 1.2, 0.2]} rot={[0, 0, 1.25]} c={C.dark} m={0.3} rough={0.7} />
    </>
  );
}

function Press() {
  const platen = useRef<THREE.Group>(null);
  const carriage = useRef<THREE.Group>(null);
  const arm = useRef<THREE.Group>(null);
  const held = useRef<THREE.Group>(null);
  useFrame(({ clock }) => {
    const c = (clock.elapsedTime % 4.4) / 4.4; // one moulding cycle, speeded up
    const open = smooth(c, 0.4, 0.5) - smooth(c, 0.9, 0.98);
    const reach = smooth(c, 0.5, 0.58) - smooth(c, 0.62, 0.7);
    const travel = smooth(c, 0.7, 0.84) - smooth(c, 0.92, 1);
    const put = smooth(c, 0.84, 0.88) - smooth(c, 0.89, 0.93);
    if (platen.current) platen.current.position.x = 0.85 * open;
    if (carriage.current) carriage.current.position.x = 1.02 + 3.5 * travel;
    if (arm.current) arm.current.position.y = -1.0 * reach - 1.85 * put;
    if (held.current) held.current.visible = c > 0.6 && c < 0.885;
  });
  return (
    // drawn a little larger than the other machines: the press is what this plant is about
    <group scale={1.18}>
      <Part s={[7.4, 0.95, 1.7]} p={[0, 0.475, 0]} c={C.light} m={0.25} r={0.5} />
      <Part s={[7.44, 0.09, 1.74]} p={[0, 0.62, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      {/* injection unit */}
      <Part s={[2.1, 0.85, 1.25]} p={[-2.6, 1.4, 0]} c={C.green} m={0.25} r={0.45} />
      <Part s={[0.5, 1.05, 1.05]} p={[-3.45, 1.47, 0]} c={C.dark} m={0.6} r={0.4} />
      <Rod r={0.2} h={1.4} p={[-0.95, 1.5, 0]} rot={[0, 0, HALF]} m={0.9} rough={0.25} />
      {[-1.4, -1.0, -0.6].map((x) => <Cyl key={x} rt={0.255} rb={0.255} h={0.2} p={[x, 1.5, 0]} rot={[0, 0, HALF]} c="#b87333" m={0.85} rough={0.3} e="#ff6a1a" ei={0.35} />)}
      <Cyl rt={0.52} rb={0.14} h={0.75} p={[-1.85, 2.2, 0]} c="#aab4bf" m={0.85} rough={0.28} />
      <Cyl rt={0.3} rb={0.3} h={0.5} p={[-1.85, 2.82, 0]} c={C.bodyLight} m={0.6} rough={0.4} />
      {/* clamp: fixed platen, mould, moving platen, tie bars */}
      <Part s={[0.36, 2.0, 2.0]} p={[-0.1, 1.95, 0]} c={C.mid} m={0.45} r={0.45} />
      <Part s={[0.5, 1.25, 1.35]} p={[0.33, 1.95, 0]} c={C.steel} m={0.92} r={0.26} />
      <group ref={platen}>
        <Part s={[0.5, 1.25, 1.35]} p={[0.84, 1.95, 0]} c={C.steel} m={0.92} r={0.26} />
        <Part s={[0.36, 2.0, 2.0]} p={[1.27, 1.95, 0]} c={C.mid} m={0.45} r={0.45} />
        <Rod r={0.24} h={1.5} p={[2.2, 1.95, 0]} rot={[0, 0, HALF]} m={0.95} rough={0.2} />
      </group>
      <Part s={[0.45, 2.0, 2.0]} p={[3.35, 1.95, 0]} c={C.green} m={0.25} r={0.45} />
      {([[1.2, -0.78], [1.2, 0.78], [2.7, -0.78], [2.7, 0.78]] as [number, number][]).map(([y, z]) => (
        <Rod key={`${y}${z}`} r={0.07} h={3.5} p={[1.62, y, z]} rot={[0, 0, HALF]} m={0.95} rough={0.2} />
      ))}
      {/* guard frame with a tinted window on the operator side */}
      {([[-0.25, 1.1], [2.25, 1.1], [-0.25, -1.1], [2.25, -1.1]] as [number, number][]).map(([x, z]) => (
        <Part key={`${x}${z}`} s={[0.07, 1.95, 0.07]} p={[x, 2.0, z]} c={C.yellow} m={0.2} r={0.5} shadow={false} />
      ))}
      <Part s={[2.57, 0.07, 0.07]} p={[1.0, 2.98, 1.1]} c={C.yellow} m={0.2} r={0.5} shadow={false} />
      <Part s={[2.57, 0.07, 0.07]} p={[1.0, 2.98, -1.1]} c={C.yellow} m={0.2} r={0.5} shadow={false} />
      <mesh position={[1.0, 2.0, 1.1]}>
        <planeGeometry args={[2.43, 1.84]} />
        <meshStandardMaterial color={C.glass} transparent opacity={0.16} roughness={0.05} metalness={0.5} depthWrite={false} side={THREE.DoubleSide} />
      </mesh>
      <Cabinet p={[-1.05, 0, 1.3]} />
      {/* take-out robot */}
      <Part s={[0.22, 3.0, 0.22]} p={[3.75, 2.45, -0.95]} c={C.light} m={0.25} r={0.5} />
      <Part s={[4.6, 0.2, 0.24]} p={[2.5, 3.95, -0.95]} c={C.light} m={0.25} r={0.5} />
      <group ref={carriage} position={[1.02, 0, 0]}>
        <Part s={[0.34, 0.3, 0.4]} p={[0, 3.95, -0.95]} c={C.yellow} m={0.25} r={0.5} />
        <Part s={[0.16, 0.14, 1.15]} p={[0, 3.95, -0.4]} c={C.light} m={0.25} r={0.5} />
        <group ref={arm}>
          <Rod r={0.05} h={1.2} p={[0, 3.4, 0]} />
          <Part s={[0.5, 0.06, 0.34]} p={[0, 2.8, 0]} c={C.dark} m={0.6} r={0.4} shadow={false} />
          <group ref={held} visible={false}>
            <Part s={[0.62, 0.07, 0.36]} p={[0, 2.73, 0]} c={C.cover} m={0.1} r={0.6} radius={0.02} />
          </group>
        </group>
      </group>
      {/* granulator and scrap bin */}
      <Part s={[0.85, 1.0, 0.85]} p={[2.5, 0.5, 1.75]} c={C.light} m={0.25} r={0.5} />
      <Cyl rt={0.46} rb={0.26} h={0.45} p={[2.5, 1.22, 1.75]} c="#aab4bf" m={0.85} rough={0.3} />
      <Part s={[0.9, 0.62, 0.9]} p={[3.6, 0.31, 1.75]} c={C.red} m={0.4} r={0.5} />
    </group>
  );
}

function CameraCell() {
  const flash = useRef<THREE.MeshBasicMaterial>(null);
  const spike = useTwin((s) => s.moment === 1);
  useFrame(({ clock }) => {
    const on = spike && Math.sin(clock.elapsedTime * 5) > 0.2;
    flash.current?.color.set(on ? "#ef4444" : "#34d399").multiplyScalar(on ? 3 : 1.6);
  });
  return (
    <>
      <CameraGantry />
      {/* reject chute and bin */}
      <Part s={[0.75, 0.06, 1.15]} p={[0.35, 0.62, -1.25]} rot={[0.42, 0, 0]} c={C.steel} m={0.9} r={0.25} />
      <Part s={[1.0, 0.66, 1.0]} p={[0.35, 0.33, -2.15]} c={C.red} m={0.4} r={0.5} />
      <Part s={[0.2, 0.22, 0.34]} p={[0.35, 1.02, 0.86]} c={C.yellow} m={0.25} r={0.5} />
      <Cabinet p={[1.75, 0, 1.55]} />
      <mesh position={[0.95, 2.72, 1.05]}>
        <boxGeometry args={[0.16, 0.16, 0.16]} />
        <meshBasicMaterial ref={flash} toneMapped={false} />
      </mesh>
    </>
  );
}

function ClipFitting() {
  const ram = useRef<THREE.Group>(null);
  const bowl = useRef<THREE.Group>(null);
  useFrame(({ clock }, dt) => {
    if (ram.current) ram.current.position.y = -0.55 * Math.pow(Math.max(0, Math.sin(clock.elapsedTime * 3.2)), 4);
    if (bowl.current) bowl.current.rotation.y += dt * 1.6;
  });
  return (
    <>
      <Part s={[0.6, 2.9, 0.7]} p={[0, 1.45, -1.3]} c={C.light} m={0.25} r={0.5} />
      <Part s={[0.8, 0.62, 1.75]} p={[0, 3.05, -0.55]} c={C.green} m={0.25} r={0.45} />
      <Part s={[0.84, 0.1, 1.79]} p={[0, 2.72, -0.55]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      <group ref={ram}>
        <Rod r={0.13} h={1.1} p={[0, 2.2, 0]} m={0.95} rough={0.2} />
        <Part s={[0.66, 0.1, 0.44]} p={[0, 1.6, 0]} c={C.steel} m={0.9} r={0.25} />
      </group>
      {/* bowl feeder for the metal clips */}
      <Part s={[0.55, 1.15, 0.55]} p={[1.45, 0.575, -1.3]} c={C.steelDark} m={0.7} r={0.4} />
      <group ref={bowl} position={[1.45, 1.32, -1.3]}>
        <Cyl rt={0.52} rb={0.4} h={0.34} p={[0, 0, 0]} c="#aab4bf" m={0.9} rough={0.25} />
        <Part s={[0.5, 0.05, 0.08]} p={[0, 0.18, 0]} c={C.dark} shadow={false} />
      </group>
      {/* light curtain on the operator side */}
      <Part s={[0.1, 1.9, 0.1]} p={[-1.05, 0.95, 0.95]} c={C.yellow} m={0.2} r={0.5} />
      <Part s={[0.1, 1.9, 0.1]} p={[1.05, 0.95, 0.95]} c={C.yellow} m={0.2} r={0.5} />
      <Cabinet p={[-1.9, 0, 1.55]} />
    </>
  );
}

function FinalCheck() {
  const probe = useRef<THREE.Group>(null);
  useFrame(({ clock }) => {
    const t = clock.elapsedTime;
    if (probe.current) probe.current.position.set(0.55 * Math.sin(t * 0.9), 0.06 * Math.sin(t * 3.6), 0.3 * Math.sin(t * 0.63));
  });
  return (
    <>
      {/* measuring machine on a granite table */}
      <Part s={[1.9, 0.75, 1.4]} p={[0, 0.375, 2.5]} c={C.light} m={0.25} r={0.5} />
      <Part s={[2.1, 0.3, 1.6]} p={[0, 0.9, 2.5]} c="#2b3037" m={0.2} r={0.25} radius={0.02} />
      <Part s={[0.16, 1.25, 0.2]} p={[-0.95, 1.67, 2.5]} c={C.light} m={0.25} r={0.5} />
      <Part s={[0.16, 1.25, 0.2]} p={[0.95, 1.67, 2.5]} c={C.light} m={0.25} r={0.5} />
      <Part s={[2.1, 0.22, 0.26]} p={[0, 2.38, 2.5]} c={C.light} m={0.25} r={0.5} />
      <group ref={probe}>
        <Part s={[0.26, 0.34, 0.3]} p={[0, 2.38, 2.68]} c="#2f79b3" m={0.4} r={0.4} />
        <Rod r={0.03} h={0.95} p={[0, 1.75, 2.68]} m={0.95} rough={0.2} />
        <mesh position={[0, 1.26, 2.68]}>
          <sphereGeometry args={[0.045, 14, 14]} />
          <meshBasicMaterial color={glow("#ef4444", 2.4)} toneMapped={false} />
        </mesh>
      </group>
      <Part s={[0.62, 0.07, 0.36]} p={[0, 1.09, 2.68]} c={C.cover} m={0.1} r={0.6} radius={0.02} />
      {/* weighing bench */}
      <Part s={[1.2, 0.9, 0.8]} p={[-2.25, 0.45, 2.5]} c={C.steelDark} m={0.7} r={0.4} />
      <Part s={[0.42, 0.08, 0.42]} p={[-2.4, 0.94, 2.5]} c={C.steel} m={0.9} r={0.25} />
      <Screen p={[-1.95, 1.12, 2.5]} rot={[-0.5, 0, 0]} w={0.34} h={0.22} />
      {/* rack where lots wait 24 hours before the check */}
      {([[1.6, 2.15], [3.1, 2.15], [1.6, 2.95], [3.1, 2.95]] as [number, number][]).map(([x, z]) => (
        <Part key={`${x}${z}`} s={[0.08, 2.5, 0.08]} p={[x, 1.25, z]} c={C.steel} m={0.85} r={0.3} />
      ))}
      {[0.45, 1.25, 2.05].map((y) => (
        <group key={y}>
          <Part s={[1.62, 0.06, 0.92]} p={[2.35, y, 2.55]} c={C.steelDark} m={0.7} r={0.4} />
          <Part s={[0.62, 0.4, 0.6]} p={[1.98, y + 0.24, 2.55]} c={C.bin} m={0.5} r={0.4} />
          <Part s={[0.62, 0.4, 0.6]} p={[2.72, y + 0.24, 2.55]} c={C.bin} m={0.5} r={0.4} />
        </group>
      ))}
      <Cabinet p={[-0.2, 0, -1.6]} />
    </>
  );
}

function ToolRoom() {
  return (
    <>
      <Part s={[5.4, 0.03, 2.5]} p={[-0.3, 0.015, 0]} c="#1a2129" m={0.1} r={0.8} radius={0.01} shadow={false} />
      {/* bench with an opened mould: four cavities in each half */}
      <Part s={[2.7, 0.85, 1.15]} p={[-0.7, 0.425, 0]} c={C.steelDark} m={0.7} r={0.4} />
      <Part s={[2.8, 0.08, 1.25]} p={[-0.7, 0.89, 0]} c={C.wood} m={0.05} r={0.8} radius={0.02} />
      {[-1.25, -0.15].map((x) => (
        <group key={x} position={[x, 0, 0]}>
          <Part s={[0.85, 0.42, 0.95]} p={[0, 1.14, 0]} c={C.steel} m={0.92} r={0.26} />
          {([[-0.2, -0.23], [0.2, -0.23], [-0.2, 0.23], [0.2, 0.23]] as [number, number][]).map(([cx, cz]) => (
            <Part key={`${cx}${cz}`} s={[0.28, 0.03, 0.32]} p={[cx, 1.356, cz]} c="#0e1318" m={0.6} r={0.35} radius={0.02} shadow={false} />
          ))}
        </group>
      ))}
      {/* gantry crane for lifting moulds */}
      <Part s={[0.14, 3.2, 0.14]} p={[-2.45, 1.6, 0]} c={C.yellow} m={0.25} r={0.5} />
      <Part s={[0.14, 3.2, 0.14]} p={[1.05, 1.6, 0]} c={C.yellow} m={0.25} r={0.5} />
      <Part s={[3.7, 0.2, 0.22]} p={[-0.7, 3.2, 0]} c={C.yellow} m={0.25} r={0.5} />
      <Part s={[0.42, 0.3, 0.32]} p={[-1.25, 2.95, 0]} c={C.steel} m={0.85} r={0.3} />
      <Rod r={0.02} h={1.0} p={[-1.25, 2.3, 0]} c={C.dark} />
      <Part s={[0.12, 0.14, 0.06]} p={[-1.25, 1.76, 0]} c={C.yellow} m={0.25} r={0.5} shadow={false} />
      {/* tool cabinet and a spare mould */}
      <Part s={[0.95, 1.45, 0.55]} p={[1.85, 0.725, -0.55]} c={C.red} m={0.4} r={0.5} />
      {[0.4, 0.75, 1.1].map((y) => <Part key={y} s={[0.8, 0.03, 0.02]} p={[1.85, y, -0.265]} c={C.steel} m={0.9} r={0.25} shadow={false} />)}
      <Part s={[1.1, 0.16, 1.0]} p={[1.9, 0.08, 0.65]} c={C.wood} m={0.05} r={0.85} radius={0.02} />
      <Part s={[0.85, 0.7, 0.75]} p={[1.9, 0.51, 0.65]} c={C.steel} m={0.92} r={0.26} />
    </>
  );
}

/** Pipes that carry granules from the store to the dryer and on to the press. World positions. */
// Pipes are drawn at SX = 1; each end moves with the station it belongs to (resin store, dryer, press).
const ANCHORS = [-10.5, -5.2, 2.0];
const mx = (x: number) => { const a = ANCHORS.reduce((b, c) => (Math.abs(c - x) < Math.abs(b - x) ? c : b)); return x + a * (SX - 1); };
function Run({ c, h, y }: { c: number; h: number; y: number }) {
  const a = mx(c - h / 2), b = mx(c + h / 2);
  return <Rod r={0.055} h={b - a} p={[(a + b) / 2, y, -5]} rot={[0, 0, HALF]} />;
}

export function MouldingPipes() {
  return (
    <group>
      <Run c={-7.75} h={5.3} y={4.2} />
      <Rod r={0.055} h={3.15} p={[mx(-4.3), 2.575, -5]} />
      <Run c={-2.24} h={4.12} y={4.15} />
      <Rod r={0.055} h={0.55} p={[mx(-0.18), 3.875, -5]} />
      <Run c={-4.72} h={0.9} y={1.02} />
    </group>
  );
}

export const MOULDING_MACHINES: Record<string, () => ReactElement> = {
  resin: ResinStore, dryer: Dryer, press: Press, camera: CameraCell, assembly: ClipFitting, inspect: FinalCheck,
  dispatch: () => <Dispatch box={C.carton} />, toolroom: ToolRoom,
};
