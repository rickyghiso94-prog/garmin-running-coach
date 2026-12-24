// Icone SVG minime (tratto 1.8, colore ereditato). Nessuna libreria esterna.
type P = { size?: number };

const base = (size: number) => ({
  width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
  strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const,
});

export const IconRun = ({ size = 20 }: P) => (
  <svg {...base(size)}><circle cx="14" cy="4.5" r="1.8" /><path d="M9 20l2.5-5 3 2.5V22M7.5 12.5l2.5-4 4 1 2.5 3.5 3 .5M10 8.5L7 9.5 5.5 12" /></svg>
);
export const IconTennis = ({ size = 20 }: P) => (
  <svg {...base(size)}><circle cx="12" cy="12" r="8.5" /><path d="M5.5 6.5c3 2.5 3 8.5 0 11M18.5 6.5c-3 2.5-3 8.5 0 11" /></svg>
);
export const IconStrength = ({ size = 20 }: P) => (
  <svg {...base(size)}><path d="M3 10v4M6 7v10M18 7v10M21 10v4M6 12h12" /></svg>
);
export const IconOther = ({ size = 20 }: P) => (
  <svg {...base(size)}><path d="M13 3L5 13h6l-1 8 8-10h-6l1-8z" /></svg>
);
export const IconDashboard = ({ size = 18 }: P) => (
  <svg {...base(size)}><rect x="3.5" y="3.5" width="7" height="7" rx="1.5" /><rect x="13.5" y="3.5" width="7" height="4.5" rx="1.5" /><rect x="13.5" y="11" width="7" height="9.5" rx="1.5" /><rect x="3.5" y="13.5" width="7" height="7" rx="1.5" /></svg>
);
export const IconList = ({ size = 18 }: P) => (
  <svg {...base(size)}><path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01" /></svg>
);
export const IconChart = ({ size = 18 }: P) => (
  <svg {...base(size)}><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></svg>
);
export const IconHeart = ({ size = 18 }: P) => (
  <svg {...base(size)}><path d="M12 20s-7.5-4.5-7.5-10A4.5 4.5 0 0112 7a4.5 4.5 0 017.5 3c0 5.5-7.5 10-7.5 10z" /><path d="M7.5 12h2.5l1.5-2.5 2 5 1.5-2.5h2" /></svg>
);
export const IconChat = ({ size = 18 }: P) => (
  <svg {...base(size)}><path d="M21 12a8.5 8.5 0 01-12.5 7.5L3 21l1.5-5.5A8.5 8.5 0 1121 12z" /></svg>
);
export const IconSwap = ({ size = 18 }: P) => (
  <svg {...base(size)}><path d="M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7" /></svg>
);
export const IconFlag = ({ size = 18 }: P) => (
  <svg {...base(size)}><path d="M5 21V4M5 4h11l-2 4 2 4H5" /></svg>
);
export const IconGear = ({ size = 18 }: P) => (
  <svg {...base(size)}><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z" /></svg>
);
export const IconCheck = ({ size = 16 }: P) => (
  <svg {...base(size)}><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
);
export const IconAlert = ({ size = 16 }: P) => (
  <svg {...base(size)}><path d="M12 8v5M12 16.5h.01" /><path d="M10.3 3.9L2.4 17.5A2 2 0 004.1 20.5h15.8a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z" /></svg>
);
export const IconInfo = ({ size = 16 }: P) => (
  <svg {...base(size)}><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 7.5h.01" /></svg>
);
export const IconCopy = ({ size = 16 }: P) => (
  <svg {...base(size)}><rect x="8.5" y="8.5" width="12" height="12" rx="2" /><path d="M15.5 8.5V5.5a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2h3" /></svg>
);

export function SportIcon({ group, size = 20 }: { group: string; size?: number }) {
  if (group === "running") return <IconRun size={size} />;
  if (group === "tennis") return <IconTennis size={size} />;
  if (group === "strength") return <IconStrength size={size} />;
  return <IconOther size={size} />;
}

export const IconRefresh = ({ size = 16 }: P) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36" /><path d="M21 3v6h-6" /></svg>
);
