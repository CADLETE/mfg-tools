import { describe, expect, it } from 'vitest';
import golden from './golden/session-olimex-rev-d.json';
import { SessionViewSchema, catalogue, gateReport } from '../src';

/** The golden file is produced by the Python API (services/analysis/tests/test_contract.py regenerates and compares it). */
describe('API contract (Python response parsed by the TypeScript schema)', () => {
  it('parses the golden Olimex Rev D session', () => {
    const r = SessionViewSchema.safeParse(golden);
    expect(r.success, r.success ? '' : JSON.stringify(r.error.issues.slice(0, 3))).toBe(true);
  });

  it('gives the same gate numbers in TypeScript as the server reported', () => {
    const view = SessionViewSchema.parse(golden);
    const mine = gateReport(catalogue, view.state);
    expect(mine.total).toBe(view.gate.total);
    expect(mine.confirmed).toBe(view.gate.confirmed);
    expect([...mine.remaining].sort()).toEqual([...view.gate.remaining].sort());
    expect(mine.counts).toEqual(view.gate.counts);
  });

  it('knows every field the server returned', () => {
    const ids = new Set(catalogue.fields.map((f) => f.id));
    for (const id of Object.keys((golden as { state: object }).state)) expect(ids.has(id), id).toBe(true);
  });
});
