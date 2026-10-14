import type { Locale } from '@cadlete/schema';
import { useState, type ReactNode } from 'react';
import type { T } from '../lib/i18n';

const SITE = 'https://cadletedesigns.com';

/* Line icons, 24 x 24, drawn for this tool. */
const ICON = {
  plus: 'M12 5v14M5 12h14',
  designs: 'M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V7z',
  orders: 'M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3zM4 7.5l8 4.5 8-4.5M12 12v9',
  chat: 'M4 5h16v11H9l-5 4V5z',
  phone: 'M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z',
  site: 'M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c2.5 2.5 3.5 5.5 3.5 9s-1 6.5-3.5 9c-2.5-2.5-3.5-5.5-3.5-9s1-6.5 3.5-9z',
} as const;

function Icon({ d, size = 22 }: { d: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d={d} />
    </svg>
  );
}

interface ItemProps {
  icon: string;
  label: string;
  /** One short word for the narrow menu, where the label sits under the icon. */
  short: string;
  open: boolean;
  active?: boolean;
  soon?: string;
  href?: string;
  onClick?: () => void;
}

/** One menu entry. Collapsed: icon with its label under it. Open: icon and label on one row. */
function NavItem({ icon, label, short, open, active, soon, href, onClick }: ItemProps) {
  const base = `relative flex w-full rounded-xl outline-none transition-colors focus-visible:ring-2 focus-visible:ring-white ${open ? 'h-12 items-center gap-3.5 px-3.5' : 'flex-col items-center justify-center gap-1.5 py-3'}`;
  const tone = soon ? 'cursor-default text-gray-400' : active ? 'bg-white/10 text-white' : 'text-gray-300 hover:bg-white/[.07] hover:text-white';
  const inner = (
    <>
      {active && <span aria-hidden className="absolute left-0 top-1/2 h-6 w-[3px] -translate-y-1/2 rounded-r bg-brand-red" />}
      <Icon d={icon} />
      <span className={open ? 'min-w-0 flex-1 truncate text-left text-sm font-semibold' : 'w-full truncate text-center text-xs font-semibold leading-none'}>{open ? label : short}</span>
      {soon && open && <span className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-gray-400">{soon}</span>}
    </>
  );
  if (soon) return <div className={`${base} ${tone}`} aria-disabled="true" title={`${label} (${soon})`}>{inner}</div>;
  if (href) return <a className={`${base} ${tone}`} href={href} target="_blank" rel="noopener" aria-current={active ? 'page' : undefined}>{inner}</a>;
  return <button type="button" className={`${base} ${tone}`} onClick={onClick} aria-current={active ? 'page' : undefined}>{inner}</button>;
}

interface ShellProps {
  lang: Locale;
  setLang: (l: Locale) => void;
  t: T;
  onNew: () => void;
  embed: boolean;
  children: ReactNode;
}

export function Shell({ lang, setLang, t, onNew, embed, children }: ShellProps) {
  // The menu stays narrow and takes no room from the page; it opens over the page while the pointer or the keyboard is in it.
  const [open, setOpen] = useState(false);

  if (embed) {
    return (
      <div className="bg-surface px-3 py-4 sm:px-5">
        <div className="mb-3 flex justify-end"><LangToggle lang={lang} setLang={setLang} label={t('language')} dark={false} /></div>
        <main id="main" tabIndex={-1}>{children}</main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-surface">
      <a href="#main" className="sr-only z-[70] rounded-md bg-white px-4 py-2 text-sm font-bold text-brand-black focus:not-sr-only focus:fixed focus:left-4 focus:top-4">{t('skipToMain')}</a>
      <aside
        aria-label="Main"
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOpen(false); }}
        className={`fixed inset-y-0 left-0 z-50 hidden flex-col overflow-hidden bg-brand-black py-5 transition-[width,box-shadow] duration-200 md:flex ${open ? 'w-[248px] px-4 shadow-[8px_0_32px_rgba(0,0,0,.45)]' : 'w-[88px] px-2.5'}`}
      >
        <a href={SITE} target="_blank" rel="noopener" aria-label={t('brandTag')} className={`mb-5 flex items-center gap-3 ${open ? 'px-2' : 'justify-center'}`}>
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-white font-heading text-lg font-extrabold text-brand-red">C</span>
          {open && <span className="font-heading text-[15px] font-extrabold leading-tight text-white">{t('brandTag')}</span>}
        </a>

        <nav className="flex flex-col gap-2" aria-label="Main menu">
          <NavItem icon={ICON.plus} label={t('newProject')} short={t('navShortNew')} open={open} active onClick={onNew} />
          <NavItem icon={ICON.designs} label={t('navDesigns')} short={t('navShortDesigns')} open={open} soon={t('soon')} />
          <NavItem icon={ICON.orders} label={t('navOrders')} short={t('navShortOrders')} open={open} soon={t('soon')} />
        </nav>

        <div className="mt-auto flex flex-col gap-2">
          {open && (
            <div className="mb-2 rounded-xl bg-white/[.06] p-3">
              <p className="font-heading text-[13px] font-bold text-white">{t('navHelpTitle')}</p>
              <p className="mt-1 text-xs leading-relaxed text-gray-400">{t('navHelpText')}</p>
            </div>
          )}
          <NavItem icon={ICON.chat} label={t('consultExpert')} short={t('navShortExpert')} open={open} href={`${SITE}/contact/`} />
          <NavItem icon={ICON.phone} label={t('contactUs')} short={t('navShortContact')} open={open} href={`${SITE}/contact/`} />
          <NavItem icon={ICON.site} label={t('navWebsite')} short={t('navShortWebsite')} open={open} href={SITE} />
          <div className={`mt-2 flex items-center gap-2 border-t border-white/10 pt-3 ${open ? 'justify-start px-1' : 'flex-col'}`}>
            <LangToggle lang={lang} setLang={setLang} label={t('language')} dark vertical={!open} />
          </div>
        </div>
      </aside>

      <header className="flex items-center justify-between bg-brand-black px-4 py-3 md:hidden">
        <a href={SITE} className="font-heading text-sm font-extrabold text-white">{t('brandTag')}</a>
        <LangToggle lang={lang} setLang={setLang} label={t('language')} dark />
      </header>
      <main id="main" tabIndex={-1} className="outline-none md:pl-[88px]">{children}</main>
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
