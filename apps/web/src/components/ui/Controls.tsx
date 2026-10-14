import type { FieldStatus, Scalar } from '@cadlete/schema';
import { createContext, useContext, useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { Art } from '../art/Art';

/** ?audit=1: show which supplier-form question stands behind each row and option. For Cadlete staff, never for customers. */
export const AuditContext = createContext(false);

/** Field ids that should pulse right now because they still need the customer (after "Use standard options" and similar). */
export const FlashContext = createContext<ReadonlySet<string>>(new Set());

/* ---------------- status pip ---------------- */

const PIP: Record<FieldStatus, string> = { detected: 'bg-ok', check: 'bg-amber-500', needed: 'bg-need' };
const PIP_LABEL: Record<FieldStatus, string> = { detected: 'Read from your files', check: 'Please check', needed: 'Your choice needed' };

export function StatusPip({ status, confirmed, labels }: { status: FieldStatus; confirmed: boolean; labels?: Record<string, string> }) {
  if (confirmed) {
    return (
      <span title={labels?.confirmed ?? 'Confirmed'} className="grid h-4 w-4 shrink-0 place-items-center rounded-full bg-brand-black text-white">
        <svg width="9" height="9" viewBox="0 0 12 12" aria-hidden><path d="M2 6.5l2.5 2.5L10 3.5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg>
        <span className="sr-only">{labels?.confirmed ?? 'Confirmed'}</span>
      </span>
    );
  }
  return (
    <span title={labels?.[status] ?? PIP_LABEL[status]} className="grid h-4 w-4 shrink-0 place-items-center">
      <span className={`h-2.5 w-2.5 rounded-full ${PIP[status]}`} />
      <span className="sr-only">{labels?.[status] ?? PIP_LABEL[status]}</span>
    </span>
  );
}

/* ---------------- help popover ---------------- */

export function HelpTip({ help, evidence, label }: { help: string; evidence?: string | null; label: string }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLSpanElement>(null);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);
  return (
    <span ref={ref} className="relative inline-flex">
      <button type="button" aria-label={label} aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)} className="grid h-4 w-4 place-items-center rounded-full bg-surface-2 text-[10px] font-bold text-hint hover:bg-brand-black hover:text-white">?</button>
      {open && (
        <span id={id} role="tooltip" className="absolute left-0 top-6 z-30 w-64 rounded-lg border border-line bg-white p-3 text-left text-xs font-normal leading-relaxed text-muted shadow-lg">
          {help}
          {evidence && <span className="mt-2 block border-t border-line pt-2 text-hint">{evidence}</span>}
        </span>
      )}
    </span>
  );
}

/* ---------------- chips ---------------- */

export interface ChipOption {
  value: Scalar;
  label: string;
  swatch?: string;
  askUs?: boolean;
  more?: boolean;
  note?: string;
  art?: string;
  disabled?: boolean;
  /** Supplier-form tick-box this option maps to, for audit mode. */
  xl?: string;
  logical?: boolean;
}

interface ChipState {
  selected: boolean;
  confirmed: boolean;
  suggested: boolean;
}

function Corner({ confirmed }: { confirmed: boolean }) {
  return (
    <span aria-hidden className={`pointer-events-none absolute right-0 top-0 h-[18px] w-[18px] overflow-hidden rounded-tr-[5px]`}>
      <span className={`absolute right-0 top-0 h-0 w-0 border-l-[18px] border-t-[18px] border-l-transparent ${confirmed ? 'border-t-brand-black' : 'border-t-brand-red'}`} />
      <svg className="absolute right-[1.5px] top-[1.5px] text-white" width="8" height="8" viewBox="0 0 12 12"><path d="M2 6.5l2.5 2.5L10 3.5" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
    </span>
  );
}

function chipClass({ selected, confirmed, suggested }: ChipState, disabled?: boolean) {
  if (disabled) return 'cursor-not-allowed border-line bg-surface text-hint/70';
  if (selected && confirmed) return 'border-brand-black bg-white text-brand-black shadow-[0_0_0_1px_#111]';
  if (selected) return 'border-dashed border-brand-red bg-red-light text-brand-black';
  if (suggested) return 'border-dashed border-brand-red/70 bg-white text-brand-black';
  return 'border-line bg-white text-body hover:border-brand-black';
}

