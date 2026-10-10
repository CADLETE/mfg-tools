/* Original little illustrations for option tiles. Flat vector, drawn for this tool (not copied from any other site).
   All use a 64 x 48 viewBox so tiles line up. */
import type { ReactNode } from 'react';

const C = {
  green: '#2f7d4f', greenDark: '#1f5f3a', tan: '#d8c48a', copper: '#c98a3a', gold: '#e3b23c', silver: '#c4cad1',
  alu: '#b9bec6', teal: '#3f948e', cream: '#efe9d6', flex: '#dd8a2e', ink: '#1a1d24', red: '#e8251a', white: '#ffffff',
};

function Frame({ children, title }: { children: ReactNode; title?: string }) {
  return (
    <svg viewBox="0 0 64 48" width="100%" height="100%" role={title ? 'img' : undefined} aria-label={title} aria-hidden={title ? undefined : true} focusable="false">
      {children}
    </svg>
  );
}

function Board({ fill, edge = C.tan, traces = C.copper }: { fill: string; edge?: string; traces?: string }) {
  return (
    <>
      <rect x="8" y="30" width="48" height="6" rx="2" fill={edge} />
      <rect x="8" y="10" width="48" height="23" rx="3" fill={fill} />
      <path d="M14 18h14l5 6h16M14 26h9M30 15v8" stroke={traces} strokeWidth="1.6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      {[[14, 18], [49, 24], [23, 26], [30, 15]].map(([x, y]) => <circle key={`${x}-${y}`} cx={x} cy={y} r="1.7" fill={traces} />)}
    </>
  );
}

const PAD: Record<string, string> = {
  hasl_leaded: '#b7bec6', hasl_leadfree: '#d6dbe0', enig: C.gold, osp: C.copper, hard_gold: '#f0c24a',
  imm_silver: '#e7eaee', imm_tin: '#cfd3d8', enepig: '#d8a93a', none: '#9a6a2c',
};

