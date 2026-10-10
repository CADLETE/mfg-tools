import { catalogue, getField, isVisible, type Locale, type SessionView } from '@cadlete/schema';
import { ESSENTIALS_GROUP } from '../lib/layout';
import type { T } from '../lib/i18n';
import { groupStats } from './SpecPage';
import { SpecField, type Acts } from './SpecField';

interface Props {
  session: SessionView;
  lang: Locale;
  t: T;
  busy: boolean;
  act: Acts;
  onStandard: (group: string) => void;
}

/** The few choices every order needs, in a narrow panel beside the viewer: type, size, quantity, layers, material, thickness. */
export function Essentials({ session, lang, t, busy, act, onStandard }: Props) {
  const rows = catalogue.fields.filter((f) => f.group === ESSENTIALS_GROUP && f.id !== 'sizeY' && (isVisible(f, session.state) || f.showDisabled));
  const st = groupStats(session, ESSENTIALS_GROUP);
  return (
    <section aria-labelledby="essentials-h" className="flex flex-col rounded-xl border border-line bg-white shadow-[0_1px_2px_rgba(17,17,17,.04)] lg:h-full">
      <header className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h2 id="essentials-h" className="font-heading text-base font-bold text-brand-black">{t('essentialsTitle')}</h2>
          <p className="text-xs text-hint">{t('cardProgress', { done: st.done, total: st.total })}</p>
        </div>
        {st.standardable > 0 && (
          <button type="button" disabled={busy} onClick={() => onStandard(ESSENTIALS_GROUP)} className="h-8 shrink-0 rounded-md border border-brand-black px-3 text-xs font-semibold text-brand-black hover:bg-brand-black hover:text-white disabled:opacity-50">
            {t('standardOptions')}
          </button>
        )}
      </header>
      <div className="flex flex-1 flex-col divide-y divide-line/70 px-4 [&>div]:flex [&>div]:flex-1 [&>div]:items-center [&>div>*]:w-full">
        {rows.map((f) => (
          <SpecField key={f.id} field={f} session={session} lang={lang} t={t} busy={busy} act={act} compact sizeSibling={f.id === 'sizeX' ? getField('sizeY') : undefined} />
        ))}
      </div>
    </section>
  );
}
