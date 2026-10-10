import { getField } from './catalogue';
import {
  FINAL_CONFIRMATION_TEXT,
  type Answer,
  type BoardSpecSnapshot,
  type Catalogue,
  type CatalogueField,
  type Condition,
  type DesignFacts,
  type FieldValue,
  type Option,
  type Proposal,
  type Scalar,
  type SpecState,
} from './types';

/* ---------- conditions, visibility and options ---------- */

function conditionHolds(c: Condition, state: SpecState): boolean {
  const v = state[c.field]?.value ?? null;
  if (v === null || Array.isArray(v)) return false;
  if (c.in && !c.in.includes(v)) return false;
  if (c.gte !== undefined && !(typeof v === 'number' && v >= c.gte)) return false;
  if (c.lte !== undefined && !(typeof v === 'number' && v <= c.lte)) return false;
  return true;
}

export function isVisible(field: CatalogueField, state: SpecState): boolean {
  return (field.visibleWhen ?? []).every((c) => conditionHolds(c, state));
}

export function visibleFields(cat: Catalogue, state: SpecState): CatalogueField[] {
  return cat.fields.filter((f) => isVisible(f, state));
}

/** Options currently allowed for a field, after dependent lists and `requires` rules. */
export function optionsFor(field: CatalogueField, state: SpecState): Option[] {
  let opts: Option[] = field.options ?? [];
  if (field.optionsBy) {
    // Until the customer has chosen the field this list depends on, assume its standard choice.
    const depField = state[field.optionsBy.field];
    const dep = depField?.value ?? depField?.suggested ?? null;
    const allowed = typeof dep === 'string' ? field.optionsBy.map[dep] : undefined;
    opts = (allowed ?? []).map((value) => ({ value }));
  }
  return opts.filter((o) => (o.requires ?? []).every((c) => conditionHolds(c, state)));
}

/** Returns an error message, or null when the value is acceptable for the field right now. */
export function validateValue(field: CatalogueField, value: Answer, state: SpecState): string | null {
  if (value === null) return 'A value is required.';
  switch (field.kind) {
    case 'select': {
      if (Array.isArray(value)) return 'Choose one option.';
      return optionsFor(field, state).some((o) => o.value === value && !o.askUs) ? null : 'Not an available option.';
    }
    case 'multiselect': {
      if (!Array.isArray(value)) return 'Choose a list of options.';
      const allowed = new Set<Scalar>(optionsFor(field, state).filter((o) => !o.askUs).map((o) => o.value));
      return value.every((v) => allowed.has(v)) ? null : 'Contains an unavailable option.';
    }
    case 'number': {
      if (typeof value !== 'number' || !Number.isFinite(value)) return 'Enter a number.';
      if (field.min !== undefined && value < field.min) return `Must be at least ${field.min}.`;
      if (field.max !== undefined && value > field.max) return `Must be at most ${field.max}.`;
      return null;
    }
    case 'text': {
      if (typeof value !== 'string') return 'Enter text.';
      if (field.maxLength !== undefined && value.length > field.maxLength) return `At most ${field.maxLength} characters.`;
      if (!field.allowEmpty && value.trim() === '') return 'A value is required.';
      return null;
    }
  }
}

/** True when the field holds a usable value (the gate also needs it confirmed). */
export function isAnswered(field: CatalogueField, fv: FieldValue, state: SpecState): boolean {
  if (fv.value === null) return false;
  if (field.allowEmpty && (fv.value === '' || (Array.isArray(fv.value) && fv.value.length === 0))) return true;
  return validateValue(field, fv.value, state) === null;
}

/* ---------- state construction ---------- */

function emptyValue(field: CatalogueField): FieldValue {
  return { value: null, source: 'default', status: 'needed', suggested: field.suggested ?? null, confirmed: null };
}

/** Builds the starting state: proposals from the analysis service, everything else red with a suggestion. */
export function initState(cat: Catalogue, proposals: Record<string, Proposal> = {}): SpecState {
  const state: SpecState = {};
  for (const f of cat.fields) {
    const p = proposals[f.id];
    state[f.id] = p
      ? { value: p.value, source: p.source, evidence: p.evidence, status: p.status, suggested: f.suggested ?? null, confirmed: null }
      : emptyValue(f);
  }
  return state;
}