export function Art({ name, title }: { name: string; title?: string }) {
  if (name in PAD) {
    return (
      <Frame title={title}>
        <rect x="6" y="10" width="52" height="28" rx="3" fill={C.green} />
        {[12, 24, 36, 48].map((x) => <rect key={x} x={x - 3} y="18" width="7" height="12" rx="1.2" fill={PAD[name]} stroke="rgba(0,0,0,.18)" strokeWidth=".6" />)}
        {name.startsWith('hasl') && [12, 24, 36, 48].map((x) => <ellipse key={x} cx={x + 0.5} cy="19" rx="3" ry="1.1" fill="rgba(255,255,255,.55)" />)}
      </Frame>
    );
  }
  switch (name) {
    case 'fr4':
      return <Frame title={title}><Board fill={C.green} /></Frame>;
    case 'hdi':
      return (
        <Frame title={title}>
          <rect x="8" y="14" width="48" height="5" rx="1.5" fill={C.green} /><rect x="8" y="20" width="48" height="5" rx="1.5" fill={C.greenDark} />
          <rect x="8" y="26" width="48" height="5" rx="1.5" fill={C.green} /><rect x="8" y="32" width="48" height="5" rx="1.5" fill={C.greenDark} />
          {[18, 30, 42].map((x) => <rect key={x} x={x} y="14" width="2.4" height="23" fill={C.copper} />)}
          <circle cx="24" cy="21.5" r="1.4" fill={C.gold} /><circle cx="36" cy="28.5" r="1.4" fill={C.gold} />
        </Frame>
      );
    case 'flex':
      return (
        <Frame title={title}>
          <path d="M8 34c10 2 12-18 24-18s10 18 24 14" fill="none" stroke={C.flex} strokeWidth="9" strokeLinecap="round" />
          <path d="M8 34c10 2 12-18 24-18s10 18 24 14" fill="none" stroke="#f3b25c" strokeWidth="2" strokeLinecap="round" strokeDasharray="1 5" />
        </Frame>
      );
    case 'aluminium':
      return (
        <Frame title={title}>
          <ellipse cx="32" cy="30" rx="22" ry="8" fill="#8f959d" /><ellipse cx="32" cy="26" rx="22" ry="9" fill={C.alu} />
          {[[24, 24], [32, 22], [40, 24], [28, 28], [36, 28], [32, 26]].map(([x, y]) => <circle key={`${x}${y}`} cx={x} cy={y} r="1.6" fill="#f4f6f8" stroke="#8f959d" strokeWidth=".5" />)}
        </Frame>
      );
    case 'copper_base':
      return (
        <Frame title={title}>
          <rect x="8" y="30" width="48" height="6" rx="2" fill="#a96f2c" /><rect x="8" y="10" width="48" height="23" rx="3" fill="#d79a52" />
          <path d="M8 18h48M8 26h48M20 10v23M32 10v23M44 10v23" stroke="rgba(255,255,255,.35)" strokeWidth="1" />
        </Frame>
      );
    case 'rogers':
      return (
        <Frame title={title}>
          <Board fill={C.teal} edge="#e7dfc4" traces="#f3efe0" />
        </Frame>
      );
    case 'ptfe':
      return (
        <Frame title={title}>
          <rect x="8" y="30" width="48" height="6" rx="2" fill="#d9d1b8" /><rect x="8" y="10" width="48" height="23" rx="3" fill={C.cream} />
          <path d="M14 18h14l5 6h16M14 26h9" stroke={C.gold} strokeWidth="1.6" fill="none" strokeLinecap="round" />
        </Frame>
      );
    // via covering: board cross-sections
    case 'via_tenting':
    case 'via_open':
    case 'via_plugged':
    case 'via_epoxy_filled':
    case 'via_copper_filled': {
      const kind = name.replace('via_', '');
      return (
        <Frame title={title}>
          <rect x="6" y="14" width="52" height="20" fill={C.tan} />
          <rect x="6" y="14" width="52" height="3" fill={C.copper} /><rect x="6" y="31" width="52" height="3" fill={C.copper} />
          <rect x="28" y="14" width="8" height="20" fill="#f5f1e4" />
          <rect x="28" y="14" width="2" height="20" fill={C.copper} /><rect x="34" y="14" width="2" height="20" fill={C.copper} />
          {(kind === 'tenting' || kind === 'plugged' || kind === 'epoxy_filled' || kind === 'copper_filled') && <path d="M6 14h52" stroke={C.green} strokeWidth="3" />}
          {kind === 'tenting' && <path d="M6 12.5h52M6 35.5h52" stroke={C.green} strokeWidth="3" />}
          {kind === 'plugged' && <rect x="30" y="18" width="4" height="12" fill={C.green} />}
          {kind === 'epoxy_filled' && <><rect x="30" y="14" width="4" height="20" fill="#7aa7d6" /><rect x="27" y="11.5" width="10" height="2.5" rx="1" fill={C.copper} /></>}
          {kind === 'copper_filled' && <><rect x="30" y="14" width="4" height="20" fill={C.copper} /><rect x="27" y="11.5" width="10" height="2.5" rx="1" fill={C.copper} /></>}
          {kind === 'open' && <path d="M6 12.5h22M36 12.5h22" stroke={C.green} strokeWidth="3" />}
        </Frame>
      );
    }
    case 'copper_outer':
    case 'copper_inner':
      return (
        <Frame title={title}>
          <path d="M6 30l26-12 26 12-26 12z" fill={C.green} />
          <path d="M6 30v4l26 12 26-12v-4" fill={C.greenDark} />
          <path d="M16 30l16-7 16 7" stroke={name === 'copper_outer' ? C.gold : '#6fae85'} strokeWidth="3" fill="none" strokeLinecap="round" />
          <path d="M16 34l16-7 16 7" stroke={name === 'copper_inner' ? C.gold : '#6fae85'} strokeWidth="2" fill="none" strokeLinecap="round" opacity=".8" />
        </Frame>
      );
    case 'industrial_consumer':
      return <Frame title={title}><rect x="18" y="12" width="28" height="24" rx="3" fill={C.ink} />{[16, 24, 32, 40].map((x) => <path key={x} d={`M${x} 8v4M${x} 36v4`} stroke={C.silver} strokeWidth="2" />)}<circle cx="32" cy="24" r="4" fill={C.red} /></Frame>;
    case 'aerospace':
      return <Frame title={title}><path d="M8 28l22-4 12-14 4 2-6 13 12-2 2 3-12 6 4 11-4 1-10-9-24 3z" fill={C.ink} /></Frame>;
    case 'medical':
      return <Frame title={title}><rect x="22" y="8" width="20" height="32" rx="4" fill={C.red} /><rect x="14" y="16" width="36" height="16" rx="4" fill={C.red} /><rect x="29" y="14" width="6" height="20" rx="1" fill={C.white} /><rect x="22" y="21" width="20" height="6" rx="1" fill={C.white} /></Frame>;
    case 'upload':
      return <Frame title={title}><path d="M32 34V14m0 0l-8 8m8-8l8 8" stroke={C.red} strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" /><path d="M14 36v4h36v-4" stroke={C.ink} strokeWidth="3" fill="none" strokeLinecap="round" /></Frame>;
    default:
      return <Frame title={title}><rect x="8" y="12" width="48" height="24" rx="4" fill="#e6e6e6" /></Frame>;
  }
}

