"use client";

import dynamic from "next/dynamic";

const Twin = dynamic(() => import("@/components/Twin"), {
  ssr: false,
  loading: () => (
    <div className="flex h-dvh items-center justify-center bg-[#0a0f14] text-sm text-slate-400">Loading the plant…</div>
  ),
});

export default function Page() {
  return <Twin />;
}