export function SwatchDot({ color }: { color: string }) {
  if (color === 'none') {
    return <span aria-hidden className="relative h-3.5 w-3.5 shrink-0 rounded-sm border border-line bg-white"><span className="absolute inset-0 m-auto h-px w-4 rotate-45 bg-need" /></span>;
  }
  return <span aria-hidden className="h-3.5 w-3.5 shrink-0 rounded-sm border border-black/15" style={{ background: color }} />;
}

export function Chip({ o, state, onPick, disabled, askUsLabel, dense }: { o: ChipOption; state: ChipState; onPick: () => void; disabled?: boolean; askUsLabel: string; dense?: boolean }) {
  const audit = useContext(AuditContext);
  const dis = disabled || o.askUs || o.disabled;
  const auditId = audit && o.xl ? o.xl.split(':')[0] : null;
  return (
    <button
      type="button"
      role="radio"
      aria-checked={state.selected}
      disabled={dis}
      onClick={onPick}
      title={o.askUs ? askUsLabel : audit ? (o.xl ?? (o.logical ? 'Flow only, not a capability' : 'NO SUPPLIER-FORM LINK')) : undefined}
      className={`relative inline-flex items-center rounded-md border font-medium leading-tight transition-colors ${dense ? 'min-h-8 gap-1.5 px-2.5 py-1 text-[13px]' : 'min-h-9 gap-2 px-3 py-1.5 text-[13px]'} ${chipClass(state, dis)}`}
    >
      {o.swatch && <SwatchDot color={o.swatch} />}
      {o.art && <span className="h-6 w-8 shrink-0"><Art name={o.art} /></span>}
      <span>{o.label}</span>
      {auditId && <span className="font-mono text-[9px] font-normal text-hint">{auditId}</span>}
      {o.askUs && <span className="rounded bg-surface-2 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-hint">{askUsLabel}</span>}
      {state.selected && !dis && <Corner confirmed={state.confirmed} />}
    </button>
  );
}

export function ChipGroup({ options, value, suggested, confirmed, disabled, onPick, moreLabel, askUsLabel, ariaLabel, dense }: {
  dense?: boolean;
  options: ChipOption[];
  value: Scalar | null;
  suggested: Scalar | null;
  confirmed: boolean;
  disabled?: boolean;
  onPick: (o: ChipOption) => void;
  moreLabel: string;
  askUsLabel: string;
  ariaLabel: string;
}) {
  const hasMore = options.some((o) => o.more);
  const [expanded, setExpanded] = useState(false);
  const showAll = expanded || !hasMore;
  // A chosen option that normally sits under "More" stays visible next to the usual ones, so the row stays one line.
  const list = showAll ? options : options.filter((o) => !o.more || o.value === value);
  return (
    <div role="radiogroup" aria-label={ariaLabel} className={`flex flex-wrap ${dense ? 'gap-1.5' : 'gap-2'}`}>
      {list.map((o) => (
        <Chip key={String(o.value)} o={o} disabled={disabled} askUsLabel={askUsLabel} dense={dense}
          state={{ selected: value === o.value, confirmed, suggested: value === null && suggested === o.value }}
          onPick={() => onPick(o)} />
      ))}
      {hasMore && !showAll && (
        <button type="button" onClick={() => setExpanded(true)} className="inline-flex min-h-9 items-center gap-1 rounded-md border border-line bg-white px-3 text-[13px] font-medium text-muted hover:border-brand-black">
          {moreLabel}
          <svg width="10" height="10" viewBox="0 0 12 12" aria-hidden><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </button>
      )}
    </div>
  );
}

/* ---------------- picture tiles ---------------- */