/** After a change, any field whose value is no longer valid is reset to red and unconfirmed. */
function normalize(cat: Catalogue, state: SpecState, except?: string): SpecState {
  let next = state;
  for (let pass = 0; pass < cat.fields.length; pass++) {
    let changed = false;
    for (const f of cat.fields) {
      if (f.id === except) continue;
      const fv = next[f.id];
      if (!fv || fv.value === null) continue;
      if (!isVisible(f, next)) {
        // Hidden fields keep their value but lose their confirmation, so they must be confirmed again if they reappear.
        if (fv.confirmed) {
          next = { ...next, [f.id]: { ...fv, confirmed: null } };
          changed = true;
        }
        continue;
      }
      if (isAnswered(f, fv, next)) continue;
      next = { ...next, [f.id]: { ...emptyValue(f) } };
      changed = true;
    }
    if (!changed) break;
  }
  return next;
}

/* ---------- customer actions (all pure, return a new state) ---------- */

export class GateError extends Error {}

function need(state: SpecState, id: string): FieldValue {
  const fv = state[id];
  if (!fv) throw new GateError(`Unknown field: ${id}`);
  return fv;
}

/** Customer types or picks a value. Counts as their decision and confirms it. */
export function editField(cat: Catalogue, state: SpecState, id: string, value: Answer, nowIso: string): SpecState {
  const field = getField(id);
  const err = validateValue(field, value, state);
  if (err) throw new GateError(`${id}: ${err}`);
  const prev = need(state, id);
  const next: SpecState = {
    ...state,
    [id]: {
      ...prev,
      value,
      source: 'customer',
      evidence: 'Entered by customer',
      confirmed: { by: 'customer', at: nowIso, how: 'edit' },
    },
  };
  return normalize(cat, next, id);
}

/** Customer clicks Confirm on a field that already has a value. */
export function confirmField(state: SpecState, id: string, nowIso: string): SpecState {
  const field = getField(id);
  const fv = need(state, id);
  if (!isAnswered(field, fv, state)) throw new GateError(`${id}: choose a value before confirming.`);
  return { ...state, [id]: { ...fv, confirmed: { by: 'customer', at: nowIso, how: 'field' } } };
}

/** Customer takes the suggested value for a red field and confirms it. */
export function acceptSuggestion(state: SpecState, id: string, nowIso: string): SpecState {
  const fv = need(state, id);
  if (fv.suggested === undefined || fv.suggested === null) throw new GateError(`${id}: no suggestion available.`);
  const err = validateValue(getField(id), fv.suggested, state);
  if (err) throw new GateError(`${id}: suggestion not usable right now (${err})`);
  return { ...state, [id]: { ...fv, value: fv.suggested, confirmed: { by: 'customer', at: nowIso, how: 'field' } } };
}

/** "These look right": confirms only green (detected) fields in a group. Yellow and red are never touched. */
export function confirmDetectedInGroup(cat: Catalogue, state: SpecState, group: string, nowIso: string): SpecState {
  let next = state;
  for (const f of visibleFields(cat, state)) {
    if (f.group !== group) continue;
    const fv = state[f.id]!;
    if (fv.status === 'detected' && !fv.confirmed && isAnswered(f, fv, state)) {
      next = { ...next, [f.id]: { ...fv, confirmed: { by: 'customer', at: nowIso, how: 'bulk' } } };
    }
  }
  return next;
}

/**
 * "Use standard options" on a card: red (needed) fields in the group that are not confirmed yet take their standard
 * suggestion and are confirmed. Green and yellow fields are never touched, they need their own decision.
 */
export function acceptStandardInGroup(cat: Catalogue, state: SpecState, group: string, nowIso: string): SpecState {
  let next = state;
  for (const f of cat.fields) {
    if (f.group !== group) continue;
    const cur = next[f.id]!;
    if (!isVisible(f, next) || cur.confirmed || cur.status !== 'needed') continue;
    const value = cur.value ?? cur.suggested ?? null;
    if (value === null) continue;
    if (validateValue(f, value, next) !== null) continue;
    next = { ...next, [f.id]: { ...cur, value, confirmed: { by: 'customer', at: nowIso, how: 'standard' } } };
    next = normalize(cat, next, f.id);
  }
  return next;
}

/** A confirmed field is reopened (for example after a DFM question). Only that field changes. */
export function reopenField(state: SpecState, id: string): SpecState {
  return { ...state, [id]: { ...need(state, id), confirmed: null } };
}

