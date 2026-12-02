"use client";

// Building blocks for the placeholder machines.
import * as THREE from "three";
import { RoundedBox } from "@react-three/drei";
import type { V3 } from "@/lib/plants";

export const C = {
  body: "#3b4756",
  bodyLight: "#5a6878",
  steel: "#93a1af",
  steelDark: "#2a333e",
  dark: "#171d25",
  belt: "#10151b",
  yellow: "#f2c230",
  wire: "#8b99a6",
  bin: "#2f79b3",
  wood: "#9b7648",
  glass: "#86b9d4",
  carton: "#a8845a",
  cover: "#7f8a96",
  red: "#a23a32",
  light: "#c3cad2",
  mid: "#8a95a2",
  green: "#1f9e7b",
};

export const glow = (hex: string, k: number) => new THREE.Color(hex).multiplyScalar(k);

export interface PartProps {
  s: V3; p: V3; c?: string; m?: number; r?: number; e?: string; ei?: number;
  radius?: number; rot?: V3; shadow?: boolean;
}
export function Part({ s, p, c = C.body, m = 0.55, r = 0.45, e, ei = 0, radius = 0.05, rot, shadow = true }: PartProps) {
  return (
    <RoundedBox args={s} radius={Math.min(radius, Math.min(...s) / 2.2)} smoothness={3} position={p} rotation={rot} castShadow={shadow} receiveShadow>
      <meshStandardMaterial color={c} metalness={m} roughness={r} emissive={e ?? "#000000"} emissiveIntensity={ei} />
    </RoundedBox>
  );
}

export function Rod({ r, h, p, rot, c = C.steel, m = 0.8, rough = 0.32 }: { r: number; h: number; p: V3; rot?: V3; c?: string; m?: number; rough?: number }) {
  return (
    <mesh position={p} rotation={rot} castShadow receiveShadow>
      <cylinderGeometry args={[r, r, h, 20]} />
      <meshStandardMaterial color={c} metalness={m} roughness={rough} />
    </mesh>
  );
}

export function Screen({ p, rot, w = 0.5, h = 0.32 }: { p: V3; rot?: V3; w?: number; h?: number }) {
  return (
    <mesh position={p} rotation={rot}>
      <planeGeometry args={[w, h]} />
      <meshBasicMaterial color={glow("#38bdf8", 1.5)} toneMapped={false} side={THREE.DoubleSide} />
    </mesh>
  );
}

export function Cabinet({ p }: { p: V3 }) {
  return (
    <group position={p}>
      <Part s={[0.75, 1.5, 0.42]} p={[0, 0.75, 0]} c={C.dark} m={0.6} r={0.4} />
      <Screen p={[0, 1.08, 0.215]} />
    </group>
  );
}

/** A cylinder or cone standing on its axis: rt and rb are the top and bottom radius. */
export function Cyl({ rt, rb, h, p, rot, c = C.steel, m = 0.8, rough = 0.32, seg = 24, e, ei = 0 }: {
  rt: number; rb: number; h: number; p: V3; rot?: V3; c?: string; m?: number; rough?: number; seg?: number; e?: string; ei?: number;
}) {
  return (
    <mesh position={p} rotation={rot} castShadow receiveShadow>
      <cylinderGeometry args={[rt, rb, h, seg]} />
      <meshStandardMaterial color={c} metalness={m} roughness={rough} emissive={e ?? "#000000"} emissiveIntensity={ei} />
    </mesh>
  );
}

export const smooth = (c: number, a: number, b: number) => {
  const t = Math.min(1, Math.max(0, (c - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