export function TileGroup({ options, value, suggested, confirmed, disabled, onPick, askUsLabel, moreLabel, ariaLabel, size = 'lg' }: {
  options: ChipOption[];
  value: Scalar | null;
  suggested: Scalar | null;
  confirmed: boolean;
  disabled?: boolean;
  onPick: (o: ChipOption) => void;
  askUsLabel: string;
  moreLabel: string;
  ariaLabel: string;
  size?: 'lg' | 'sm';
}) {
  const audit = useContext(AuditContext);
  const hasMore = options.some((o) => o.more);
  const selectedIsMore = options.some((o) => o.more && o.value === value);
  const [expanded, setExpanded] = useState(false);
  const showAll = expanded || selectedIsMore || !hasMore;
  const list = showAll ? options : options.filter((o) => !o.more);
  return (
    <div role="radiogroup" aria-label={ariaLabel} className={`grid gap-2 ${size === 'lg' ? 'grid-cols-2 sm:grid-cols-3 lg:grid-cols-5' : 'grid-cols-2 sm:grid-cols-3 xl:grid-cols-5'}`}>
      {list.map((o) => {
        const st = { selected: value === o.value, confirmed, suggested: value === null && suggested === o.value };
        const dis = disabled || o.askUs || o.disabled;
        return (
          <button
            key={String(o.value)}
            type="button"
            role="radio"
            aria-checked={st.selected}
            disabled={dis}
            title={o.askUs ? askUsLabel : audit ? (o.xl ?? (o.logical ? 'Flow only, not a capability' : 'NO SUPPLIER-FORM LINK')) : undefined}
            onClick={() => onPick(o)}
            className={`relative flex flex-col items-center rounded-lg border px-2 py-1.5 text-center transition-colors ${chipClass(st, dis)}`}
          >
            <span className={`${size === 'lg' ? 'h-11' : 'h-10'} w-full ${dis ? 'opacity-50' : ''}`}>{o.art && <Art name={o.art} />}</span>
            <span className="mt-1 text-[13px] font-semibold leading-tight">{o.label}</span>
            {o.note && size === 'lg' && <span className="mt-0.5 text-[11px] leading-tight text-hint">{o.note}</span>}
            {audit && o.xl && <span className="mt-0.5 font-mono text-[9px] text-hint">{o.xl.split(':')[0]}</span>}
            {o.askUs && <span className="mt-1 rounded bg-surface-2 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-hint">{askUsLabel}</span>}
            {st.selected && !dis && <Corner confirmed={st.confirmed} />}
          </button>
        );
      })}
      {hasMore && !showAll && (
        <button type="button" onClick={() => setExpanded(true)} className="flex min-h-[72px] items-center justify-center gap-1 rounded-lg border border-line bg-white p-2 text-[13px] font-semibold text-muted hover:border-brand-black">
          {moreLabel}
          <svg width="10" height="10" viewBox="0 0 12 12" aria-hidden><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </button>
      )}
    </div>
  );
}

/* ---------------- numeric and text inputs ---------------- */

export function ConfirmTick({ onClick, label, disabled }: { onClick: () => void; label: string; disabled?: boolean }) {
  return (
    <button type="button" aria-label={label} title={label} disabled={disabled} onClick={onClick} className="grid h-9 w-9 shrink-0 place-items-center rounded-md border border-dashed border-brand-red bg-red-light text-brand-red hover:bg-brand-red hover:text-white disabled:opacity-50">
      <svg width="14" height="14" viewBox="0 0 12 12" aria-hidden><path d="M2 6.5l2.5 2.5L10 3.5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg>
    </button>
  );
}

const input = 'h-9 w-24 rounded-md border bg-white px-3 text-sm text-brand-black outline-none focus:border-brand-black disabled:bg-surface disabled:text-hint';