/** Hero illustration for the start screen: a stylised PCB drawn from scratch. */
export function HeroBoard() {
  return (
    <svg viewBox="0 0 520 380" role="img" aria-label="Illustration of a printed circuit board" className="h-full w-full">
      <defs>
        <linearGradient id="hb-board" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#1f5f3a" /><stop offset="1" stopColor="#103f27" /></linearGradient>
        <radialGradient id="hb-glow" cx=".5" cy=".5" r=".6"><stop offset="0" stopColor="#e8251a" stopOpacity=".35" /><stop offset="1" stopColor="#e8251a" stopOpacity="0" /></radialGradient>
      </defs>
      <ellipse cx="260" cy="200" rx="250" ry="170" fill="url(#hb-glow)" />
      <g transform="translate(60 40) skewY(-6)">
        <rect x="0" y="20" width="400" height="260" rx="18" fill="#0b2a19" />
        <rect x="0" y="0" width="400" height="260" rx="18" fill="url(#hb-board)" stroke="#2f7d4f" strokeWidth="2" />
        <g stroke="#e3b23c" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" opacity=".9">
          <path d="M30 60h90l30 30h110M30 110h60l24 24h160M30 160h140l20-20h140M30 210h200l30-30h110M120 60V30M250 90v-50M330 134V50M190 180v60" />
        </g>
        {[[30, 60], [30, 110], [30, 160], [30, 210], [120, 30], [250, 40], [330, 50], [190, 240], [370, 140], [370, 180], [370, 90]].map(([x, y]) => <circle key={`${x}${y}`} cx={x} cy={y} r="7" fill="#e3b23c" stroke="#0b2a19" strokeWidth="3" />)}
        <rect x="140" y="90" width="120" height="90" rx="6" fill="#14171d" stroke="#3a3f4a" strokeWidth="2" />
        {Array.from({ length: 8 }).map((_, i) => <g key={i}><rect x={150 + i * 14} y="80" width="6" height="10" fill="#c4cad1" /><rect x={150 + i * 14} y="180" width="6" height="10" fill="#c4cad1" /></g>)}
        <circle cx="156" cy="106" r="4" fill="#e8251a" />
        <text x="180" y="142" fill="#8c93a0" fontFamily="Poppins, sans-serif" fontWeight="700" fontSize="16" letterSpacing="3">CADLETE</text>
        <g fill="#f4f4f2" fontFamily="Inter, sans-serif" fontSize="10" opacity=".8"><text x="44" y="46">VIN</text><text x="44" y="96">GND</text><text x="44" y="146">TX</text><text x="44" y="196">RX</text></g>
      </g>
    </svg>
  );
}
