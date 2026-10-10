import type { LayerInfo } from '@cadlete/schema';
import { useMemo, useState } from 'react';
import { api } from '../lib/api';
import { layerZ } from '../lib/format';
import type { T } from '../lib/i18n';
import type { useZoomPan } from '../lib/useZoomPan';

type Side = 'top' | 'bottom';

const ASSIGN_OPTIONS: { value: string; label: string }[] = [
  { value: 'copper|top', label: 'Copper, top' },
  { value: 'copper|bottom', label: 'Copper, bottom' },
  { value: 'copper|inner', label: 'Copper, inner' },
  { value: 'mask|top', label: 'Solder mask, top' },
  { value: 'mask|bottom', label: 'Solder mask, bottom' },
  { value: 'silk|top', label: 'Silkscreen, top' },
  { value: 'silk|bottom', label: 'Silkscreen, bottom' },
  { value: 'paste|top', label: 'Paste, top' },
  { value: 'paste|bottom', label: 'Paste, bottom' },
  { value: 'outline|none', label: 'Board outline' },
  { value: 'drill_pth|none', label: 'Drill, plated' },
  { value: 'drill_npth|none', label: 'Drill, non-plated' },
  { value: 'other|none', label: 'Other (ignore)' },
];

function defaultOn(l: LayerInfo, side: Side): boolean {
  if (!l.svgUrl) return false;
  if (l.use === 'mask' || l.use === 'paste') return false;
  if (l.use === 'outline' || l.use?.startsWith('drill')) return true;
  if (l.use === 'copper' && l.side === 'inner') return false;
  return l.side === side;
}

interface Props {
  layers: LayerInfo[];
  zp: ReturnType<typeof useZoomPan>;
  t: T;
  onAssign: (name: string, use: string, side: string) => void;
  disabled?: boolean;
}

/** The raw Gerber layers on a dark canvas, one image per layer, with a layer list the customer can switch on and off. */
export function LayerView({ layers, zp, t, onAssign, disabled }: Props) {
  const [side, setSide] = useState<Side>('top');
  const [override, setOverride] = useState<Record<string, boolean>>({});
  const [panel, setPanel] = useState(true);

  const visible = (l: LayerInfo) => override[`${l.id}:${side}`] ?? defaultOn(l, side);
  const drawable = useMemo(() => layers.filter((l) => l.svgUrl), [layers]);
  const ordered = useMemo(() => [...drawable].sort((a, b) => layerZ(a.use) - layerZ(b.use)), [drawable]);
  const unassigned = layers.filter((l) => (l.kind === 'gerber' || l.kind === 'excellon') && !l.role);
  const flip = side === 'bottom' ? -1 : 1;
  const { view, frame, handlers } = zp;

  return (
    <div className="absolute inset-x-0 bottom-0 top-12 flex">
      <div
        ref={frame}
        role="img"
        aria-label={t('tabLayers')}
        className="relative min-w-0 flex-1 touch-none select-none overflow-hidden"
        style={{ cursor: view.k > 1 ? 'grab' : 'default' }}
        {...handlers}
      >
        <div className="absolute inset-4 sm:inset-8" style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.k * flip}, ${view.k})`, transformOrigin: 'center', willChange: 'transform' }}>
          {ordered.map((l) =>
            visible(l) ? (
              <img
                key={l.id}
                src={api.layerUrl(l.svgUrl!)}
                alt=""
                draggable={false}
                className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                style={{ opacity: l.use === 'mask' ? 0.55 : 1 }}
              />
            ) : null,
          )}
        </div>
        {drawable.length === 0 && <div className="absolute inset-0 grid place-items-center p-6 text-center text-sm text-gray-300">{t('noGerberNote')}</div>}
      </div>

      <aside className={`relative z-10 flex shrink-0 flex-col border-l border-white/10 bg-black/45 backdrop-blur transition-[width] ${panel ? 'w-64 sm:w-72' : 'w-0 border-l-0'}`}>
        <button
          type="button"
          onClick={() => setPanel((p) => !p)}
          aria-label={panel ? t('layersPanelHide') : t('layersPanelShow')}
          title={panel ? t('layersPanelHide') : t('layersPanelShow')}
          className="absolute left-0 top-3 z-20 grid h-8 w-6 -translate-x-full place-items-center rounded-l-md bg-black/55 text-white hover:bg-black/75"
        >
          <svg width="10" height="10" viewBox="0 0 12 12" aria-hidden className={panel ? '' : 'rotate-180'}><path d="M4 2.5L8 6l-4 3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </button>
        {panel && (
          <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
            <div className="flex items-center justify-between gap-2 px-3 pb-2 pt-3">
              <span className="font-heading text-xs font-bold uppercase tracking-wider text-gray-300">{t('tabLayers')} ({layers.length})</span>
              <div role="group" aria-label="View side" className="inline-flex overflow-hidden rounded-md border border-white/20 text-xs">
                {(['top', 'bottom'] as Side[]).map((s) => (
                  <button key={s} type="button" aria-pressed={side === s} onClick={() => { setSide(s); zp.reset(); }} className={`px-2.5 py-1 font-semibold ${side === s ? 'bg-white text-brand-black' : 'text-gray-300 hover:bg-white/10'}`}>
                    {s === 'top' ? t('tabTop') : t('tabBottom')}
                  </button>
                ))}
              </div>
            </div>
            <ul className="min-h-0 flex-1 divide-y divide-white/10 overflow-y-auto text-sm text-gray-100">
              {layers.map((l) => {
                const canShow = Boolean(l.svgUrl);
                return (
                  <li key={l.id} className="px-3 py-2">
                    <label className="flex min-w-0 items-center gap-2">
                      <input
                        type="checkbox"
                        disabled={!canShow}
                        checked={canShow && visible(l)}
                        onChange={(e) => setOverride((o) => ({ ...o, [`${l.id}:${side}`]: e.target.checked }))}
                        className="h-4 w-4 shrink-0 accent-brand-red"
                      />
                      <span className="h-3 w-3 shrink-0 rounded-sm border border-white/30" style={{ background: l.color ?? 'transparent' }} aria-hidden />
                      <span className="min-w-0 truncate" title={l.original}>
                        <span className="font-medium">{l.role ?? t('unassigned')}</span>
                        <span className="ml-1.5 text-xs text-gray-400">{l.name}</span>
                      </span>
                    </label>
                    {l.via !== 'none' && <p className="ml-6 text-[11px] text-gray-400">{l.via === 'x2' ? t('viaX2') : l.via === 'filename' ? t('viaFilename') : t('viaManual')}</p>}
                    {(l.kind === 'gerber' || l.kind === 'excellon') && !l.role && (
                      <select
                        aria-label={`${t('assignLayer')}: ${l.name}`}
                        disabled={disabled}
                        defaultValue=""
                        onChange={(e) => {
                          const [use, s] = e.target.value.split('|');
                          if (use) onAssign(l.name, use, s ?? 'none');
                        }}
                        className="mt-1 w-full rounded-md border border-white/20 bg-black/40 px-2 py-1 text-xs text-white"
                      >
                        <option value="" disabled>{t('assignLayer')}</option>
                        {ASSIGN_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                      </select>
                    )}
                  </li>
                );
              })}
            </ul>
            {unassigned.length > 0 && <p className="border-t border-white/10 px-3 py-2 text-xs text-amber-300">{unassigned.map((u) => u.notes[0]).filter(Boolean)[0]}</p>}
          </div>
        )}
      </aside>
    </div>
  );
}
