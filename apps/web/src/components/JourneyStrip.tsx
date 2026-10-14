import { useEffect, useRef, useState } from 'react';
import type { DictKey, T } from '../lib/i18n';

const STEPS: { title: DictKey; text: DictKey; icon: string }[] = [
  { title: 'heroStepFab', text: 'howFab', icon: 'M12 3l9 5-9 5-9-5 9-5zM3 12.5l9 5 9-5M3 16.5l9 5 9-5' },
  { title: 'heroStepAsm', text: 'howAsm', icon: 'M7 7h10v10H7zM9.5 3v4M14.5 3v4M9.5 17v4M14.5 17v4M3 9.5h4M3 14.5h4M17 9.5h4M17 14.5h4' },
  { title: 'heroStepFw', text: 'howFw', icon: 'M13 2L5 14h6l-1 8 8-12h-6l1-8z' },
  { title: 'heroStepQa', text: 'howQa', icon: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3zM8.5 12l2.5 2.5 5-5' },
  { title: 'heroStepBox', text: 'howBox', icon: 'M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3zM4 7.5l8 4.5 8-4.5M12 12v9' },
  { title: 'heroStepDdp', text: 'howDdp', icon: 'M3 11l9-8 9 8M5 9.5V20h14V9.5M10 20v-6h4v6' },
];

const LAST = STEPS.length - 1;
const STEP_MS = 1900;
const HOLD_MS = 3200;

/**
 * One slim line from file to finished product. When it scrolls into view the red line draws across and each stage lights
 * up in turn, then it rests on the last one and starts again. Hover or focus a stage to read it; reduced motion shows all lit.
 */
export function JourneyStrip({ t }: { t: T }) {
  const root = useRef<HTMLElement>(null);
  const [seen, setSeen] = useState(false);
  const [active, setActive] = useState(-1);
  const [held, setHeld] = useState(false); // the visitor is pointing at a stage
  const still = useRef(typeof window !== 'undefined' && Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches)).current;

  useEffect(() => {
    const el = root.current;
    if (!el || typeof IntersectionObserver === 'undefined') return setSeen(true);
    const io = new IntersectionObserver(([e]) => e?.isIntersecting && setSeen(true), { threshold: 0.35 });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (!seen) return;
    if (still) return setActive(LAST);
    if (held) return;
    const id = window.setTimeout(() => setActive((a) => (a < 0 || a >= LAST ? 0 : a + 1)), active < 0 ? 250 : active >= LAST ? HOLD_MS : STEP_MS);
    return () => window.clearTimeout(id);
  }, [seen, active, held, still]);

  const shown = Math.max(active, 0);
  const point = (i: number) => { setHeld(true); setActive(i); };

  return (
    <section ref={root} aria-labelledby="how-h" className="border-y border-white/10 bg-white/[.03]">
      <div className="mx-auto grid max-w-7xl items-center gap-8 px-6 py-10 sm:px-10 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)] lg:gap-14">
        <div>
          <h2 id="how-h" className="font-heading text-xl font-extrabold tracking-tight sm:text-2xl">{t('howTitle')}</h2>
          <p className="mt-2 text-[15px] leading-relaxed text-gray-300">{t('howSub')}</p>
        </div>

        <div onMouseLeave={() => setHeld(false)} onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setHeld(false); }}>
          <ol className="relative grid grid-cols-6">
            <span aria-hidden className="absolute left-[8.333%] right-[8.333%] top-[19px] h-px bg-white/15" />
            <span aria-hidden className="absolute left-[8.333%] top-[19px] h-px bg-brand-red transition-[width] duration-700 ease-out" style={{ width: `${(Math.max(active, 0) / LAST) * 83.334}%`, opacity: active < 0 ? 0 : 1 }} />
            {STEPS.map((s, i) => {
              const done = active >= i;
              const current = active === i;
              return (
                <li key={s.title} className="relative flex flex-col items-center">
                  <button
                    type="button" onMouseEnter={() => point(i)} onFocus={() => point(i)} onClick={() => point(i)}
                    aria-current={current ? 'step' : undefined}
                    className="group flex flex-col items-center gap-2.5 rounded-lg px-1 py-0.5 outline-none focus-visible:ring-2 focus-visible:ring-white"
                  >
                    <span className={`relative grid h-10 w-10 place-items-center rounded-full border transition-all duration-500 ${done ? 'border-brand-red bg-brand-red text-white' : 'border-white/25 bg-brand-black text-gray-400'} ${current ? 'scale-110 shadow-[0_0_0_6px_rgba(232,37,26,.22)]' : ''}`}>
                      <svg aria-hidden width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={s.icon} /></svg>
                    </span>
                    <span className={`text-center text-[13px] font-semibold leading-tight transition-colors ${done ? 'text-white' : 'text-gray-400'}`}>{t(s.title)}</span>
                    <span className="sr-only">: {t(s.text)}</span>
                  </button>
                </li>
              );
            })}
          </ol>
          <p key={shown} aria-hidden className="fade-in mt-5 min-h-6 text-center text-[15px] text-gray-200">
            <span className="font-semibold text-white">{t(STEPS[shown]!.title)}.</span> {t(STEPS[shown]!.text)}
          </p>
        </div>
      </div>
    </section>
  );
}
