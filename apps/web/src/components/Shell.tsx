import type { Locale } from '@cadlete/schema';
import type { ReactNode } from 'react';
import type { T } from '../lib/i18n';

const SITE = 'https://cadletedesigns.com';

function Icon({ d }: { d: string }) {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
      <path d={d} />
    </svg>
  );
}

function RailItem({ href, onClick, icon, label }: { href?: string; onClick?: () => void; icon: string; label: string }) {
  const cls = 'group/item flex h-11 items-center gap-3 rounded-lg px-3 text-sm font-semibold text-gray-200 hover:bg-white/10 hover:text-white';
  const inner = (
    <>
      <span className="grid h-7 w-7 shrink-0 place-items-center rounded-md bg-brand-red text-white"><Icon d={icon} /></span>
      <span className="whitespace-nowrap opacity-0 transition-opacity group-hover/rail:opacity-100 group-focus-within/rail:opacity-100">{label}</span>
    </>
  );
  return href ? <a className={cls} href={href} target="_blank" rel="noopener">{inner}</a> : <button type="button" className={`${cls} w-full text-left`} onClick={onClick}>{inner}</button>;
}

export function Shell({ lang, setLang, t, onNew, embed, children }: { lang: Locale; setLang: (l: Locale) => void; t: T; onNew: () => void; embed: boolean; children: ReactNode }) {
  if (embed) {
    return (
      <div className="bg-surface px-3 py-4 sm:px-5">
        <div className="mb-3 flex justify-end"><LangToggle lang={lang} setLang={setLang} label={t('language')} dark={false} /></div>
        {children}
      </div>
    );
  }
  return (
    <div className="min-h-screen bg-surface">
      <aside className="group/rail fixed inset-y-0 left-0 z-40 hidden w-[72px] flex-col bg-brand-black px-3 py-4 transition-[width] duration-200 hover:w-60 focus-within:w-60 md:flex">
        <a href={SITE} target="_blank" rel="noopener" aria-label={t('brandTag')} className="mb-6 flex h-11 items-center gap-3 px-1.5">
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-white font-heading text-base font-extrabold text-brand-red">C</span>
          <span className="whitespace-nowrap font-heading text-sm font-extrabold text-white opacity-0 transition-opacity group-hover/rail:opacity-100 group-focus-within/rail:opacity-100">{t('brandTag')}</span>
        </a>
        <nav className="flex flex-1 flex-col gap-1" aria-label="Main">
          <RailItem onClick={onNew} icon="M12 5v14M5 12h14" label={t('newProject')} />
          <RailItem href={`${SITE}/contact/`} icon="M4 5h16v11H8l-4 4z" label={t('consultExpert')} />
          <RailItem href={`${SITE}/contact/`} icon="M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z" label={t('contactUs')} />
        </nav>
        <div className="flex px-1"><LangToggle lang={lang} setLang={setLang} label={t('language')} dark vertical /></div>
      </aside>
      <header className="flex items-center justify-between bg-brand-black px-4 py-3 md:hidden">
        <a href={SITE} className="font-heading text-sm font-extrabold text-white">{t('brandTag')}</a>
        <LangToggle lang={lang} setLang={setLang} label={t('language')} dark />
      </header>
      <div className="md:pl-[72px]">{children}</div>
    </div>
  );
}

export function LangToggle({ lang, setLang, label, dark, vertical }: { lang: Locale; setLang: (l: Locale) => void; label: string; dark: boolean; vertical?: boolean }) {
  return (
    <div role="group" aria-label={label} className={`inline-flex ${vertical ? 'flex-col' : ''} overflow-hidden rounded-md border text-xs font-semibold ${dark ? 'border-white/20' : 'border-line'}`}>
      {(['en', 'de'] as Locale[]).map((l) => (
        <button key={l} type="button" aria-pressed={lang === l} onClick={() => setLang(l)}
          className={`px-2.5 py-1.5 uppercase ${lang === l ? 'bg-brand-red text-white' : dark ? 'bg-transparent text-gray-300 hover:bg-white/10' : 'bg-white text-muted hover:bg-surface'}`}>{l}</button>
      ))}
    </div>
  );
}
