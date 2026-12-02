"use client";

// Placeholder machines for the fastener plant. A real .glb model listed in lib/models.ts replaces any of them.
import * as THREE from "three";
import { useEffect, useMemo, useRef, type ReactElement } from "react";
import { useFrame } from "@react-three/fiber";
import { useTwin } from "@/lib/store";
import { C, Cabinet, Part, Rod, glow } from "./kit";

/** Camera on a frame over the belt, with a ring light and a scan line. */
export function CameraGantry() {
  const bar = useRef<THREE.Mesh>(null);
  useFrame(({ clock }) => { if (bar.current) bar.current.position.x = 0.8 * Math.sin(clock.elapsedTime * 2.2); });
  return (
    <>
      {([[-0.95, -1.05], [0.95, -1.05], [-0.95, 1.05], [0.95, 1.05]] as [number, number][]).map(([x, z]) => (
        <Part key={`${x}${z}`} s={[0.2, 2.4, 0.2]} p={[x, 1.2, z]} c={C.steel} m={0.85} r={0.3} />
      ))}
      <Part s={[2.2, 0.2, 2.4]} p={[0, 2.5, 0]} c={C.bodyLight} />
      <Part s={[0.5, 0.36, 0.5]} p={[0, 2.22, 0]} c={C.dark} m={0.7} r={0.3} />
      <Rod r={0.13} h={0.22} p={[0, 1.96, 0]} c="#0b0e12" m={0.9} rough={0.15} />
      <mesh position={[0, 1.9, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.42, 0.045, 10, 40]} />
        <meshBasicMaterial color={glow("#dff3ff", 2.6)} toneMapped={false} />
      </mesh>
      <mesh ref={bar} position={[0, 1.36, 0]}>
        <boxGeometry args={[0.05, 0.03, 1.2]} />
        <meshBasicMaterial color={glow("#34d399", 3)} toneMapped={false} />
      </mesh>
    </>
  );
}

function WireStore() {
  const reel = useRef<THREE.Group>(null);
  useFrame((_, dt) => { if (reel.current) reel.current.rotation.z -= dt * 1.4; });
  return (
    <>
      <Part s={[4.7, 0.28, 1.9]} p={[0, 0.14, -2.7]} c={C.steelDark} m={0.7} r={0.4} />
      {[-1.5, 0, 1.5].map((x) => (
        <mesh key={x} position={[x, 1.36, -2.7]} castShadow receiveShadow>
          <torusGeometry args={[0.8, 0.28, 16, 44]} />
          <meshStandardMaterial color={C.wire} metalness={0.9} roughness={0.3} />
        </mesh>
      ))}
      {[-2.3, -0.75, 0.75, 2.3].map((x) => <Part key={x} s={[0.12, 2.6, 0.12]} p={[x, 1.3, -3.55]} c={C.yellow} m={0.25} r={0.5} />)}
      <Part s={[4.75, 0.12, 0.12]} p={[0, 2.6, -3.55]} c={C.yellow} m={0.25} r={0.5} />
      <Part s={[0.7, 1.25, 1.05]} p={[-2.0, 0.62, 0]} />
      <group ref={reel} position={[-2.0, 1.8, 0]}>
        <Rod r={0.62} h={0.5} p={[0, 0, 0]} rot={[Math.PI / 2, 0, 0]} c={C.wire} m={0.9} rough={0.3} />
        <Part s={[1.32, 0.14, 0.56]} p={[0, 0, 0]} c={C.dark} shadow={false} />
      </group>
      <Cabinet p={[1.6, 0, -1.2]} />
    </>
  );
}

