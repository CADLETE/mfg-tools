import type { AppConfig, Sample } from '@cadlete/schema';
import { useRef, useState } from 'react';
import type { T } from '../lib/i18n';
import { Art } from './art/Art';
import { HeroShowcase } from './HeroShowcase';
import { JourneyStrip } from './JourneyStrip';
import { SamplePicker } from './SamplePicker';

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

const FOCUS = 'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white';

export function StartScreen({ t, config, samples, busy, error, onFiles, onSample, onQuick, preview }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [layers, setLayers] = useState(2);
  const [x, setX] = useState('');
  const [y, setY] = useState('');
  const [qty, setQty] = useState('');
  const [picking, setPicking] = useState(false);
  const pick = (list: FileList | null) => list && list.length > 0 && onFiles(Array.from(list));
  const num = (s: string) => (s.trim() !== '' && Number.isFinite(Number(s)) ? Number(s) : null);
  const field = `h-11 w-full rounded-lg bg-white px-3.5 text-base text-brand-black outline-none placeholder:text-hint ${FOCUS}`;

  return (
    <div className="bg-brand-black text-white">
      {/* 1. What we promise, and the one thing to do: upload */}
      <section aria-labelledby="hero-h" className="mx-auto grid max-w-7xl items-center gap-10 px-6 py-8 sm:px-10 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,.9fr)] lg:gap-14 lg:py-10">
        <div>
          <p className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-white/5 px-3.5 py-1.5 text-sm font-semibold text-gray-100">
            <span aria-hidden className="h-2 w-2 rounded-full bg-brand-red" />
            {t('heroEyebrow')}
          </p>
          <h1 id="hero-h" className="mt-5 font-heading text-4xl font-extrabold leading-[1.1] tracking-tight sm:text-5xl lg:text-[2.9rem]">{t('heroTitle')}</h1>
          <p className="mt-4 max-w-xl text-base leading-7 text-gray-300 sm:text-[17px]">{t('heroSub')}</p>

          <div
            onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); if (!busy) pick(e.dataTransfer.files); }}
            className={`mt-6 rounded-2xl border-2 border-dashed p-5 transition-colors sm:p-6 ${over ? 'border-brand-red bg-brand-red/10' : 'border-white/30 bg-white/[.04]'}`}
          >
            <div className="flex items-center gap-5">
              <div aria-hidden className="hidden h-14 w-20 shrink-0 sm:block"><Art name="upload" /></div>
              <div className="min-w-0">
                <h2 className="font-heading text-xl font-bold">{busy ? t('uploading') : t('dropTitle')}</h2>
                <p role="status" className="sr-only">{busy ? t('uploading') : ''}</p>
                <p className="mt-1.5 text-[15px] leading-relaxed text-gray-300">{t('dropHint', { mb: config?.maxUploadMb ?? 50 })}</p>
              </div>
            </div>
            <input ref={input} type="file" multiple hidden onChange={(e) => { pick(e.target.files); e.target.value = ''; }} aria-label={t('browse')} />
            <div className="mt-5 flex flex-wrap gap-3">
              <button type="button" disabled={busy} onClick={() => input.current?.click()} className={`h-12 min-w-40 rounded-lg bg-brand-red px-7 text-base font-bold text-white hover:opacity-90 disabled:opacity-60 ${FOCUS}`}>{t('browse')}</button>
              {samples.length > 0 && (
                <button type="button" onClick={() => setPicking(true)} className={`inline-flex h-12 items-center gap-2.5 rounded-lg border border-white/40 px-5 text-base font-semibold text-white hover:border-white hover:bg-white/10 ${FOCUS}`}>
                  <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg>
                  {t('samplesButton')}
                  <span className="rounded-full bg-white/15 px-2 py-0.5 text-xs font-bold">{samples.length}</span>
                </button>
              )}
            </div>
          </div>

          {/* No files yet: the other way in, right under the upload box so both are on the first screen */}
          <form
            aria-labelledby="quick-h"
            className="mt-4 rounded-2xl border border-white/15 bg-white/[.06] p-5 sm:p-6"
            onSubmit={(e) => { e.preventDefault(); onQuick({ layers, x: num(x), y: num(y), qty: num(qty) }); }}
          >
            <h2 id="quick-h" className="font-heading text-lg font-bold">{t('quickTitle')}</h2>
            <p className="mt-1 text-sm text-gray-300">{t('quickIntro')}</p>
            <div className="mt-4 grid gap-x-5 gap-y-4 sm:grid-cols-2">
              <fieldset>
                <legend className="mb-1.5 text-sm font-semibold text-gray-200">{t('quickLayers')}</legend>
                <div role="radiogroup" aria-label={t('quickLayers')} className="flex gap-2">
                  {[1, 2, 4, 6].map((n) => (
                    <button key={n} type="button" role="radio" aria-checked={layers === n} onClick={() => setLayers(n)} className={`h-11 w-11 rounded-lg text-base font-bold ${FOCUS} ${layers === n ? 'bg-brand-red text-white' : 'bg-white text-brand-black hover:bg-gray-200'}`}>{n}</button>
                  ))}
                </div>
              </fieldset>
              <label>
                <span className="mb-1.5 block text-sm font-semibold text-gray-200">{t('quickQty')}</span>
                <input aria-label={t('quickQty')} inputMode="numeric" placeholder="5" value={qty} onChange={(e) => setQty(e.target.value)} className={field} />
              </label>
              <div>
                <span className="mb-1.5 block text-sm font-semibold text-gray-200">{t('quickSize')}</span>
                <div className="flex items-center gap-2">
                  <input aria-label={t('sizeX')} inputMode="decimal" placeholder="100" value={x} onChange={(e) => setX(e.target.value)} className={field} />
                  <span aria-hidden className="text-gray-400">×</span>
                  <input aria-label={t('sizeY')} inputMode="decimal" placeholder="100" value={y} onChange={(e) => setY(e.target.value)} className={field} />
                </div>
              </div>
              <button type="submit" disabled={busy} className={`h-11 self-end rounded-lg bg-white px-8 text-base font-bold text-brand-black hover:bg-gray-200 disabled:opacity-60 ${FOCUS}`}>{t('quickStart')}</button>
            </div>
          </form>
          {error && <div role="alert" className="mt-4 rounded-lg border border-need bg-need-bg p-4 text-sm text-need">{error}</div>}
        </div>
        <div className="hidden h-[520px] lg:block"><HeroShowcase t={t} busy={busy} onOpen={onSample} /></div>
      </section>

      {/* 2. How we deliver: one slim animated line */}
      <JourneyStrip t={t} />

      {/* 3. Why us */}
      <section aria-labelledby="why-h" className="mx-auto max-w-7xl px-6 py-16 sm:px-10">
        <h2 id="why-h" className="font-heading text-2xl font-extrabold tracking-tight sm:text-3xl">{t('whyTitle')}</h2>
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          <div className="rounded-2xl border border-white/10 p-7">
            <h3 className="font-heading text-lg font-bold text-gray-200">{t('whyBareTitle')}</h3>
            <p className="mt-3 text-base leading-relaxed text-gray-300">{t('whyBareText')}</p>
          </div>
          <div className="rounded-2xl border-2 border-brand-red bg-brand-red/10 p-7">
            <h3 className="font-heading text-lg font-bold">{t('whyUsTitle')}</h3>
            <p className="mt-3 text-base leading-relaxed text-gray-100">{t('whyUsText')}</p>
          </div>
        </div>
        <ul className="mt-8 flex flex-wrap gap-x-8 gap-y-3 text-[15px] font-semibold text-gray-200">
          {(['trustTeam', 'trustIp', 'trustIso'] as const).map((k) => (
            <li key={k} className="flex items-center gap-2">
              <svg aria-hidden width="16" height="16" viewBox="0 0 12 12" className="text-brand-red"><path d="M2 6.5l2.5 2.5L10 3.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
              {t(k)}
            </li>
          ))}
        </ul>
      </section>

      {picking && <SamplePicker t={t} samples={samples} busy={busy} onPick={(id) => { setPicking(false); onSample(id); }} onClose={() => setPicking(false)} />}

      <footer className="mx-auto max-w-7xl space-y-2 px-6 pb-12 pt-8 text-sm leading-relaxed text-gray-400 sm:px-10">
        <p>{t('prohibited')}</p>
        {preview && <p className="text-amber-300">{t('previewBanner')}</p>}
      </footer>
    </div>
  );
}
