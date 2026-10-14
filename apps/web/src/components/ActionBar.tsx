import { catalogue, type SessionView } from '@cadlete/schema';
import type { T } from '../lib/i18n';

interface Props {
  session: SessionView;
  t: T;
  busy: boolean;
  onConfirmDetected: () => void;
  onReview: () => void;
  /** Point out the next row that still needs the customer. */
  onShowLeft?: () => void;
  /** Show the "specification is below" cue. */
  hint?: boolean;
  onHint?: () => void;
}

/** Always-visible bottom bar: how far along the customer is, the one-click green confirm, and the way forward. */
export function ActionBar({ session, t, busy, onConfirmDetected, onReview, onShowLeft, hint, onHint }: Props) {
  const vis = catalogue.fields.filter((f) => session.visible.includes(f.id));
  const detectedOpen = vis.filter((f) => {
    const fv = session.state[f.id]!;
    return fv.status === 'detected' && !fv.confirmed && fv.value !== null;
  }).length;
  const { gate } = session;
  const pct = gate.total ? Math.round((gate.confirmed / gate.total) * 100) : 0;
  const ready = gate.remaining.length === 0;

  return (
    <div className="sticky bottom-0 z-30 border-t border-line bg-white/95 shadow-[0_-4px_16px_rgba(17,17,17,.06)] backdrop-blur">
      {hint && onHint && (
        <button type="button" onClick={onHint} className="absolute -top-11 left-1/2 flex -translate-x-1/2 items-center gap-2 rounded-full bg-brand-black px-4 py-2 text-xs font-semibold text-white shadow-lg hover:bg-brand-red">
          {t('specsBelow')}
          <svg className="animate-bounce" width="14" height="14" viewBox="0 0 12 12" aria-hidden><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </button>
      )}
      <div className="mx-auto flex max-w-[1500px] flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 sm:px-6">
        <div className="min-w-[180px] flex-1 sm:max-w-sm">
          <div className="flex items-baseline justify-between text-sm">
            <span className="font-semibold text-brand-black">{ready ? t('allConfirmed') : `${gate.confirmed} / ${gate.total} ${t('confirmed')}`}</span>
            <span className="text-xs text-hint">{ready ? '' : t('remaining', { n: gate.remaining.length })}</span>
          </div>
          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-surface-2" role="progressbar" aria-valuemin={0} aria-valuemax={gate.total} aria-valuenow={gate.confirmed} aria-label={t('confirmed')}>
            <div className="h-full rounded-full bg-brand-red transition-[width] duration-300" style={{ width: `${pct}%` }} />
          </div>
        </div>
        <p className="hidden flex-1 text-xs text-hint lg:block">{t('priceSoon')}</p>
        <div className="ml-auto flex items-center gap-2">
          {!ready && onShowLeft && (
            <button type="button" onClick={onShowLeft} className="h-10 rounded-md border border-brand-red px-4 text-sm font-semibold text-brand-red hover:bg-red-light">
              {t('showLeft', { n: gate.remaining.length })}
            </button>
          )}
          {detectedOpen > 0 && (
            <button type="button" disabled={busy} onClick={onConfirmDetected} className="h-10 rounded-md border border-ok px-4 text-sm font-semibold text-ok hover:bg-ok-bg disabled:opacity-60">
              {t('confirmDetected', { n: detectedOpen })}
            </button>
          )}
          <button type="button" disabled={busy || !ready} onClick={onReview} className="h-10 rounded-md bg-brand-red px-5 text-sm font-bold text-white hover:opacity-90 disabled:cursor-not-allowed disabled:bg-surface-2 disabled:text-hint">
            {t('reviewAndConfirm')}
          </button>
        </div>
      </div>
    </div>
  );
}
