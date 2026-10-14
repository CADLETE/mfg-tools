import { catalogue, getField, isVisible, type Locale, type SessionView } from '@cadlete/schema';
import { useContext, useEffect, useState } from 'react';
import { displayValue } from '../lib/format';
import type { T } from '../lib/i18n';
import { ESSENTIALS_GROUP, OPEN_CARDS } from '../lib/layout';
import { SpecField, type Acts } from './SpecField';
import { FlashContext, SectionCard } from './ui/Controls';

interface Props {
  session: SessionView;
  lang: Locale;
  t: T;
  busy: boolean;
  act: Acts;
  onStandard: (group: string) => void;
}

export function groupStats(session: SessionView, group: string) {
  const fields = catalogue.fields.filter((f) => f.group === group && session.visible.includes(f.id));
  let done = 0;
  const open = { detected: 0, check: 0, needed: 0 };
  let standardable = 0;
  for (const f of fields) {
    const fv = session.state[f.id]!;
    if (fv.confirmed) done++;
    else {
      open[fv.status]++;
      if (fv.status === 'needed' && (fv.value !== null || (fv.suggested !== null && fv.suggested !== undefined))) standardable++;
    }
  }
  return { total: fields.length, done, open, standardable };
}

/** The choices in a card, in one line, so a collapsed card still tells the customer what is set. */
const LABELLED_GROUPS = new Set(['edge', 'quality']); // values like "Standard" or "Class 2" need their label to make sense

export function valueSummary(session: SessionView, group: string, lang: Locale, none: string): string {
  const parts: string[] = [];
  for (const f of catalogue.fields) {
    if (f.group !== group || f.kind === 'text' || !session.visible.includes(f.id) || f.id === 'sizeY') continue;
    const fv = session.state[f.id]!;
    const v = fv.value ?? fv.suggested ?? null;
    if (v === null || (Array.isArray(v) && v.length === 0)) continue;
    const text = displayValue(f, v, lang, session.state, none);
    const chosen = f.options?.find((o) => o.value === v);
    if (chosen?.logical && (v === 'no' || v === 'none')) continue; // "no gold fingers" is not worth a word
    if (v === 'yes') parts.push(f.label[lang]); // a Yes toggle: its label says it all
    else parts.push(LABELLED_GROUPS.has(group) && !Array.isArray(v) ? `${f.label[lang]}: ${text}` : text);
  }
  return parts.join(' · ');
}

export function SpecPage({ session, lang, t, busy, act, onStandard }: Props) {
  const [openCards, setOpenCards] = useState<Set<string>>(new Set(OPEN_CARDS));
  // a card that holds a row that still needs the customer opens by itself when that row is pointed out
  const flash = useContext(FlashContext);
  useEffect(() => {
    const groups = catalogue.fields.filter((f) => flash.has(f.id) || (f.id === 'sizeY' && flash.has('sizeX'))).map((f) => f.group);
    if (groups.length) setOpenCards((s) => new Set([...s, ...groups]));
  }, [flash]);
  const toggle = (id: string) => setOpenCards((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });

  return (
    <div className="flex flex-col gap-3">
      <div className="px-1">
        <h2 className="font-heading text-lg font-bold text-brand-black">{t('moreOptions')}</h2>
        <p className="mt-0.5 text-sm text-hint">{t('moreOptionsHint')}</p>
      </div>
      {catalogue.groups.filter((g) => g.id !== ESSENTIALS_GROUP).map((g) => {
        const st = groupStats(session, g.id);
        if (st.total === 0) return null;
        const rows = catalogue.fields.filter((f) => f.group === g.id && f.id !== 'sizeY' && (isVisible(f, session.state) || f.showDisabled));
        const complete = st.done === st.total;
        const isOpen = openCards.has(g.id);
        const values = isOpen ? '' : valueSummary(session, g.id, lang, t('none'));
        return (
          <SectionCard
            key={g.id}
            id={`card-${g.id}`}
            title={g.label[lang]}
            open={isOpen}
            onToggle={() => toggle(g.id)}
            summary={
              <>
                <span className={complete ? 'font-semibold text-brand-black' : ''}>{t('cardProgress', { done: st.done, total: st.total })}</span>
                {!complete && (
                  <span className="flex items-center gap-1" aria-hidden>
                    {st.open.detected > 0 && <span className="flex items-center gap-0.5"><i className="h-2 w-2 rounded-full bg-ok" />{st.open.detected}</span>}
                    {st.open.check > 0 && <span className="flex items-center gap-0.5"><i className="h-2 w-2 rounded-full bg-amber-500" />{st.open.check}</span>}
                    {st.open.needed > 0 && <span className="flex items-center gap-0.5"><i className="h-2 w-2 rounded-full bg-need" />{st.open.needed}</span>}
                  </span>
                )}
              </>
            }
            values={values}
            action={
              st.standardable > 0 ? (
                <button type="button" disabled={busy} onClick={() => onStandard(g.id)} className="h-8 rounded-md border border-brand-black px-3 text-xs font-semibold text-brand-black hover:bg-brand-black hover:text-white disabled:opacity-50">
                  {t('standardOptions')}
                </button>
              ) : null
            }
          >
            <div className="divide-y divide-line/70">
              {rows.map((f) => (
                <SpecField key={f.id} field={f} session={session} lang={lang} t={t} busy={busy} act={act} sizeSibling={f.id === 'sizeX' ? getField('sizeY') : undefined} />
              ))}
            </div>
          </SectionCard>
        );
      })}
    </div>
  );
}