export function NumberBox({ value, suggested, confirmed, unit, min, max, step, disabled, onCommit, onConfirm, ariaLabel, confirmLabel, width = 'w-24' }: {
  value: number | null;
  suggested?: number | null;
  confirmed: boolean;
  unit?: string;
  min?: number;
  max?: number;
  step?: number;
  disabled?: boolean;
  onCommit: (n: number) => void;
  onConfirm: () => void;
  ariaLabel: string;
  confirmLabel: string;
  width?: string;
}) {
  const [draft, setDraft] = useState(value === null ? '' : String(value));
  useEffect(() => setDraft(value === null ? '' : String(value)), [value]);
  const commit = () => {
    if (draft.trim() === '') return;
    const n = Number(draft);
    if (Number.isFinite(n) && n !== value) onCommit(n);
  };
  const border = confirmed ? 'border-brand-black' : 'border-dashed border-brand-red';
  return (
    <span className="inline-flex items-center gap-2">
      <input
        type="number" inputMode="decimal" aria-label={ariaLabel} disabled={disabled} min={min} max={max} step={step ?? 'any'}
        value={draft} placeholder={suggested != null ? String(suggested) : ''}
        onChange={(e) => setDraft(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === 'Enter' && commit()}
        className={`${input.replace('w-24', width)} ${disabled ? 'border-line' : border}`}
      />
      {unit && <span className="text-xs text-hint">{unit}</span>}
      {!confirmed && value !== null && !disabled && <ConfirmTick onClick={onConfirm} label={confirmLabel} />}
    </span>
  );
}

export function TextBox({ value, confirmed, maxLength, disabled, onCommit, onConfirm, ariaLabel, confirmLabel, placeholder }: {
  value: string | null;
  confirmed: boolean;
  maxLength?: number;
  disabled?: boolean;
  onCommit: (s: string) => void;
  onConfirm: () => void;
  ariaLabel: string;
  confirmLabel: string;
  placeholder?: string;
}) {
  const [draft, setDraft] = useState(value ?? '');
  useEffect(() => setDraft(value ?? ''), [value]);
  return (
    <span className="flex w-full max-w-xl items-start gap-2">
      <textarea
        rows={2} aria-label={ariaLabel} maxLength={maxLength} disabled={disabled} value={draft} placeholder={placeholder}
        onChange={(e) => setDraft(e.target.value)} onBlur={() => draft !== (value ?? '') && onCommit(draft)}
        className={`w-full rounded-md border bg-white px-3 py-2 text-sm text-brand-black outline-none focus:border-brand-black ${confirmed ? 'border-brand-black' : 'border-dashed border-brand-red'}`}
      />
      {!confirmed && !disabled && <ConfirmTick onClick={() => (draft !== (value ?? '') ? onCommit(draft) : onConfirm())} label={confirmLabel} />}
    </span>
  );
}

/* ---------------- notes and cards ---------------- */

export function InfoNote({ children }: { children: ReactNode }) {
  return (
    <p className="mt-2 flex max-w-2xl gap-2 rounded-md bg-surface px-3 py-2 text-xs leading-relaxed text-muted">
      <svg className="mt-0.5 shrink-0 text-hint" width="14" height="14" viewBox="0 0 16 16" aria-hidden><circle cx="8" cy="8" r="7" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M8 7v4M8 4.7v.1" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
      <span>{children}</span>
    </p>
  );
}

export function SectionCard({ id, title, open, onToggle, summary, values, action, children }: {
  id: string;
  title: string;
  open: boolean;
  onToggle: () => void;
  summary: ReactNode;
  /** One line with the current choices, shown while the card is collapsed. */
  values?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={`${id}-h`} className="rounded-xl border border-line bg-white shadow-[0_1px_2px_rgba(17,17,17,.04)]">
      <header className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 px-5 py-3.5 sm:grid-cols-[minmax(0,1fr)_auto_auto]">
        <button type="button" aria-expanded={open} aria-controls={`${id}-body`} onClick={onToggle} className="flex min-w-0 flex-wrap items-baseline gap-x-3 gap-y-0.5 text-left">
          <h3 id={`${id}-h`} className="font-heading text-base font-bold text-brand-black">{title}</h3>
          <span className="flex items-center gap-2 text-xs text-hint">{summary}</span>
          {values && <span className="basis-full truncate text-[13px] text-muted">{values}</span>}
        </button>
        {action && <div className="order-3 col-span-2 sm:order-none sm:col-span-1">{action}</div>}
        <button type="button" aria-label={title} aria-expanded={open} onClick={onToggle} className="grid h-8 w-8 place-items-center rounded-md text-muted hover:bg-surface sm:order-none">
          <svg width="14" height="14" viewBox="0 0 12 12" aria-hidden className={`transition-transform ${open ? 'rotate-180' : ''}`}><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </button>
      </header>
      {open && <div id={`${id}-body`} className="border-t border-line px-5 pb-2">{children}</div>}
    </section>
  );
}

export function Row({ label, help, children, nested, disabled, pip, compact, audit }: { label: ReactNode; help?: ReactNode; children: ReactNode; nested?: boolean; disabled?: boolean; pip?: ReactNode; compact?: boolean; audit?: ReactNode }) {
  // One line per spec: label on the left, options on the right (they wrap only when they must). The essentials panel is the narrow version.
  const layout = compact
    ? `items-center py-2.5 sm:grid-cols-[104px_minmax(0,1fr)] ${nested ? 'ml-1.5 border-l-2 border-line pl-3' : ''}`
    : `py-2.5 sm:grid-cols-[170px_minmax(0,1fr)] ${nested ? 'sm:pl-5' : ''}`;
  return (
    <div className={`grid gap-x-4 gap-y-1.5 ${layout} ${disabled ? 'opacity-50' : ''}`}>
      <div className={`flex items-start gap-1.5 text-sm font-semibold text-brand-black ${compact ? 'items-center' : 'pt-1'}`}>
        {pip}
        <span className={`min-w-0 ${compact ? "whitespace-nowrap" : ""}`}>{label}{audit}</span>
        {help}
      </div>
      <div className="min-w-0">{children}</div>
    </div>
  );
}
