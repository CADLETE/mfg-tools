import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { loadImage } from '../lib/composite';
import type { T } from '../lib/i18n';
import { nextIndex, type ShowcaseBoard } from '../lib/showcase';
import type { Faces } from '../lib/useBoard';
import { webglAvailable } from '../lib/useBoard';

const ShowcaseScene = lazy(() => import('./ShowcaseScene'));

const ROTATE_MS = 8000;
const BASE = import.meta.env.BASE_URL;

function toCanvas(img: HTMLImageElement): HTMLCanvasElement {
  const c = document.createElement('canvas');
  c.width = img.naturalWidth;
  c.height = img.naturalHeight;
  c.getContext('2d')!.drawImage(img, 0, 0);
  return c;
}

const facesCache = new Map<string, Promise<Faces>>();
function loadFaces(b: ShowcaseBoard): Promise<Faces> {
  let p = facesCache.get(b.id);
  if (!p) {
    p = Promise.all([loadImage(`${BASE}showcase/${b.top}`), loadImage(`${BASE}showcase/${b.bottom}`)]).then(([t, bo]) => ({ top: toCanvas(t), bottom: toCanvas(bo) }));
    facesCache.set(b.id, p);
  }
  return p;
}

interface Props {
  t: T;
  busy: boolean;
  /** Opens the shown board in the tool (the same as picking it under Try Sample Boards). */
  onOpen: (id: string) => void;
}

/** Landing-page hero: real sample boards floating and turning in 3D, switching every few seconds. */
export function HeroShowcase({ t, busy, onOpen }: Props) {
  const [boards, setBoards] = useState<ShowcaseBoard[]>([]);
  const [index, setIndex] = useState(0);
  const [faces, setFaces] = useState<Faces | null>(null);
  const [paused, setPaused] = useState(false);
  const [stopped, setStopped] = useState(false); // the visitor pressed pause
  const gl = useRef(webglAvailable());
  const still = useRef(typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches).current;

  useEffect(() => {
    if (!gl.current) return;
    fetch(`${BASE}showcase/manifest.json`).then((r) => (r.ok ? r.json() : [])).then((m: ShowcaseBoard[]) => setBoards(m)).catch(() => {});
  }, []);

  const board = boards[index];
  useEffect(() => {
    if (!board) return;
    let live = true;
    loadFaces(board).then((f) => live && setFaces(f)).catch(() => {});
    const upcoming = boards[nextIndex(index, boards.length)];
    if (upcoming) void loadFaces(upcoming).catch(() => {}); // the next one downloads while this one turns
    return () => { live = false; };
  }, [board, boards, index]);

  useEffect(() => {
    if (boards.length < 2 || paused || stopped || still) return;
    const id = window.setInterval(() => setIndex((i) => nextIndex(i, boards.length)), ROTATE_MS);
    return () => window.clearInterval(id);
  }, [boards.length, paused, stopped, still, index]);

  if (!gl.current || !board) return <div className="h-full w-full" aria-hidden />;

  return (
    <div className="flex h-full w-full flex-col" onPointerEnter={() => setPaused(true)} onPointerLeave={() => setPaused(false)}>
      <div className="relative min-h-0 flex-1">
        <div aria-hidden className="pointer-events-none absolute inset-x-[6%] bottom-[8%] top-[22%] rounded-[50%] bg-[radial-gradient(closest-side,rgba(232,37,26,.22),transparent)]" />
        {faces && faces.top && (
          <Suspense fallback={null}>
            <ShowcaseScene board={board} faces={faces} still={still || stopped} />
          </Suspense>
        )}
      </div>
      <div className="mt-3 flex flex-col items-center gap-4 text-center">
        <div aria-live="off">
          <p className="font-heading text-lg font-bold text-white">{board.name}</p>
          <p className="mt-0.5 text-sm text-gray-300">{t('showcaseSpec', { n: board.layers, w: board.sizeMm[0], h: board.sizeMm[1] })}</p>
        </div>
        <div className="flex items-center gap-3">
          <div role="tablist" aria-label={t('showcaseBoards')} className="flex gap-1.5">
            {boards.map((b, i) => (
              <button key={b.id} type="button" role="tab" aria-selected={i === index} aria-label={b.name} title={b.name} onClick={() => setIndex(i)}
                className={`h-2.5 rounded-full transition-all focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-white ${i === index ? 'w-7 bg-brand-red' : 'w-2.5 bg-white/40 hover:bg-white/70'}`} />
            ))}
          </div>
          {!still && (
            <button type="button" onClick={() => setStopped((v) => !v)} aria-label={stopped ? t('heroPlay') : t('heroPause')} title={stopped ? t('heroPlay') : t('heroPause')} className="grid h-9 w-9 place-items-center rounded-full border border-white/30 text-white hover:border-white hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
              <svg aria-hidden width="14" height="14" viewBox="0 0 14 14" fill="currentColor">{stopped ? <path d="M3 1.5v11l9-5.5z" /> : <><rect x="2.5" y="1.5" width="3" height="11" rx="1" /><rect x="8.5" y="1.5" width="3" height="11" rx="1" /></>}</svg>
            </button>
          )}
          <button type="button" disabled={busy} onClick={() => onOpen(board.id)} className="h-9 rounded-md border border-white/40 px-4 text-sm font-semibold text-white hover:border-white hover:bg-white/10 disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
            {t('showcaseOpen')}
          </button>
        </div>
      </div>
    </div>
  );
}
