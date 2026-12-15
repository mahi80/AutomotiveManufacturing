"use client";

// The deployment section of the architecture view: plant site on the left, the customer's cloud account on the right.
import * as THREE from "three";
import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { Html } from "@react-three/drei";
import { CLINKS, CLINK_COLOR, CLOUDS, CNODES, CZ, ZONES, type CloudId, type CloudLink, type CloudNode } from "@/lib/cloud";
import { CloudIcon } from "./CloudIcons";

const glow = (hex: string, k: number) => new THREE.Color(hex).multiplyScalar(k);
const NODE = Object.fromEntries(CNODES.map((n) => [n.id, n])) as Record<string, CloudNode>;

function Outline({ x, z, w, d, color, k = 1.6, fill = 0.05 }: { x: number; z: number; w: number; d: number; color: string; k?: number; fill?: number }) {
  return (
    <group position={[x, 0.03, z]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[w, d]} /><meshBasicMaterial color={color} transparent opacity={fill} /></mesh>
      {([[0, -d / 2, w, 0.07], [0, d / 2, w, 0.07], [-w / 2, 0, 0.07, d], [w / 2, 0, 0.07, d]] as [number, number, number, number][]).map(([px, pz, sx, sz], i) => (
        <mesh key={i} position={[px, 0.01, pz]}><boxGeometry args={[sx, 0.02, sz]} /><meshBasicMaterial color={glow(color, k)} toneMapped={false} /></mesh>
      ))}
    </group>
  );
}

function Tile({ n, cloud, color, on, faded, pick }: { n: CloudNode; cloud: CloudId; color: string; on: boolean; faded: boolean; pick: (id: string) => void }) {
  const s = n.services[cloud];
  const ring = useRef<THREE.Mesh>(null);
  useFrame(({ clock }) => { if (ring.current) ring.current.rotation.z = clock.elapsedTime * 0.4; });
  return (
    <group position={[n.x, 0, n.z]}
      onClick={(e) => { if (e.delta > 6) return; e.stopPropagation(); pick(n.id); }}
      onPointerOver={() => { document.body.style.cursor = "pointer"; }} onPointerOut={() => { document.body.style.cursor = "auto"; }}>
      <mesh position={[0, 0.12, 0]}>
        <cylinderGeometry args={[1.05, 1.15, 0.24, 6]} />
        <meshStandardMaterial color="#111a25" metalness={0.7} roughness={0.35} />
      </mesh>
      <mesh ref={ring} position={[0, 0.26, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.9, 1.0, 6]} />
        <meshBasicMaterial color={glow(color, on ? 3 : faded ? 0.5 : 1.6)} toneMapped={false} />
      </mesh>
      <Html position={[0, 1.15, 0]} center zIndexRange={[20, 0]}>
        <button type="button" onClick={() => pick(n.id)} className={`cloud-card ${on ? "is-on" : ""} ${faded ? "is-faded" : ""}`} style={{ ["--c" as string]: color }}>
          <span className="cloud-card-icon"><CloudIcon k={s.icon} size={28} /></span>
          <span className="cloud-card-text"><b>{s.name}</b><i>{s.note}</i></span>
        </button>
      </Html>
    </group>
  );
}

function curve(l: CloudLink) {
  const a = NODE[l.from], b = NODE[l.to];
  const A = new THREE.Vector3(a.x, 0.45, a.z), B = new THREE.Vector3(b.x, 0.45, b.z);
  const mid = A.clone().lerp(B, 0.5).setY(0.45 + Math.min(2.2, A.distanceTo(B) * 0.12));
  return new THREE.QuadraticBezierCurve3(A, mid, B);
}

