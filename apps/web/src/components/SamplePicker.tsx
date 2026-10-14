import type { Sample } from '@cadlete/schema';
import { useEffect, useRef } from 'react';
import type { T } from '../lib/i18n';

interface Props {
  t: T;
  samples: Sample[];
  busy: boolean;
  onPick: (id: string) => void;
  onClose: () => void;
}

/** Real open-source boards to try the tool with, grouped simple to complex. Opened from the "Try Sample Boards" button. */
export function SamplePicker({ t, samples, busy, onPick, onClose }: Props) {
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  const simple = samples.filter((s) => (s.layers ?? 2) <= 2);
  const complex = samples.filter((s) => (s.layers ?? 2) > 2).sort((a, b) => (a.layers ?? 0) - (b.layers ?? 0) || a.name.localeCompare(b.name));
  const groups: [string, Sample[]][] = [[t('samplesSimple'), simple], [t('samplesComplex'), complex]];

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-labelledby="samples-h" className="flex max-h-[88vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white text-brand-black shadow-2xl">
        <header className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
          <div>
            <h2 id="samples-h" className="font-heading text-xl font-extrabold">{t('samplesTitle')}</h2>
            <p className="mt-0.5 text-sm text-muted">{t('samplesHint')}</p>
          </div>
          <button ref={closeRef} type="button" aria-label={t('close')} onClick={onClose} className="grid h-9 w-9 shrink-0 place-items-center rounded-md text-muted hover:bg-surface">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden><path d="M2 2l10 10M12 2L2 12" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
          </button>
        </header>
        <div className="overflow-y-auto px-6 py-4">
          {groups.map(([title, list]) =>
            list.length === 0 ? null : (
              <section key={title} className="mb-5 last:mb-0">
                <h3 className="mb-2 font-heading text-xs font-bold uppercase tracking-wider text-hint">{title}</h3>
                <ul className="grid gap-2.5 sm:grid-cols-2">
                  {list.map((s) => (
                    <li key={s.id}>
                      <button
                        type="button" disabled={busy} onClick={() => onPick(s.id)}
                        className="flex h-full w-full flex-col rounded-xl border border-line bg-white p-3.5 text-left transition-colors hover:border-brand-black hover:bg-surface disabled:opacity-60"
                      >
                        <span className="font-heading text-sm font-bold">{s.name}</span>
                        {s.tag && <span className="mt-0.5 font-body text-xs font-semibold text-brand-red">{s.tag}</span>}
                        <span className="mt-1 line-clamp-2 font-body text-xs font-normal text-muted">{s.description}</span>
                        <span className="mt-auto pt-2 font-body text-[11px] font-normal text-hint">{t('sampleLicence', { licence: s.licence })}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            ),
          )}
        </div>
      </div>
    </div>
  );
}
