import { catalogue, type Answer, type AppConfig, type BoardSpecSnapshot, type Locale, type Sample, type SessionView } from '@cadlete/schema';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActionBar } from './components/ActionBar';
import { BoardViewer } from './components/BoardViewer';
import { Essentials } from './components/Essentials';
import { ReviewSheet } from './components/ReviewSheet';
import { Shell } from './components/Shell';
import { SpecPage } from './components/SpecPage';
import { AuditContext, FlashContext } from './components/ui/Controls';
import { StartScreen, type QuickStart } from './components/StartScreen';
import { ApiError, api } from './lib/api';
import { parseAllowedOrigins, readContext, startHeightReporter } from './lib/embed';

/** Options are only final once suppliers have confirmed them (see docs/CAPABILITY_CROSSCHECK.md). Set VITE_GO_LIVE=1 at that point. */
const PREVIEW = import.meta.env.VITE_GO_LIVE !== '1';
const NO_FLASH: ReadonlySet<string> = new Set();
const FLASH_MS = 5000;
import { errorText, makeT } from './lib/i18n';
import { ensureVisible, pendingIds } from './lib/pending';

export default function App() {
  const ctx = useMemo(() => readContext(window.location.search, navigator.language), []);
  const [lang, setLang] = useState<Locale>(ctx.lang);
  const t = useMemo(() => makeT(lang), [lang]);
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [session, setSession] = useState<SessionView | null>(null);
  const [review, setReview] = useState(false);
  const [snapshot, setSnapshot] = useState<BoardSpecSnapshot | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [audit, setAudit] = useState(ctx.audit);
  const [name, setName] = useState('');
  const specRef = useRef<HTMLDivElement>(null);
  const [flash, setFlash] = useState<ReadonlySet<string>>(NO_FLASH);
  const flashTimer = useRef<number | undefined>(undefined);
  const [specSeen, setSpecSeen] = useState(false);

  useEffect(() => {
    document.documentElement.lang = lang;
    const u = new URL(window.location.href);
    u.searchParams.set('lang', lang);
    window.history.replaceState(null, '', u);
  }, [lang]);
  useEffect(() => {
    const u = new URL(window.location.href);
    if (audit) u.searchParams.set('audit', '1');
    else u.searchParams.delete('audit');
    window.history.replaceState(null, '', u);
  }, [audit]);
  // the 'specification is below' cue stays until the customer has scrolled the specification into view
  useEffect(() => {
    const el = specRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(([e]) => e?.isIntersecting && setSpecSeen(true), { rootMargin: '0px 0px -140px 0px', threshold: 0.15 });
    io.observe(el);
    return () => io.disconnect();
  }, [session?.id]);
  useEffect(() => setSpecSeen(false), [session?.id]);
  useEffect(() => setName(session?.project.name ?? ''), [session?.id, session?.project.name]);
  useEffect(() => startHeightReporter(ctx, parseAllowedOrigins(import.meta.env.VITE_EMBED_PARENT_ORIGINS as string | undefined)), [ctx]);
  useEffect(() => {
    api.config().then(setConfig).catch(() => {});
    api.samples().then(setSamples).catch(() => {});
  }, []);

  const run = useCallback(
    async <R,>(fn: () => Promise<R>, then?: (v: R) => void): Promise<void> => {
      setBusy(true);
      setError(null);
      try {
        const v = await fn();
        then?.(v);
      } catch (e) {
        const err = e instanceof ApiError ? e : new ApiError('generic', '', 0);
        setError(err.code === 'network' ? t('errNetwork') : errorText(t, err.code, err.message));
        if (err.code === 'not_found') {
          setSession(null);
          setReview(false);
        }
      } finally {
        setBusy(false);
      }
    },
    [t],
  );

  const open = (v: SessionView) => {
    setSession(v);
    setSnapshot(null);
    setReview(false);
    window.scrollTo({ top: 0 });
  };
  const apply = (v: SessionView) => setSession(v);
  const sid = session?.id ?? '';
  const startOver = () => {
    setSession(null);
    setSnapshot(null);
    setReview(false);
    setError(null);
  };

  const quickStart = (q: QuickStart) =>
    run(async () => {
      let v = await api.blank();
      v = await api.edit(v.id, 'layers', q.layers);
      if (q.x !== null && q.y !== null) {
        v = await api.edit(v.id, 'sizeX', q.x);
        v = await api.edit(v.id, 'sizeY', q.y);
      }
      if (q.qty !== null && q.qty >= 1) v = await api.edit(v.id, 'quantity', Math.round(q.qty));
      return v;
    }, open);

  /** Confirms the green (detected) rows of every card in turn. */
  /** Makes the rows that still need the customer pulse (all of them, or one card's, or just the next one) and brings the first into view. */
  const showPending = (v: SessionView, group?: string, firstOnly = false) => {
    let ids = pendingIds(v, group);
    if (firstOnly) ids = ids.slice(0, 1);
    window.clearTimeout(flashTimer.current);
    setFlash(ids.length ? new Set(ids) : NO_FLASH);
    if (ids.length) {
      window.setTimeout(() => ensureVisible(ids[0]!), 200); // after a collapsed card has opened
      flashTimer.current = window.setTimeout(() => setFlash(NO_FLASH), FLASH_MS);
    }
  };
  useEffect(() => () => window.clearTimeout(flashTimer.current), []);

  const confirmDetected = () =>
    run(async () => {
      let v = session!;
      for (const g of catalogue.groups) {
        const has = catalogue.fields.some((f) => f.group === g.id && v.visible.includes(f.id) && v.state[f.id]!.status === 'detected' && !v.state[f.id]!.confirmed && v.state[f.id]!.value !== null);
        if (has) v = await api.confirmGroup(v.id, g.id);
      }
      return v;
    }, (v) => { apply(v); showPending(v); });

  const act = {
    edit: (id: string, value: Answer) => run(() => api.edit(sid, id, value), apply),
    confirm: (id: string) => run(() => api.confirm(sid, id), apply),
    accept: (id: string) => run(() => api.accept(sid, id), apply),
  };

  const content = !session ? (
    <StartScreen t={t} config={config} samples={samples} busy={busy} error={error} preview={PREVIEW} onFiles={(f) => run(() => api.upload(f), open)} onSample={(id) => run(() => api.fromSample(id), open)} onQuick={quickStart} embed={ctx.embed} />
  ) : (
    <>
      {PREVIEW && (
        <div className="border-b border-warn/20 bg-warn-bg px-4 py-1.5 text-center text-xs text-warn">
          {t('previewBanner')}{' '}
          <button type="button" onClick={() => setAudit((a) => !a)} className="font-semibold underline underline-offset-2">{audit ? t('previewAuditOff') : t('previewAudit')}</button>
        </div>
      )}
      <div className="mx-auto max-w-[1500px] px-4 pb-10 pt-5 sm:px-6">
        <div className="mb-4 flex flex-wrap items-center gap-x-6 gap-y-2">
          <input
            value={name} maxLength={80} placeholder={t('untitled')} aria-label={t('projectName')}
            onChange={(e) => setName(e.target.value)} onBlur={() => name !== session.project.name && run(() => api.setProject(sid, name, session.project.notes), apply)}
            className="h-10 w-full min-w-0 rounded-md border border-transparent bg-transparent px-2 font-heading text-lg font-bold text-brand-black outline-none placeholder:text-hint hover:border-line focus:border-brand-black focus:bg-white sm:w-72"
          />
          <ol className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs" aria-label="Progress">
            {[t('stepUpload'), t('stepSpec'), t('stepReview'), `${t('stepQuote')} (${t('soon')})`].map((label, i) => {
              const current = snapshot ? 2 : 1;
              return (
                <li key={label} aria-current={i === current ? 'step' : undefined} className={`flex items-center gap-1.5 ${i === current ? 'font-semibold text-brand-black' : i < current ? 'text-muted' : 'text-hint'}`}>
                  <span className={`grid h-5 w-5 place-items-center rounded-full text-[10px] font-bold ${i < current ? 'bg-brand-black text-white' : i === current ? 'bg-brand-red text-white' : 'bg-surface-2 text-hint'}`}>{i < current ? '✓' : i + 1}</span>
                  {label}
                </li>
              );
            })}
          </ol>
          <button type="button" onClick={startOver} className="ml-auto text-xs font-semibold text-muted underline-offset-2 hover:text-brand-black hover:underline">{t('newUpload')}</button>
        </div>
        {error && <div role="alert" className="mb-4 rounded-lg border border-need bg-need-bg p-3 text-sm text-need">{error}</div>}
        {session.notes.some((n) => n.startsWith('No Gerber')) && <div className="mb-4 rounded-lg border border-line bg-white p-3 text-sm text-muted">{t('noGerberNote')}</div>}
        {session.conflicts.map((c) => (
          <div key={c.fieldId} role="alert" className="mb-3 rounded-lg border border-warn bg-warn-bg p-3 text-sm text-warn"><strong className="font-heading">{t('conflictTitle')}.</strong> {c.message}</div>
        ))}

        <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[minmax(0,1fr)_440px]">
          <div>
            <BoardViewer
              session={session} t={t} busy={busy} maxMb={config?.maxUploadMb ?? 50} embed={ctx.embed}
              onFiles={(f) => run(() => api.upload(f), open)}
              onAssign={(n, use, side) => run(() => api.assignRole(sid, n, use, side), apply)}
            />
          </div>
          <Essentials session={session} lang={lang} t={t} busy={busy} act={act} onStandard={(g) => run(() => api.acceptStandard(sid, g), (v) => { apply(v); showPending(v, g); })} />
        </div>

        <div ref={specRef} className="mt-6 scroll-mt-4">
          <SpecPage session={session} lang={lang} t={t} busy={busy} act={act} onStandard={(g) => run(() => api.acceptStandard(sid, g), (v) => { apply(v); showPending(v, g); })} />
        </div>
      </div>
      <ActionBar session={session} t={t} busy={busy} onConfirmDetected={confirmDetected} onShowLeft={() => showPending(session, undefined, true)} onReview={() => setReview(true)} hint={!specSeen} onHint={() => specRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })} />
      {review && (
        <ReviewSheet session={session} lang={lang} t={t} busy={busy} snapshot={snapshot} onClose={() => setReview(false)} onStartOver={startOver}
          onFinalize={(tick) => run(() => api.finalize(sid, tick), (snap) => { setSnapshot(snap); setSession({ ...session, finalized: true }); })} />
      )}
    </>
  );

  return (
    <AuditContext.Provider value={audit}>
      <FlashContext.Provider value={flash}>
        <Shell lang={lang} setLang={setLang} t={t} onNew={startOver} embed={ctx.embed}>{content}</Shell>
      </FlashContext.Provider>
    </AuditContext.Provider>
  );
}
