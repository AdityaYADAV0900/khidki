import React from 'react';

export default function WinterScene() {
  return (
    <svg
      className="winter-scene-bg"
      viewBox="0 0 1440 900"
      preserveAspectRatio="xMidYMax slice"
      aria-hidden="true"
    >
      <defs>
        <radialGradient id="moonGlow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#E2E8F0" stopOpacity="0.9" />
          <stop offset="40%" stopColor="#93C5FD" stopOpacity="0.22" />
          <stop offset="100%" stopColor="#0A1429" stopOpacity="0" />
        </radialGradient>
        <radialGradient id="houseWarmGlow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#F59E0B" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#F59E0B" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* Moon & cold night sky glow */}
      <circle cx="1140" cy="180" r="190" fill="url(#moonGlow)" />
      <circle cx="1140" cy="180" r="36" fill="#F1F5F9" opacity="0.9" />

      {/* Distant snow mountains */}
      <path d="M0 640 L260 470 L520 600 L820 440 L1140 590 L1440 460 L1440 900 L0 900 Z" fill="#0F1F3D" />
      <path d="M0 700 Q360 610 720 690 T1440 660 L1440 900 L0 900 Z" fill="#16294D" />

      {/* Snow-covered pine trees (left & right clusters) */}
      {[120, 210, 290, 1180, 1270, 1360].map((x, idx) => {
        const y = idx % 2 === 0 ? 640 : 665;
        return (
          <g key={x} transform={`translate(${x}, ${y})`}>
            <polygon points="0,-110 -38,0 38,0" fill="#0B162C" />
            <polygon points="0,-110 -26,-35 26,-35" fill="#E2E8F0" opacity="0.22" />
            <polygon points="0,-145 -28,-60 28,-60" fill="#0D1B36" />
            <polygon points="0,-145 -18,-95 18,-95" fill="#F8FAFC" opacity="0.3" />
          </g>
        );
      })}

      {/* Snow hill foreground */}
      <path d="M0 760 Q420 705 880 760 T1440 735 L1440 900 L0 900 Z" fill="#1E3358" />
      <path d="M0 795 Q480 750 960 805 T1440 780 L1440 900 L0 900 Z" fill="#E2E8F0" opacity="0.14" />

      {/* Warm Glowing House */}
      <g transform="translate(960, 620)">
        <ellipse cx="90" cy="85" rx="170" ry="110" fill="url(#houseWarmGlow)" />
        {/* House body */}
        <rect x="20" y="45" width="140" height="88" rx="4" fill="#172542" stroke="#334155" strokeWidth="2" />
        {/* Chimney */}
        <rect x="122" y="4" width="18" height="36" fill="#1E293B" />
        {/* Snowy Roof */}
        <polygon points="5,50 90,-4 175,50" fill="#0F172A" />
        <polygon points="5,50 90,-4 175,50 165,56 90,8 15,56" fill="#F8FAFC" opacity="0.88" />
        {/* Warm lit windows */}
        <rect x="40" y="68" width="32" height="30" rx="3" fill="#F59E0B" />
        <line x1="56" y1="68" x2="56" y2="98" stroke="#172542" strokeWidth="2" />
        <line x1="40" y1="83" x2="72" y2="83" stroke="#172542" strokeWidth="2" />
        <rect x="108" y="68" width="32" height="30" rx="3" fill="#FBBF24" />
        <line x1="124" y1="68" x2="124" y2="98" stroke="#172542" strokeWidth="2" />
        <line x1="108" y1="83" x2="140" y2="83" stroke="#172542" strokeWidth="2" />
        {/* Door */}
        <rect x="78" y="88" width="24" height="45" rx="2" fill="#0B1324" />
      </g>
    </svg>
  );
}
