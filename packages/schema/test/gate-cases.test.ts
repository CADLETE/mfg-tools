import { describe, expect, it } from 'vitest';
import cases from '../gate-cases.json';
import {
  GateError, acceptStandardInGroup, acceptSuggestion, canFinalize, catalogue, confirmDetectedInGroup, confirmField, editField,
  gateReport, initState, reopenField, visibleFields, type Proposal, type SpecState,
} from '../src';

type Step = [string, ...unknown[]];
const NOW = cases.now;

function confirmAll(state: SpecState): SpecState {
  let s = state;
  for (const g of catalogue.groups) s = confirmDetectedInGroup(catalogue, s, g.id, NOW);
  for (let guard = 0; guard < 200; guard++) {
    const { remaining } = gateReport(catalogue, s);
    if (!remaining.length) break;
    const id = remaining[0]!;
    s = s[id]!.value !== null ? confirmField(s, id, NOW) : acceptSuggestion(s, id, NOW);
  }
  return s;
}

function run(state: SpecState, step: Step): SpecState {
  const [op, a, b] = step as [string, string, never];
  switch (op) {
    case 'confirmGroup': return confirmDetectedInGroup(catalogue, state, a, NOW);
    case 'acceptStandard': return acceptStandardInGroup(catalogue, state, a, NOW);
    case 'edit': return editField(catalogue, state, a, b, NOW);
    case 'editFails': expect(() => editField(catalogue, state, a, b, NOW), `${a}`).toThrow(GateError); return state;
    case 'confirm': return confirmField(state, a, NOW);
    case 'accept': return acceptSuggestion(state, a, NOW);
    case 'reopen': return reopenField(state, a);
    case 'confirmAll': return confirmAll(state);
    default: throw new Error(`unknown op ${op}`);
  }
}

describe('shared gate vectors (same file runs in pytest)', () => {
  for (const c of cases.cases) {
    it(c.name, () => {
      let s = initState(catalogue, c.proposals as Record<string, Proposal>);
      for (const step of c.steps as Step[]) s = run(s, step);
      const e = c.expect as Record<string, unknown>;
      const report = gateReport(catalogue, s);
      const vis = visibleFields(catalogue, s).map((f) => f.id);
      if ('confirmed' in e) expect(report.confirmed).toBe(e.confirmed);
      if ('remaining' in e) expect([...report.remaining].sort()).toEqual([...(e.remaining as string[])].sort());
      for (const id of (e.remainingIncludes as string[] | undefined) ?? []) expect(report.remaining, id).toContain(id);
      for (const id of (e.visibleIncludes as string[] | undefined) ?? []) expect(vis, id).toContain(id);
      for (const id of (e.visibleExcludes as string[] | undefined) ?? []) expect(vis, id).not.toContain(id);
      for (const id of (e.confirmedIds as string[] | undefined) ?? []) expect(s[id]!.confirmed, id).not.toBeNull();
      for (const id of (e.unconfirmedIds as string[] | undefined) ?? []) expect(s[id]!.confirmed, id).toBeNull();
      for (const [id, v] of Object.entries((e.values as Record<string, unknown> | undefined) ?? {})) expect(s[id]!.value, id).toEqual(v);
      for (const [id, v] of Object.entries((e.sources as Record<string, string> | undefined) ?? {})) expect(s[id]!.source, id).toBe(v);
      const cf = e.canFinalize as { withTick: boolean; withoutTick: boolean } | undefined;
      if (cf) {
        expect(canFinalize(catalogue, s, true)).toBe(cf.withTick);
        expect(canFinalize(catalogue, s, false)).toBe(cf.withoutTick);
      }
    });
  }
});