function Header() {
  const ram = useRef<THREE.Group>(null);
  const fly = useRef<THREE.Group>(null);
  useFrame(({ clock }, dt) => {
    if (ram.current) ram.current.position.y = 1.98 + 0.2 * Math.abs(Math.sin(clock.elapsedTime * 6));
    if (fly.current) fly.current.rotation.z -= dt * 5;
  });
  return (
    <>
      <Part s={[2.8, 2.6, 0.85]} p={[0, 1.3, -1.38]} />
      <Part s={[2.8, 2.6, 0.85]} p={[0, 1.3, 1.38]} />
      <Part s={[2.8, 0.85, 3.6]} p={[0, 3.0, 0]} c={C.bodyLight} />
      <Part s={[2.84, 0.1, 3.64]} p={[0, 2.52, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      <group ref={ram} position={[0, 2, 0]}>
        <Part s={[1.0, 0.9, 0.9]} p={[0, 0, 0]} c={C.steel} m={0.9} r={0.28} />
      </group>
      <group ref={fly} position={[0, 1.75, 1.93]}>
        <Rod r={0.95} h={0.2} p={[0, 0, 0]} rot={[Math.PI / 2, 0, 0]} c={C.dark} m={0.75} rough={0.35} />
        <Part s={[1.76, 0.2, 0.24]} p={[0, 0, 0]} c={C.yellow} m={0.2} r={0.5} shadow={false} />
      </group>
      <Cabinet p={[-2.0, 0, 1.6]} />
    </>
  );
}

function Roller() {
  const a = useRef<THREE.Group>(null);
  const b = useRef<THREE.Group>(null);
  useFrame((_, dt) => {
    if (a.current) a.current.rotation.x += dt * 4;
    if (b.current) b.current.rotation.x -= dt * 4;
  });
  return (
    <>
      <Part s={[2.5, 1.95, 0.85]} p={[0, 0.98, -1.55]} />
      <Part s={[2.5, 1.95, 0.85]} p={[0, 0.98, 1.55]} />
      <Part s={[2.5, 0.36, 3.95]} p={[0, 2.26, 0]} c={C.bodyLight} />
      <Part s={[2.54, 0.1, 3.99]} p={[0, 2.03, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      {[{ ref: a, z: -0.8 }, { ref: b, z: 0.8 }].map(({ ref, z }) => (
        <group key={z} ref={ref} position={[0, 1.34, z]}>
          <Rod r={0.42} h={1.9} p={[0, 0, 0]} rot={[0, 0, Math.PI / 2]} m={0.95} rough={0.22} />
          <Part s={[1.9, 0.1, 0.1]} p={[0, 0.4, 0]} c={C.dark} shadow={false} />
        </group>
      ))}
      <Cabinet p={[-1.9, 0, 1.75]} />
    </>
  );
}

function Furnace() {
  return (
    <>
      <Part s={[5.0, 0.56, 2.95]} p={[0, 2.4, 0]} c={C.bodyLight} />
      <Part s={[5.0, 2.12, 0.56]} p={[0, 1.06, -1.2]} />
      <Part s={[5.0, 2.12, 0.56]} p={[0, 1.06, 1.2]} />
      <mesh position={[0, 1.5, 0]}>
        <boxGeometry args={[4.9, 1.2, 1.84]} />
        <meshBasicMaterial color={glow("#ff6a1a", 2.4)} toneMapped={false} />
      </mesh>
      <Part s={[5.04, 0.1, 2.99]} p={[0, 2.07, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      <Rod r={0.24} h={1.7} p={[-1.5, 3.5, -0.7]} />
      <Rod r={0.24} h={1.7} p={[1.5, 3.5, -0.7]} />
      <Rod r={0.09} h={4.7} p={[0, 2.86, 0.95]} rot={[0, 0, Math.PI / 2]} c="#b87333" m={0.9} rough={0.3} />
      <Cabinet p={[-1.7, 0, 1.75]} />
      <pointLight position={[3.0, 1.5, 0]} color="#ff7a2a" intensity={40} distance={11} decay={2} />
      <pointLight position={[-3.0, 1.5, 0]} color="#ff7a2a" intensity={30} distance={9} decay={2} />
    </>
  );
}

function Plating() {
  const hoist = useRef<THREE.Group>(null);
  const basket = useRef<THREE.Group>(null);
  const cable = useRef<THREE.Mesh>(null);
  useFrame(({ clock }) => {
    const c = (clock.elapsedTime * 0.2) % 3, i = Math.floor(c), f = c - i;
    const x0 = -1.7 + 1.7 * i, x1 = -1.7 + 1.7 * ((i + 1) % 3);
    let g = Math.min(1, Math.max(0, (f - 0.82) / 0.18)); g = g * g * (3 - 2 * g);
    const dip = Math.sin(Math.min(1, Math.max(0, (f - 0.08) / 0.66)) * Math.PI);
    if (hoist.current) hoist.current.position.x = x0 + (x1 - x0) * g;
    if (basket.current) basket.current.position.y = -0.95 - 0.8 * dip;
    if (cable.current) { cable.current.scale.y = 0.55 + 0.8 * dip; cable.current.position.y = -0.2 - (0.55 + 0.8 * dip) / 2; }
  });
  const liquids = ["#1fa3a8", "#2f7fc0", "#9fd2de"];
  return (
    <>
      {[-1.7, 0, 1.7].map((x, i) => (
        <group key={x} position={[x, 0, 2.45]}>
          <Part s={[1.5, 1.05, 1.7]} p={[0, 0.525, 0]} c={C.steelDark} m={0.75} r={0.35} />
          <mesh position={[0, 1.06, 0]}>
            <boxGeometry args={[1.3, 0.04, 1.5]} />
            <meshStandardMaterial color={liquids[i]} roughness={0.08} metalness={0.3} emissive={liquids[i]} emissiveIntensity={0.55} />
          </mesh>
        </group>
      ))}
      <Part s={[0.22, 3.3, 0.22]} p={[-2.95, 1.65, 2.45]} c={C.steel} m={0.8} r={0.35} />
      <Part s={[0.22, 3.3, 0.22]} p={[2.95, 1.65, 2.45]} c={C.steel} m={0.8} r={0.35} />
      <Part s={[6.15, 0.26, 0.32]} p={[0, 3.3, 2.45]} c={C.yellow} m={0.25} r={0.5} />
      <group ref={hoist} position={[0, 3.0, 2.45]}>
        <Part s={[0.55, 0.4, 0.55]} p={[0, 0, 0]} c={C.steel} m={0.85} r={0.3} />
        <mesh ref={cable} position={[0, -0.6, 0]}>
          <boxGeometry args={[0.05, 1, 0.05]} />
          <meshStandardMaterial color={C.dark} />
        </mesh>
        <group ref={basket} position={[0, -1, 0]}>
          <Part s={[0.82, 0.46, 0.62]} p={[0, 0, 0]} c={C.bin} m={0.5} r={0.4} />
        </group>
      </group>
      <Cabinet p={[-2.9, 0, 0.9]} />
    </>
  );
}

function Oven() {
  const on = useTwin((s) => s.moment !== 1);
  const light = useRef<THREE.PointLight>(null);
  const k = useRef(1);
  const hot = useMemo(() => new THREE.Color("#ff9a3a"), []);
  const cold = useMemo(() => new THREE.Color("#0b0e12"), []);
  const mat = useMemo(() => new THREE.MeshBasicMaterial({ toneMapped: false }), []);
  useEffect(() => () => mat.dispose(), [mat]);
  useFrame((_, dt) => {
    k.current += ((on ? 1 : 0) - k.current) * Math.min(1, dt * 2.5);
    mat.color.copy(cold).lerp(hot, k.current).multiplyScalar(1 + 1.2 * k.current);
    if (light.current) light.current.intensity = 28 * k.current;
  });
  return (
    <>
      <Part s={[4.4, 0.56, 2.95]} p={[0, 2.4, 0]} c={C.bodyLight} />
      <Part s={[4.4, 2.12, 0.56]} p={[0, 1.06, -1.2]} />
      <Part s={[4.4, 2.12, 0.56]} p={[0, 1.06, 1.2]} />
      <mesh position={[0, 1.5, 0]} material={mat}><boxGeometry args={[4.3, 1.2, 1.84]} /></mesh>
      <mesh position={[0, 1.5, -1.49]} material={mat}><boxGeometry args={[2.6, 0.34, 0.03]} /></mesh>
      <Part s={[4.44, 0.1, 2.99]} p={[0, 2.07, 0]} c={C.yellow} m={0.2} r={0.55} shadow={false} />
      <Rod r={0.2} h={1.3} p={[1.4, 3.3, 0.7]} />
      <Cabinet p={[-1.4, 0, -1.75]} />
      <pointLight ref={light} position={[0, 1.5, -2.3]} color="#ffa040" intensity={28} distance={9} decay={2} />
    </>
  );
}

function Inspect() {
  return (
    <>
      <CameraGantry />
      <Part s={[3.0, 2.1, 2.0]} p={[0, 1.05, 3.0]} c={C.body} />
      <Part s={[3.04, 0.12, 2.04]} p={[0, 2.16, 3.0]} c="#2f79b3" m={0.4} r={0.4} shadow={false} />
      <mesh position={[0, 1.3, 1.99]}>
        <planeGeometry args={[1.9, 0.8]} />
        <meshStandardMaterial color={C.glass} roughness={0.05} metalness={0.6} emissive="#38bdf8" emissiveIntensity={0.35} side={THREE.DoubleSide} />
      </mesh>
      <Part s={[0.9, 0.62, 0.9]} p={[1.85, 0.31, -1.4]} c="#a23a32" m={0.4} r={0.5} />
    </>
  );
}

export function Dispatch({ box = C.bin }: { box?: string }) {
  return (
    <>
      <Part s={[0.25, 0.5, 1.4]} p={[-0.25, 1.05, 0]} c={C.yellow} m={0.2} r={0.5} />
      {([[-1.7, 2.7], [0.25, 2.7]] as [number, number][]).map(([x, z]) => (
        <group key={x} position={[x, 0, z]}>
          <Part s={[1.75, 0.16, 1.3]} p={[0, 0.08, 0]} c={C.wood} m={0.05} r={0.85} radius={0.02} />
          {[0, 1].flatMap((i) => [0, 1].flatMap((j) => [0, 1].map((l) => (
            <Part key={`${i}${j}${l}`} s={[0.76, 0.44, 0.54]} p={[-0.4 + i * 0.8, 0.4 + l * 0.46, -0.3 + j * 0.6]} c={box} m={box === C.bin ? 0.5 : 0.05} r={box === C.bin ? 0.4 : 0.8} />
          ))))}
        </group>
      ))}
      <group position={[-3.3, 0, 4.2]}>
        <Part s={[2.3, 2.2, 4.6]} p={[0, 1.75, -0.6]} c="#7f8b97" m={0.4} r={0.45} />
        <Part s={[2.1, 1.6, 1.4]} p={[0, 1.4, 2.5]} c="#2f79b3" m={0.5} r={0.35} radius={0.12} />
        <mesh position={[0, 1.75, 3.21]}>
          <planeGeometry args={[1.8, 0.62]} />
          <meshStandardMaterial color={C.glass} roughness={0.05} metalness={0.7} />
        </mesh>
        {([[-1, -2.3], [1, -2.3], [-1, 0.1], [1, 0.1], [-1, 2.4], [1, 2.4]] as [number, number][]).map(([sx, z]) => (
          <Rod key={`${sx}${z}`} r={0.46} h={0.3} p={[sx * 1.1, 0.46, z]} rot={[0, 0, Math.PI / 2]} c="#0d1116" m={0.2} rough={0.8} />
        ))}
      </group>
    </>
  );
}

export const FASTENER_MACHINES: Record<string, () => ReactElement> = {
  wire: WireStore, heading: Header, rolling: Roller, furnace: Furnace, plating: Plating, oven: Oven, inspect: Inspect, dispatch: () => <Dispatch />,
};
