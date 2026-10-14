import { isVisible, optionsFor, type Answer, type CatalogueField, type Locale, type Option, type SessionView } from '@cadlete/schema';
import { ART, NESTED, PRIMARY, TILES } from '../lib/layout';
import { optionLabel } from '../lib/format';
import type { T } from '../lib/i18n';
import { useContext } from 'react';
import { AuditContext, FlashContext, ChipGroup, ConfirmTick, HelpTip, InfoNote, NumberBox, Row, StatusPip, TextBox, TileGroup, type ChipOption } from './ui/Controls';

export interface Acts {
  edit: (id: string, value: Answer) => void;
  confirm: (id: string) => void;
  accept: (id: string) => void;
}

interface Props {
  field: CatalogueField;
  session: SessionView;
  lang: Locale;
  t: T;
  busy: boolean;
  act: Acts;
  sizeSibling?: CatalogueField;
  /** Narrow essentials panel: label above the options, chips instead of picture tiles. */
  compact?: boolean;
}

function toChip(field: CatalogueField, o: Option, lang: Locale, state: SessionView['state'], compact?: boolean): ChipOption {
  return {
    value: o.value,
    label: (compact && o.short?.[lang]) || o.label?.[lang] || optionLabel(field, o.value, lang, state),
    swatch: o.swatch,
    askUs: o.askUs,
    more: o.more,
    note: o.note?.[lang],
    art: ART[field.id]?.[String(o.value)],
    xl: o.xl,
    logical: o.logical,
  };
}

/** Puts the usual choices in the first row and the rest under "More", when this field's list has any usual choice. */
function withMore(field: CatalogueField, chip: ChipOption, all: ChipOption[]): ChipOption {
  const primary = PRIMARY[field.id];
  if (!primary || !all.some((c) => primary.includes(c.value as string | number))) return chip;
  return { ...chip, more: !primary.includes(chip.value as string | number) };
}

