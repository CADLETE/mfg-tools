import type { AppConfig, Sample } from '@cadlete/schema';
import { useRef, useState } from 'react';
import type { T } from '../lib/i18n';
import { Art, HeroBoard } from './art/Art';

export interface QuickStart {
  layers: number;
  x: number | null;
  y: number | null;
  qty: number | null;
}

interface Props {
  t: T;
  config: AppConfig | null;
  samples: Sample[];
  busy: boolean;
  error: string | null;
  onFiles: (files: File[]) => void;
  onSample: (id: string) => void;
  onQuick: (q: QuickStart) => void;
  /** Show the preview notice: options are final only once suppliers have confirmed them. */
  preview: boolean;
  /** Embedded in another page: never size to the viewport height, or the host iframe and this page chase each other. */
  embed: boolean;
}

export function StartScreen({ t, config, samples, busy, error, onFiles, onSample, onQuick, embed, preview }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [layers, setLayers] = useState(2);
  const [x, setX] = useState('');
  const [y, setY] = useState('');
  const [qty, setQty] = useState('');
  const pick = (list: FileList | null) => list && list.length > 0 && onFiles(Array.from(list));
  const num = (s: string) => (s.trim() !== '' && Number.isFinite(Number(s)) ? Number(s) : null);
  const field = 'h-11 w-full rounded-md bg-white px-3 text-sm text-brand-black outline-none placeholder:text-hint focus:ring-2 focus:ring-brand-red';

  return (
    <div className={`${embed ? '' : 'min-h-screen'} bg-brand-black text-white`}>
      <div className="mx-auto grid max-w-7xl items-center gap-10 px-5 pb-16 pt-12 sm:px-8 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,.95fr)] lg:pt-20">
        <div>
          <h1 className="font-heading text-4xl font-extrabold leading-[1.08] tracking-tight sm:text-5xl">{t('heroTitle')}</h1>
          <p className="mt-4 max-w-xl text-lg text-gray-300">{t('heroSub')}</p>

          <div
            onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); if (!busy) pick(e.dataTransfer.files); }}
            className={`mt-8 flex flex-col items-center gap-3 rounded-2xl border-2 border-dashed p-7 text-center transition-colors sm:flex-row sm:text-left ${over ? 'border-brand-red bg-brand-red/10' : 'border-white/25 bg-white/5'}`}
          >
            <div className="h-14 w-20 shrink-0"><Art name="upload" /></div>
            <div className="min-w-0 flex-1">
              <p className="font-heading text-base font-bold">{busy ? t('uploading') : t('dropTitle')}</p>
              <p className="mt-1 text-sm text-gray-400">{t('dropHint', { mb: config?.maxUploadMb ?? 50 })}</p>
            </div>
            <input ref={input} type="file" multiple hidden onChange={(e) => { pick(e.target.files); e.target.value = ''; }} />
            <button type="button" disabled={busy} onClick={() => input.current?.click()} className="h-11 shrink-0 rounded-md bg-brand-red px-6 text-sm font-bold text-white hover:opacity-90 disabled:opacity-60">{t('browse')}</button>
          </div>

          {error && <div role="alert" className="mt-4 rounded-lg border border-need bg-need-bg p-3 text-sm text-need">{error}</div>}

          <form
            className="mt-6 rounded-2xl bg-white/10 p-4 backdrop-blur"
            onSubmit={(e) => { e.preventDefault(); onQuick({ layers, x: num(x), y: num(y), qty: num(qty) }); }}
          >
            <p className="mb-3 text-sm font-semibold text-gray-200">{t('quickTitle')}</p>
            <div className="grid gap-3 sm:grid-cols-[auto_1fr_1fr_auto]">
              <div className="text-xs text-gray-400">
                <span id="quick-layers">{t('quickLayers')}</span>
                <span role="radiogroup" aria-labelledby="quick-layers" className="mt-1 flex gap-1">
                  {[1, 2, 4, 6].map((n) => (
                    <button key={n} type="button" role="radio" aria-checked={layers === n} onClick={() => setLayers(n)} className={`h-11 w-11 rounded-md text-sm font-bold ${layers === n ? 'bg-brand-red text-white' : 'bg-white text-brand-black hover:bg-gray-200'}`}>{n}</button>
                  ))}
                </span>
              </div>
              <label className="text-xs text-gray-400">{t('quickSize')}
                <span className="mt-1 flex items-center gap-2">
                  <input aria-label={t('sizeX')} inputMode="decimal" placeholder="100" value={x} onChange={(e) => setX(e.target.value)} className={field} />
                  <span className="text-gray-400">×</span>
                  <input aria-label={t('sizeY')} inputMode="decimal" placeholder="100" value={y} onChange={(e) => setY(e.target.value)} className={field} />
                </span>
              </label>
              <label className="text-xs text-gray-400">{t('quickQty')}
                <input aria-label={t('quickQty')} inputMode="numeric" placeholder="5" value={qty} onChange={(e) => setQty(e.target.value)} className={`${field} mt-1`} />
              </label>
              <button type="submit" disabled={busy} className="mt-auto h-11 rounded-md bg-white px-6 text-sm font-bold text-brand-black hover:bg-gray-200 disabled:opacity-60">{t('quickStart')}</button>
            </div>
          </form>

          {samples.length > 0 && (
            <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-gray-400">
              <span>{t('trySample')}:</span>
              {samples.map((s) => (
                <button key={s.id} type="button" disabled={busy} onClick={() => onSample(s.id)} className="rounded-full border border-white/25 px-3 py-1 text-gray-200 hover:border-white hover:text-white disabled:opacity-60" title={t('sampleLicence', { licence: s.licence })}>{s.name}</button>
              ))}
            </div>
          )}
        </div>
        <div className="hidden aspect-[4/3] lg:block"><HeroBoard /></div>
      </div>
      <p className="mx-auto max-w-7xl px-5 pb-3 text-xs text-gray-500 sm:px-8">{t('prohibited')}</p>
      {preview && <p className="mx-auto max-w-7xl px-5 pb-8 text-xs text-amber-300/80 sm:px-8">{t('previewBanner')}</p>}
    </div>
  );
}
