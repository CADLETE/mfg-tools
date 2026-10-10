import { catalogue, type BoardSpecSnapshot, type Locale, type SessionView } from '@cadlete/schema';
import { useEffect, useRef, useState } from 'react';
import { api } from '../lib/api';
import { displayValue } from '../lib/format';
import type { T } from '../lib/i18n';

interface Props {
  session: SessionView;
  lang: Locale;
  t: T;
  busy: boolean;
  snapshot: BoardSpecSnapshot | null;
  onClose: () => void;
  onFinalize: (tick: boolean) => void;
  onStartOver: () => void;
}

export function ReviewSheet({ session, lang, t, busy, snapshot, onClose, onFinalize, onStartOver }: Props) {
  const [tick, setTick] = useState(false);
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);
  const visible = new Set(session.visible);
  const done = snapshot !== null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/50" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <aside role="dialog" aria-modal="true" aria-labelledby="review-h" className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        <header className="flex items-start justify-between gap-4 border-b border-line px-6 py-5">
          <div>
            <h2 id="review-h" className="font-heading text-2xl font-extrabold tracking-tight text-brand-black">{done ? t('doneTitle') : t('reviewTitle')}</h2>
            <p className="mt-1 text-sm text-muted">{done ? t('doneSub') : t('reviewSub')}</p>
          </div>
          <button ref={closeRef} type="button" aria-label={t('close')} onClick={onClose} className="grid h-9 w-9 shrink-0 place-items-center rounded-md text-muted hover:bg-surface">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden><path d="M2 2l10 10M12 2L2 12" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
          </button>
        </header>

        <div className="flex-1 overflow-y-auto px-6 py-4">
          {session.project.name && <p className="mb-3 text-sm font-semibold text-brand-black">{session.project.name}</p>}
          {catalogue.groups.map((g) => {
            const rows = catalogue.fields.filter((f) => f.group === g.id && visible.has(f.id));
            if (rows.length === 0) return null;
            return (
              <section key={g.id} className="mb-4">
                <h3 className="font-heading text-xs font-bold uppercase tracking-wider text-hint">{g.label[lang]}</h3>
                <dl className="mt-1 divide-y divide-line/70">
                  {rows.map((f) => {
                    const fv = session.state[f.id]!;
                    const ours = fv.source === 'default';
                    return (
                      <div key={f.id} className="grid grid-cols-[1fr_auto] gap-x-4 py-2 text-sm">
                        <dt className="text-muted">{f.label[lang]}</dt>
                        <dd className="text-right font-semibold text-brand-black">
                          {displayValue(f, fv.value, lang, session.state, t('none'))}
                          {ours && <span className="ml-2 rounded bg-warn-bg px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-warn">{t('weChose')}</span>}
                        </dd>
                      </div>
                    );
                  })}
                </dl>
              </section>
            );
          })}
        </div>

        <footer className="border-t border-line bg-surface px-6 py-4">
          {done ? (
            <div className="flex flex-wrap gap-3">
              <a href={api.snapshotUrl(session.id)} className="grid h-11 place-items-center rounded-md bg-brand-red px-5 text-sm font-bold text-white hover:opacity-90">{t('download')}</a>
              <button type="button" onClick={onStartOver} className="h-11 rounded-md border border-brand-black px-5 text-sm font-semibold text-brand-black hover:bg-white">{t('startOver')}</button>
            </div>
          ) : (
            <>
              <label className="flex cursor-pointer items-start gap-3 text-sm font-medium text-brand-black">
                <input type="checkbox" checked={tick} onChange={(e) => setTick(e.target.checked)} className="mt-0.5 h-5 w-5 shrink-0 accent-brand-red" />
                {t('finalTick')}
              </label>
              <button type="button" disabled={!tick || busy} onClick={() => onFinalize(tick)} className="mt-4 h-11 w-full rounded-md bg-brand-red text-sm font-bold text-white hover:opacity-90 disabled:cursor-not-allowed disabled:bg-surface-2 disabled:text-hint">
                {busy ? t('saving') : t('confirmSpec')}
              </button>
            </>
          )}
        </footer>
      </aside>
    </div>
  );
}