/* ---------- the gate ---------- */

export interface GateReport {
  total: number;
  confirmed: number;
  remaining: string[];
  counts: { detected: number; check: number; needed: number };
}

export function gateReport(cat: Catalogue, state: SpecState): GateReport {
  const vis = visibleFields(cat, state);
  const remaining: string[] = [];
  const counts = { detected: 0, check: 0, needed: 0 };
  let confirmed = 0;
  for (const f of vis) {
    const fv = state[f.id]!;
    counts[fv.status]++;
    if (fv.confirmed && isAnswered(f, fv, state)) confirmed++;
    else remaining.push(f.id);
  }
  return { total: vis.length, confirmed, remaining, counts };
}

/** The only way past the gate: every visible field confirmed AND the final tick set. */
export function canFinalize(cat: Catalogue, state: SpecState, finalTick: boolean): boolean {
  return finalTick && gateReport(cat, state).remaining.length === 0;
}

export function buildSnapshot(
  cat: Catalogue,
  state: SpecState,
  meta: { sessionId: string; nowIso: string; finalTick: boolean },
): BoardSpecSnapshot {
  if (!canFinalize(cat, state, meta.finalTick)) throw new GateError('Every field must be confirmed and the final confirmation ticked.');
  return {
    schemaVersion: 1,
    catalogueVersion: cat.version,
    createdAt: meta.nowIso,
    sessionId: meta.sessionId,
    fields: visibleFields(cat, state).map((f) => {
      const fv = state[f.id]!;
      return { id: f.id, value: fv.value, source: fv.source, evidence: fv.evidence, status: fv.status, confirmed: fv.confirmed! };
    }),
    finalConfirmation: { at: meta.nowIso, text: FINAL_CONFIRMATION_TEXT },
  };
}

/* ---------- conflicts between the customer's values and the files ---------- */

export interface Conflict {
  fieldId: string;
  customerValue: Answer;
  detectedValue: string;
  message: string;
}

export const SIZE_TOLERANCE_MM = 2;

/** Compares customer-entered values with what the files show. Never changes the state. */
export function detectConflicts(state: SpecState, facts: DesignFacts): Conflict[] {
  const out: Conflict[] = [];
  const mine = (id: string) => (state[id]?.source === 'customer' ? state[id]!.value : null);

  const layers = mine('layers');
  if (typeof layers === 'number' && facts.copperLayerCount !== null && layers !== facts.copperLayerCount) {
    out.push({
      fieldId: 'layers',
      customerValue: layers,
      detectedValue: String(facts.copperLayerCount),
      message: `You chose ${layers} layers but the files contain ${facts.copperLayerCount} copper layers.`,
    });
  }

  const sx = mine('sizeX');
  const sy = mine('sizeY');
  if (typeof sx === 'number' && typeof sy === 'number' && facts.boardSizeMm) {
    const mineSorted = [sx, sy].sort((a, b) => a - b);
    const filesSorted = [facts.boardSizeMm.x, facts.boardSizeMm.y].sort((a, b) => a - b);
    if (Math.abs(mineSorted[0]! - filesSorted[0]!) > SIZE_TOLERANCE_MM || Math.abs(mineSorted[1]! - filesSorted[1]!) > SIZE_TOLERANCE_MM) {
      out.push({
        fieldId: 'sizeX',
        customerValue: [sx, sy],
        detectedValue: `${facts.boardSizeMm.x} x ${facts.boardSizeMm.y} mm`,
        message: `You entered ${sx} x ${sy} mm but the outline in the files measures ${facts.boardSizeMm.x} x ${facts.boardSizeMm.y} mm.`,
      });
    }
  }

  const hole = mine('minHole');
  if (typeof hole === 'number' && facts.minDrillMm !== null && hole > facts.minDrillMm + 0.001) {
    out.push({
      fieldId: 'minHole',
      customerValue: hole,
      detectedValue: `${facts.minDrillMm} mm`,
      message: `You chose a minimum hole of ${hole} mm but the drill files contain a ${facts.minDrillMm} mm hole.`,
    });
  }
  return out;
}

/** Picks the largest option not above a measured value, used by the analysis side to map a measurement to a form option. */
export function largestOptionAtMost(options: Scalar[], measured: number): number | null {
  const nums = options.filter((o): o is number => typeof o === 'number' && o <= measured + 1e-9);
  return nums.length ? Math.max(...nums) : null;
}