function Flow({ l, on, faded }: { l: CloudLink; on: boolean; faded: boolean }) {
  const c = useMemo(() => curve(l), [l]);
  const tube = useMemo(() => new THREE.TubeGeometry(c, 48, 0.04, 8, false), [c]);
  useEffect(() => () => tube.dispose(), [tube]);
  const ref = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const n = 4, color = CLINK_COLOR[l.kind];
  useFrame(({ clock }) => {
    const m = ref.current;
    if (!m) return;
    for (let i = 0; i < n; i++) {
      const t = (clock.elapsedTime * 0.22 * (on ? 1.6 : 1) + i / n) % 1;
      dummy.position.copy(c.getPointAt(t));
      dummy.scale.setScalar(faded ? 0.0001 : 0.5 + 0.5 * Math.sin(Math.PI * t));
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
    }
    m.instanceMatrix.needsUpdate = true;
  });
  const mid = useMemo(() => c.getPointAt(0.5), [c]);
  return (
    <group>
      <mesh geometry={tube}><meshBasicMaterial color={glow(color, on ? 1.8 : faded ? 0.15 : 0.55)} toneMapped={false} /></mesh>
      <instancedMesh ref={ref} args={[undefined, undefined, n]} frustumCulled={false}>
        <sphereGeometry args={[0.13, 12, 12]} />
        <meshBasicMaterial color={glow(color, on ? 4 : 2.4)} toneMapped={false} />
      </instancedMesh>
      {on && (
        <Html position={[mid.x, mid.y + 0.4, mid.z]} center zIndexRange={[30, 10]} style={{ pointerEvents: "none" }}>
          <div className="arch-flow" style={{ color, borderColor: color }}>{l.label}</div>
        </Html>
      )}
    </group>
  );
}

export default function CloudScene({ cloud, picked, pick }: { cloud: CloudId; picked: string | null; pick: (id: string) => void }) {
  const cl = CLOUDS.find((c) => c.id === cloud)!;
  const links = picked ? new Set(CLINKS.filter((l) => l.from === picked || l.to === picked).map((l) => `${l.from}>${l.to}`)) : null;
  const near = picked ? new Set([picked, ...CLINKS.filter((l) => l.from === picked || l.to === picked).flatMap((l) => [l.from, l.to])]) : null;
  const site = ZONES[0], first = ZONES[1], last = ZONES[ZONES.length - 1];
  const cx0 = first.x - first.w / 2 - 0.5, cx1 = last.x + last.w / 2 + 0.5;
  return (
    <group>
      {/* plant site */}
      <Outline x={site.x} z={CZ} w={site.w} d={19.5} color="#f59e0b" />
      <Html position={[site.x, 0.1, CZ + 10.6]} center zIndexRange={[5, 0]} style={{ pointerEvents: "none" }}>
        <div className="arch-layer"><b>Plant site</b><span>On premises</span></div>
      </Html>
      {/* the customer's cloud account, and its zones */}
      <Outline x={(cx0 + cx1) / 2} z={CZ} w={cx1 - cx0} d={21.5} color={cl.color} k={2.2} fill={0.035} />
      <Html position={[(cx0 + cx1) / 2, 0.1, CZ - 11.6]} center zIndexRange={[5, 0]} style={{ pointerEvents: "none" }}>
        <div className="cloud-account" style={{ borderColor: cl.color }}><b style={{ color: cl.color }}>{cl.label}</b><span>{cl.account}</span></div>
      </Html>
      {ZONES.slice(1).map((z) => (
        <group key={z.id}>
          <Outline x={z.x} z={CZ} w={z.w} d={19.5} color="#94a3b8" k={0.7} fill={0.02} />
          <Html position={[z.x, 0.1, CZ + 10.6]} center zIndexRange={[5, 0]} style={{ pointerEvents: "none" }}>
            <div className="arch-layer"><b>{z.title}</b></div>
          </Html>
        </group>
      ))}
      <Html position={[(site.x + first.x) / 2, 0.1, CZ + 9.2]} center zIndexRange={[25, 0]} style={{ pointerEvents: "none" }}>
        <div className="arch-flow" style={{ color: "#e2e8f0", borderColor: "#64748b" }}>{cl.link}</div>
      </Html>
      {CLINKS.map((l) => {
        const k = `${l.from}>${l.to}`;
        return <Flow key={k} l={l} on={links?.has(k) ?? false} faded={links !== null && !links.has(k)} />;
      })}
      {CNODES.map((n) => (
        <Tile key={n.id} n={n} cloud={cloud} color={n.zone === "site" ? "#f59e0b" : cl.color} on={picked === n.id} faded={near !== null && !near.has(n.id)} pick={pick} />
      ))}
    </group>
  );
}