export function SpecField({ field, session, lang, t, busy, act, sizeSibling, compact }: Props) {
  const audit = useContext(AuditContext);
  const flashing = useContext(FlashContext).has(field.id);
  const state = session.state;
  const fv = state[field.id]!;
  const visible = isVisible(field, state);
  const disabledRow = !visible; // only drawn when showDisabled
  const confirmed = Boolean(fv.confirmed) && !disabledRow;
  const options = field.kind === 'select' || field.kind === 'multiselect' ? (disabledRow ? field.options ?? [] : optionsFor(field, state)) : [];
  const plain = options.map((o) => toChip(field, o, lang, state, compact));
  const chips = plain.map((c) => withMore(field, c, plain));
  const suggested = (typeof fv.suggested === 'string' || typeof fv.suggested === 'number' ? fv.suggested : null) as string | number | null;

  const pick = (o: ChipOption) => {
    if (fv.value === o.value) return !confirmed && act.confirm(field.id);
    if (fv.value === null && fv.suggested === o.value) return act.accept(field.id);
    act.edit(field.id, o.value);
  };

  const pip = disabledRow ? null : <StatusPip status={fv.status} confirmed={confirmed} />;
  const evidence = fv.evidence && fv.source !== 'customer' && fv.value !== null ? t('evidenceFrom', { text: fv.evidence }) : null;
  const help = <HelpTip help={field.help[lang]} evidence={evidence} label={t('help')} />;
  const label = compact && field.short ? field.short[lang] : field.id === 'sizeX' && sizeSibling ? t('sizeLabel') : field.label[lang];
  const nested = NESTED.has(field.id);
  const dis = busy || disabledRow;
  let body: React.ReactNode;

  if (field.id === 'sizeX' && sizeSibling) {
    const y = state[sizeSibling.id]!;
    body = (
      <div className="flex flex-wrap items-center gap-2">
        <NumberBox ariaLabel={t('sizeX')} value={typeof fv.value === 'number' ? fv.value : null} confirmed={confirmed} unit="" min={field.min} max={field.max} step={field.step} disabled={dis} width={compact ? 'w-[4.75rem]' : 'w-28'}
          confirmLabel={t('confirmValue')} onCommit={(n) => act.edit(field.id, n)} onConfirm={() => act.confirm(field.id)} />
        <span className="text-hint">×</span>
        <NumberBox ariaLabel={t('sizeY')} value={typeof y.value === 'number' ? y.value : null} confirmed={Boolean(y.confirmed)} unit={compact ? '' : t('unitMm')} min={sizeSibling.min} max={sizeSibling.max} step={sizeSibling.step} disabled={dis} width={compact ? 'w-[4.75rem]' : 'w-28'}
          confirmLabel={t('confirmValue')} onCommit={(n) => act.edit(sizeSibling.id, n)} onConfirm={() => act.confirm(sizeSibling.id)} />
      </div>
    );
  } else if (field.kind === 'select') {
    const value = typeof fv.value === 'string' || typeof fv.value === 'number' ? fv.value : null;
    const tile = compact ? undefined : TILES[field.id];
    body = tile ? (
      <TileGroup options={chips} value={value} suggested={suggested} confirmed={confirmed} disabled={dis} onPick={pick} askUsLabel={t('askUs')} moreLabel={t('more')} ariaLabel={label} size={tile} />
    ) : (
      <ChipGroup dense={compact} options={chips} value={value} suggested={suggested} confirmed={confirmed} disabled={dis} onPick={pick} moreLabel={t('more')} askUsLabel={t('askUs')} ariaLabel={label} />
    );
  } else if (field.kind === 'number') {
    const value = typeof fv.value === 'number' ? fv.value : null;
    body = (
      <div className="flex flex-wrap items-center gap-2">
        <NumberBox ariaLabel={label} value={value} suggested={typeof suggested === 'number' ? suggested : null} confirmed={confirmed} unit={field.unit} min={field.min} max={field.max} step={field.step} disabled={dis} width={compact ? 'w-[4.5rem]' : 'w-24'}
          confirmLabel={t('confirmValue')} onCommit={(n) => act.edit(field.id, n)} onConfirm={() => (value === null && typeof suggested === 'number' ? act.accept(field.id) : act.confirm(field.id))} />
        {field.presets?.map((p) => (
          <button key={p} type="button" disabled={dis} onClick={() => act.edit(field.id, p)} className={`${compact ? 'h-8 px-2.5' : 'h-9 px-3'} rounded-md border text-[13px] font-medium ${value === p ? (confirmed ? 'border-brand-black shadow-[0_0_0_1px_#111]' : 'border-dashed border-brand-red bg-red-light') : 'border-line bg-white text-body hover:border-brand-black'}`}>
            {p}
          </button>
        ))}
      </div>
    );
  } else if (field.kind === 'text') {
    const value = typeof fv.value === 'string' ? fv.value : null;
    body = (
      <div className="flex items-start gap-2">
        <TextBox ariaLabel={label} value={value} confirmed={confirmed} maxLength={field.maxLength} disabled={dis} confirmLabel={t('confirmValue')}
          onCommit={(s) => act.edit(field.id, s)} onConfirm={() => (value === null ? act.accept(field.id) : act.confirm(field.id))} />
        {value === null && !dis && field.allowEmpty && <ConfirmTick label={t('nothingNeeded')} onClick={() => act.accept(field.id)} />}
      </div>
    );
  } else {
    const current = Array.isArray(fv.value) ? fv.value : [];
    body = (
      <div>
        <details className="group rounded-md border border-line bg-white" open={current.length > 0}>
          <summary className="flex h-9 cursor-pointer select-none list-none items-center justify-between px-3 text-[13px] font-medium text-muted hover:text-brand-black">
            <span>{current.length > 0 ? `${current.length} ✓` : `${chips.length}`}</span>
            <svg width="10" height="10" viewBox="0 0 12 12" aria-hidden className="transition-transform group-open:rotate-180"><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
          </summary>
          <div className="grid grid-cols-1 gap-x-4 gap-y-1.5 border-t border-line p-3 sm:grid-cols-2 xl:grid-cols-3">
          {chips.map((o) => {
            const on = current.includes(o.value);
            return (
              <label key={String(o.value)} className="flex cursor-pointer items-center gap-2 text-[13px]">
                <input type="checkbox" disabled={dis} checked={on} onChange={() => act.edit(field.id, on ? current.filter((v) => v !== o.value) : [...current, o.value])} className="h-4 w-4 accent-brand-red" />
                {o.label}
              </label>
            );
          })}
          </div>
        </details>
        {!confirmed && !dis && (
          <button type="button" onClick={() => (fv.value === null ? act.accept(field.id) : act.confirm(field.id))} className="mt-3 inline-flex h-9 items-center rounded-md border border-dashed border-brand-red bg-red-light px-3 text-[13px] font-medium text-brand-black hover:bg-white">
            {current.length === 0 ? t('nothingNeeded') : t('confirmValue')}
          </button>
        )}
      </div>
    );
  }

  const note =
    field.id === 'viaProcess' && (fv.value === 'epoxy_filled' || fv.value === 'copper_filled') ? t('noteFilled')
    : field.id === 'minHole' && typeof fv.value === 'number' && fv.value <= 0.2 ? t('noteSmallDrill')
    : null;

  return (
    <div data-field={field.id} data-state={disabledRow ? 'disabled' : confirmed ? 'confirmed' : fv.status} data-flash={flashing || undefined} className={flashing ? 'flash-pending' : undefined}>
      <Row label={label} help={help} nested={nested} disabled={disabledRow} pip={pip} compact={compact}
        audit={audit && (
          <span className="ml-2 font-mono text-[10px] font-normal text-hint">
            {field.supplierIds.join(' ')}{field.provisionalOptions ? ' ⚠' : ''}
          </span>
        )}>
        {body}
        {note && <InfoNote>{note}</InfoNote>}
        {audit && field.provisionalOptions && <p className="mt-1 text-[11px] text-warn">{t('auditProvisional')}</p>}
      </Row>
    </div>
  );
}
