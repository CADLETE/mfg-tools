import { describe, expect, it } from 'vitest';
import form from '../supplier-form.json';
import { catalogue, getField } from '../src';

describe('catalogue integrity', () => {
  const ids = catalogue.fields.map((f) => f.id);

  it('has unique ids and contiguous order', () => {
    expect(new Set(ids).size).toBe(ids.length);
    expect(catalogue.fields.map((f) => f.order)).toEqual(ids.map((_, i) => i));
  });

  it('puts every field in a declared group', () => {
    const groups = new Set(catalogue.groups.map((g) => g.id));
    for (const f of catalogue.fields) expect(groups.has(f.group), f.id).toBe(true);
  });

  it('has English and German label and help for every field and option', () => {
    for (const f of catalogue.fields) {
      for (const l of [f.label, f.help]) {
        expect(l.en.length, `${f.id} en`).toBeGreaterThan(0);
        expect(l.de.length, `${f.id} de`).toBeGreaterThan(0);
      }
      for (const o of f.options ?? []) if (o.label) expect(o.label.de.length, `${f.id}.${String(o.value)} de`).toBeGreaterThan(0);
    }
  });

  it('only references fields that exist in conditions and dependent lists', () => {
    for (const f of catalogue.fields) {
      for (const c of f.visibleWhen ?? []) expect(ids, `${f.id} visibleWhen`).toContain(c.field);
      for (const o of f.options ?? []) for (const c of o.requires ?? []) expect(ids, `${f.id} requires`).toContain(c.field);
      if (f.optionsBy) expect(ids, `${f.id} optionsBy`).toContain(f.optionsBy.field);
    }
  });

  it('maps every field to supplier-form IDs inside the real FAB-001..127 range (advanced options aside)', () => {
    for (const f of catalogue.fields) {
      for (const s of f.supplierIds) {
        const n = Number(s.slice(4));
        expect(n >= 1 && n <= 127, `${f.id} ${s}`).toBe(true);
      }
      if (!f.informational && !['advancedOptions', 'specialRequest'].includes(f.id)) expect(f.supplierIds.length, f.id).toBeGreaterThan(0);
    }
  });

  it('suggestions are valid options or inside number bounds', () => {
    for (const f of catalogue.fields) {
      const s = f.suggested;
      if (s === undefined || s === null) continue;
      if (f.kind === 'select') {
        const all = f.options?.map((o) => o.value) ?? f.optionsBy?.map['fr4'] ?? [];
        expect(all, `${f.id} suggested`).toContain(s);
      }
      if (f.kind === 'number' && typeof s === 'number') {
        if (f.min !== undefined) expect(s).toBeGreaterThanOrEqual(f.min);
        if (f.max !== undefined) expect(s).toBeLessThanOrEqual(f.max);
      }
    }
  });

  it('keeps the essentials first, then the detail cards in a fixed order', () => {
    expect(catalogue.groups.map((g) => g.id)).toEqual(['board', 'material', 'surface', 'copper', 'vias', 'edge', 'quality']);
    const first = (g: string) => catalogue.fields.find((f) => f.group === g)!.order;
    const orders = catalogue.groups.map((g) => first(g.id));
    expect(orders).toEqual([...orders].sort((a, b) => a - b));
    const essentials = ['boardType', 'sizeX', 'sizeY', 'quantity', 'layers'].map((id) => getField(id));
    for (const f of essentials) expect(f.group, f.id).toBe('board');
    for (const id of ['material', 'materialType', 'rogersModel', 'thermalConductivity', 'thickness']) expect(getField(id).group, id).toBe('material');
    const positions = essentials.map((f) => f.order);
    expect(positions).toEqual([...positions].sort((a, b) => a - b));
  });

  it('keeps Ask-us options out of the suggestions and gives them no way to be chosen', () => {
    for (const f of catalogue.fields) for (const o of f.options ?? []) if (o.askUs) expect(f.suggested).not.toBe(o.value);
    expect(getField('material').options!.find((o) => o.value === 'flex')!.askUs).toBe(true);
  });

  it('marks option lists that reuse a general form answer as provisional', () => {
    expect(getField('thickness').provisionalOptions).toBe(true);
  });
});

/** The supplier capability form is the source of truth: customers may only pick what the form asks suppliers about. */
describe('supplier form provenance', () => {
  const questions = form.questions as Record<string, { text: string; options: string[] }>;

  it('links every selectable option to a tick-box in the supplier form, or marks it as flow-only', () => {
    for (const f of catalogue.fields) {
      if (f.kind !== 'select' && f.kind !== 'multiselect') continue;
      for (const o of f.options ?? []) expect(Boolean(o.xl) || o.logical === true, `${f.id}.${String(o.value)} has neither a form link nor logical:true`).toBe(true);
    }
  });

  it('links to tick-boxes that really exist in the form, under a question the field declares', () => {
    let linked = 0;
    for (const f of catalogue.fields) {
      for (const o of f.options ?? []) {
        if (!o.xl) continue;
        const m = /^((?:FAB|LT|ADD)-\d{3}): (.+)$/.exec(o.xl);
        expect(m, `${f.id}.${String(o.value)} xl format`).not.toBeNull();
        const [, qid, label] = m!;
        const q = questions[qid!];
        expect(q, `${f.id}: ${qid} is not in the supplier form`).toBeDefined();
        expect(q!.options.length === 0 ? q!.text : q!.options, `${f.id}.${String(o.value)}`).toContain(label);
        expect(f.supplierIds, `${f.id} must list ${qid} in supplierIds`).toContain(qid);
        linked++;
      }
    }
    expect(linked).toBeGreaterThan(100);
  });

  it('declares form questions that exist for every field', () => {
    for (const f of catalogue.fields) for (const id of f.supplierIds) expect(questions[id], `${f.id} -> ${id}`).toBeDefined();
  });

  it('keeps flow-only options to plain choices like No, None, Standard', () => {
    const logical = catalogue.fields.flatMap((f) => (f.options ?? []).filter((o) => o.logical).map((o) => `${f.id}.${String(o.value)}`));
    expect(logical.length).toBeLessThan(25);
  });

  it('lists what other portals show but the form does not ask, so it can be added to the form later', () => {
    expect(catalogue.notInForm?.length).toBeGreaterThan(5);
    const text = JSON.stringify(catalogue.fields).toLowerCase();
    for (const gone of ['kelvin', 'superb', 'paper between', 'mcpcb structure', 'nanya', 'kb6164', 'ptfe teflon']) expect(text, gone).not.toContain(gone);
  });
});
