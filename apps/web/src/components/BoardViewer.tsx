import type { SessionView } from '@cadlete/schema';
import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react';
import type { T } from '../lib/i18n';
import { useStepModel } from '../lib/step';
import { useBoard, webglAvailable } from '../lib/useBoard';
import { useMaximize } from '../lib/useMaximize';
import { useZoomPan } from '../lib/useZoomPan';
import { Art } from './art/Art';
import { LayerView } from './LayerView';

const Board3D = lazy(() => import('./Board3D'));

type Tab = '3d' | 'top' | 'bottom' | 'layers';

/** One face of the board as a flat picture, zoomable. The bottom is shown turned over, like flipping the real board. */
function FaceView({ canvas, label, flipped, zp }: { canvas: HTMLCanvasElement; label: string; flipped?: boolean; zp: ReturnType<typeof useZoomPan> }) {
  const host = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = host.current;
    if (!h) return;
    canvas.style.cssText = 'width:100%;height:100%;object-fit:contain;pointer-events:none;display:block';
    h.appendChild(canvas);
    return () => {
      if (canvas.parentNode === h) h.removeChild(canvas);
    };
  }, [canvas]);
  const { view, frame, handlers } = zp;
  return (
    <div ref={frame} role="img" aria-label={label} className="absolute inset-0 touch-none select-none overflow-hidden" style={{ cursor: view.k > 1 ? 'grab' : 'default' }} {...handlers}>
      <div ref={host} className="absolute inset-4 sm:inset-8" style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.k * (flipped ? -1 : 1)}, ${view.k})`, transformOrigin: 'center' }} />
    </div>
  );
}

function Icon({ d, size = 16 }: { d: string; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>;
}

const tool = 'grid h-8 min-w-8 place-items-center rounded-md bg-white/10 px-2 text-xs font-semibold text-white backdrop-blur hover:bg-white/20 disabled:opacity-40';

function Segmented<V extends string>({ value, onChange, items, label }: { value: V; onChange: (v: V) => void; items: [V, string][]; label: string }) {
  return (
    <div role="tablist" aria-label={label} className="inline-flex overflow-hidden rounded-md bg-white/10 text-xs font-semibold backdrop-blur">
      {items.map(([k, text]) => (
        <button key={k} role="tab" aria-selected={value === k} type="button" onClick={() => onChange(k)} className={`px-3 py-1.5 ${value === k ? 'bg-white text-brand-black' : 'text-gray-200 hover:bg-white/15'}`}>{text}</button>
      ))}
    </div>
  );
}

interface Props {
  session: SessionView;
  t: T;
  busy: boolean;
  maxMb: number;
  /** Embedded in another page: a fixed height, never viewport-based, or the host iframe and this page chase each other. */
  embed: boolean;
  onFiles: (files: File[]) => void;
  onAssign: (name: string, use: string, side: string) => void;
}

/**
 * The big board viewer: realistic 3D (with the customer's own STEP model and its components when they uploaded one),
 * top and bottom views, and the raw Gerber layers. Can be maximised; Esc brings it back.
 */
export function BoardViewer({ session, t, busy, maxMb, embed, onFiles, onAssign }: Props) {
  const [tab, setTab] = useState<Tab>('3d');
  const [resetKey, setResetKey] = useState(0);
  const [look, setLook] = useState<'model' | 'fab'>('model');
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const gl = useRef(webglAvailable());
  const { max, toggle } = useMaximize(frame);
  const zp = useZoomPan();
  const { shape, faces, thickness, error } = useBoard(session);
  const step = useStepModel(gl.current && session.model3d ? session.model3d.url : null);
  const stepReady = step.status === 'ready';
  const showStep = tab === '3d' && stepReady && look === 'model';
  const size = session.facts.boardSizeMm;
  const copper = session.facts.copperLayerCount;

  useEffect(() => zp.reset(), [tab]); // eslint-disable-line react-hooks/exhaustive-deps
  const pick = (list: FileList | null) => list && list.length > 0 && onFiles(Array.from(list));

  // On a desktop screen the viewer fills what is left of the window (page header above, action bar below, some air), so the
  // whole viewer and the essentials are visible without scrolling. Embedded, and on small screens, the height is fixed.
  const fit = embed ? 'lg:h-[620px]' : 'lg:h-[clamp(440px,calc(100dvh_-_260px),820px)]';
  const height = max ? 'fixed inset-0 z-[60] rounded-none' : `relative rounded-xl h-[340px] sm:h-[440px] ${fit}`;
  const shell = `${height} overflow-hidden bg-gradient-to-b from-dark-card to-dark-bg`;

  if (!session.hasFiles) {
    return (
      <div
        className={`${shell} grid place-items-center border-2 border-dashed px-6 text-center transition-colors ${over ? 'border-brand-red' : 'border-line'}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); if (!busy) pick(e.dataTransfer.files); }}
      >
        <div>
          <div className="mx-auto h-14 w-20"><Art name="upload" /></div>
          <p className="mt-2 font-heading text-base font-bold text-white">{t('dropHere')}</p>
          <p className="mx-auto mt-1 max-w-sm text-xs text-gray-400">{t('dropHint', { mb: maxMb })}</p>
          <input ref={input} type="file" multiple hidden onChange={(e) => { pick(e.target.files); e.target.value = ''; }} />
          <button type="button" disabled={busy} onClick={() => input.current?.click()} className="mt-4 h-10 rounded-md bg-brand-red px-5 text-sm font-bold text-white hover:opacity-90 disabled:opacity-60">{t('browse')}</button>
        </div>
      </div>
    );
  }

  const tabs: [Tab, string][] = [['3d', t('tab3d')], ['top', t('tabTop')], ['bottom', t('tabBottom')], ['layers', t('tabLayers')]];
  const flat = tab === 'top' || tab === 'bottom';
  let body: ReactNode;
  if (tab === '3d') {
    body =
      shape && faces.top && faces.bottom && gl.current ? (
        <Suspense fallback={<Note>{t('uploading')}</Note>}>
          <Board3D shape={shape} faces={faces} thickness={thickness} resetKey={resetKey} step={showStep && step.status === 'ready' ? step.model : null} />
        </Suspense>
      ) : shape && faces.top ? (
        <FaceView canvas={faces.top} label={t('tabTop')} zp={zp} />
      ) : (
        <Note>{error || !session.layers.some((l) => l.svgUrl) ? t('noPreview') : t('uploading')}</Note>
      );
  } else if (tab === 'top') body = faces.top ? <FaceView canvas={faces.top} label={t('tabTop')} zp={zp} /> : <Note>{t('uploading')}</Note>;
  else if (tab === 'bottom') body = faces.bottom ? <FaceView canvas={faces.bottom} label={t('tabBottom')} flipped zp={zp} /> : <Note>{t('uploading')}</Note>;
  else body = <LayerView layers={session.layers} zp={zp} t={t} onAssign={onAssign} disabled={busy} />;

  return (
    <div ref={frame} className={shell}>
      {body}

      <div className="pointer-events-none absolute inset-x-0 top-0 z-20 flex flex-wrap items-start justify-between gap-2 p-3">
        <div className="pointer-events-auto flex flex-wrap items-center gap-2">
          <Segmented value={tab} onChange={setTab} items={tabs} label={t('boardCard')} />
          {tab === '3d' && session.model3d && (
            <Segmented value={look} onChange={setLook} items={[['model', t('viewModel')], ['fab', t('viewFab')]]} label="3D" />
          )}
        </div>
        <div className="pointer-events-auto flex items-center gap-1.5">
          {max && <span className="hidden text-[11px] text-gray-300 sm:inline">{t('exitHint')}</span>}
          {tab === '3d' ? (
            <button type="button" className={tool} onClick={() => setResetKey((k) => k + 1)}>{t('resetView')}</button>
          ) : (
            <>
              <button type="button" className={tool} aria-label={t('zoomOut')} onClick={() => zp.zoom(1 / 1.4)}>−</button>
              <button type="button" className={tool} aria-label={t('zoomIn')} onClick={() => zp.zoom(1.4)}>+</button>
              <button type="button" className={tool} onClick={zp.reset}>{t('fit')}</button>
            </>
          )}
          <button type="button" className={tool} aria-label={max ? t('viewMin') : t('viewMax')} title={max ? t('viewMin') : t('viewMax')} onClick={toggle}>
            <Icon d={max ? 'M9 3v6H3M15 3v6h6M9 21v-6H3M15 21v-6h6' : 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5'} />
          </button>
        </div>
      </div>

      {tab === '3d' && session.model3d && step.status === 'loading' && look === 'model' && (
        <Pill><Spinner />{t('modelLoading')} <span className="hidden text-gray-400 sm:inline">{t('modelLoadingHint')}</span></Pill>
      )}
      {tab === '3d' && session.model3d && step.status === 'error' && <Pill warn>{t('modelError')}</Pill>}

      <div className="pointer-events-none absolute inset-x-0 bottom-0 z-20 flex flex-wrap items-end justify-between gap-2 p-3">
        <div className="flex flex-wrap gap-1.5 text-[11px] font-semibold text-white">
          {size && <span className="rounded-full bg-white/10 px-2.5 py-1 backdrop-blur">{t('boardSize', { w: size.x, h: size.y })}</span>}
          {copper && <span className="rounded-full bg-white/10 px-2.5 py-1 backdrop-blur">{t('layersCount', { n: copper })}</span>}
          {tab === '3d' && session.model3d && stepReady && <span className="rounded-full bg-white/10 px-2.5 py-1 backdrop-blur">{showStep ? t('modelFrom') : t('modelFab')}</span>}
        </div>
        {(tab === '3d' || flat) && <p className="hidden text-[11px] text-gray-400 sm:block">{tab === '3d' ? t('dragToRotate') : ''}</p>}
      </div>
    </div>
  );
}

function Note({ children }: { children: ReactNode }) {
  return <p className="absolute inset-0 grid place-items-center px-6 text-center text-sm text-gray-400">{children}</p>;
}

function Pill({ children, warn }: { children: ReactNode; warn?: boolean }) {
  return (
    <div className="pointer-events-none absolute inset-x-0 top-14 z-20 flex justify-center px-3">
      <p role="status" className={`flex items-center gap-2 rounded-full px-3.5 py-1.5 text-xs font-semibold backdrop-blur ${warn ? 'bg-amber-500/90 text-black' : 'bg-black/60 text-white'}`}>{children}</p>
    </div>
  );
}

function Spinner() {
  return <span aria-hidden className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/30 border-t-white" />;
}
