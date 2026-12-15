"use client";

// Maya's face: an original illustrated character that blinks, smiles, waves now and then, and moves her mouth while she talks.
export default function MayaAvatar({ size = 56, talking = false, wave = true }: { size?: number; talking?: boolean; wave?: boolean }) {
  return (
    <svg viewBox="0 0 120 120" width={size} height={size} aria-hidden className={`maya-avatar ${talking ? "is-talking" : ""} ${wave ? "can-wave" : ""}`}>
      <defs>
        <linearGradient id="maya-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#c084fc" /><stop offset="0.55" stopColor="#8b5cf6" /><stop offset="1" stopColor="#38bdf8" /></linearGradient>
        <linearGradient id="maya-top" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7c3aed" /><stop offset="1" stopColor="#5b21b6" /></linearGradient>
        <clipPath id="maya-clip"><circle cx="60" cy="60" r="58" /></clipPath>
      </defs>
      <circle cx="60" cy="60" r="58" fill="url(#maya-bg)" />
      <g clipPath="url(#maya-clip)">
        {/* hair behind */}
        <path d="M30 62 C26 30 46 16 62 17 C82 18 96 33 92 64 C91 80 88 92 84 100 L36 100 C32 90 30 76 30 62 Z" fill="#2b1b17" />
        {/* shoulders and top */}
        <path d="M22 120 C24 98 40 90 60 90 C80 90 96 98 98 120 Z" fill="url(#maya-top)" />
        <path d="M50 90 L60 100 L70 90" fill="none" stroke="#ede9fe" strokeWidth="2.5" strokeLinecap="round" />
        {/* neck */}
        <path d="M53 78 L53 90 Q60 95 67 90 L67 78 Z" fill="#e2a97f" />
        {/* face */}
        <ellipse cx="60" cy="58" rx="23" ry="26" fill="#f2c29b" />
        {/* fringe */}
        <path d="M37 52 C38 36 50 29 62 30 C73 31 82 38 83 50 C76 42 66 39 56 41 C48 43 42 47 37 52 Z" fill="#2b1b17" />
        {/* earrings */}
        <circle cx="37" cy="66" r="2.2" fill="#fbbf24" /><circle cx="83" cy="66" r="2.2" fill="#fbbf24" />
        {/* brows */}
        <path d="M45 49 Q50 46 55 48.5" fill="none" stroke="#2b1b17" strokeWidth="2" strokeLinecap="round" />
        <path d="M65 48.5 Q70 46 75 49" fill="none" stroke="#2b1b17" strokeWidth="2" strokeLinecap="round" />
        {/* eyes, with lids that blink */}
        <g className="maya-eyes">
          <ellipse cx="50" cy="56" rx="4.2" ry="4.6" fill="#fff" /><circle cx="50.6" cy="56.6" r="2.7" fill="#3b2418" /><circle cx="51.6" cy="55.4" r="0.9" fill="#fff" />
          <ellipse cx="70" cy="56" rx="4.2" ry="4.6" fill="#fff" /><circle cx="70.6" cy="56.6" r="2.7" fill="#3b2418" /><circle cx="71.6" cy="55.4" r="0.9" fill="#fff" />
        </g>
        <g className="maya-lids">
          <rect x="45" y="50.6" width="10" height="11" rx="4" fill="#f2c29b" />
          <rect x="65" y="50.6" width="10" height="11" rx="4" fill="#f2c29b" />
        </g>
        {/* bindi, nose, cheeks */}
        <circle cx="60" cy="47.5" r="1.3" fill="#be123c" />
        <path d="M60 58 Q58 64 61 65" fill="none" stroke="#c98b66" strokeWidth="1.4" strokeLinecap="round" />
        <circle cx="45" cy="66" r="4" fill="#f472b6" opacity="0.28" /><circle cx="75" cy="66" r="4" fill="#f472b6" opacity="0.28" />
        {/* smile; while talking a mouth opens and closes over it */}
        <path className="maya-smile" d="M51 69 Q60 77 69 69" fill="none" stroke="#9f1239" strokeWidth="2.2" strokeLinecap="round" />
        <ellipse className="maya-mouth" cx="60" cy="71" rx="5" ry="3.2" fill="#9f1239" />
        {/* waving hand */}
        <g className="maya-hand">
          <path d="M92 120 L88 96" stroke="#7c3aed" strokeWidth="9" strokeLinecap="round" />
          <g transform="translate(87 84)">
            <rect x="-6" y="-4" width="12" height="13" rx="5" fill="#f2c29b" />
            <rect x="-6" y="-13" width="3" height="11" rx="1.5" fill="#f2c29b" />
            <rect x="-2.4" y="-15" width="3" height="13" rx="1.5" fill="#f2c29b" />
            <rect x="1.2" y="-14" width="3" height="12" rx="1.5" fill="#f2c29b" />
            <rect x="4.6" y="-11" width="2.8" height="9" rx="1.4" fill="#f2c29b" />
            <rect x="-10" y="-2" width="7" height="3" rx="1.5" fill="#f2c29b" transform="rotate(-30 -6 0)" />
          </g>
        </g>
      </g>
    </svg>
  );
}
