import { describe, expect, it } from 'vitest';
import {
  GateError, acceptSuggestion, buildSnapshot, canFinalize, catalogue, confirmDetectedInGroup, confirmField,
  detectConflicts, editField, gateReport, initState, largestOptionAtMost, optionsFor, reopenField, visibleFields,
  type Proposal,
} from '../src';

const T = '2026-10-09T12:00:00.000Z';
const gerber = (value: Proposal['value'], evidence: string, status: Proposal['status'] = 'detected', source: Proposal['source'] = 'gerber_x2'): Proposal => ({ value, source, evidence, status });

/** What a plain 2-layer KiCad upload (Olimex Rev D) would propose. */
const olimex = () =>
  initState(catalogue, {
    layers: gerber(2, '2 copper layers (F.Cu, B.Cu)'),
    sizeX: gerber(27.94, 'Edge cuts layer', 'detected', 'gerber_geometry'),
    sizeY: gerber(48.26, 'Edge cuts layer', 'detected', 'gerber_geometry'),
    minHole: gerber(0.3, 'Smallest drill 0.60 mm', 'detected', 'drill_file'),
    boardType: gerber('single', 'One closed outline', 'check', 'gerber_geometry'),
    minTrackSpace: gerber('6/6', 'Measured 6.3 mil', 'check', 'gerber_geometry'),
  });

describe('initial state', () => {
  it('marks everything not in the files as red with a suggestion', () => {
    const s = olimex();
    for (const id of ['thickness', 'finish', 'maskColor', 'silkColor', 'outerCopper', 'quantity', 'material']) {
      expect(s[id]!.status, id).toBe('needed');
      expect(s[id]!.value, id).toBeNull();
      expect(s[id]!.suggested, id).not.toBeNull();
    }
    expect(s.layers!.status).toBe('detected');
  });

  it('starts with nothing confirmed and the gate closed', () => {
    const s = olimex();
    const r = gateReport(catalogue, s);
    expect(r.confirmed).toBe(0);
    expect(canFinalize(catalogue, s, true)).toBe(false);
  });
});

describe('visibility and dependent options', () => {
  it('hides panel, Tg, metal-core and inner-copper fields on a 2-layer FR-4 single board', () => {
    let s = olimex();
    s = editField(catalogue, s, 'material', 'fr4', T);
    const ids = visibleFields(catalogue, s).map((f) => f.id);
    for (const hidden of ['panelRouteProcess', 'rogersModel', 'thermalConductivity', 'viaPlating', 'innerCopper', 'edgeBevel', 'layerOrder', 'customStackup', 'impedanceValue']) expect(ids).not.toContain(hidden);
    expect(ids).toContain('materialType');
  });

  it('shows thermal conductivity for aluminium and hides Tg', () => {
    const s = editField(catalogue, olimex(), 'material', 'aluminium', T);
    const ids = visibleFields(catalogue, s).map((f) => f.id);
    expect(ids).toContain('thermalConductivity');
    expect(ids).not.toContain('materialType');
  });

  it('asks about blind / buried vias only from 4 layers', () => {
    const two = olimex();
    const hdi = catalogue.fields.find((f) => f.id === 'hdiVias')!;
    expect(visibleFields(catalogue, two).map((f) => f.id)).not.toContain('hdiVias');
    expect(hdi.showDisabled).toBe(true);
    expect(visibleFields(catalogue, editField(catalogue, two, 'layers', 4, T)).map((f) => f.id)).toContain('hdiVias');
  });

  it('does not offer HDI as a base material (in the supplier form it is a via build)', () => {
    const material = catalogue.fields.find((f) => f.id === 'material')!;
    expect(optionsFor(material, olimex()).map((o) => o.value)).not.toContain('hdi');
  });

  it('drops the confirmation of a blind / buried via choice when layers drop below 4', () => {
    let s = editField(catalogue, olimex(), 'layers', 4, T);
    s = editField(catalogue, s, 'hdiVias', 'blind_buried', T);
    s = editField(catalogue, s, 'layers', 2, T);
    expect(s.hdiVias!.confirmed).toBeNull();
  });

  it('resets a thickness that the new material does not offer, and only that field', () => {
    let s = editField(catalogue, olimex(), 'material', 'fr4', T);
    s = editField(catalogue, s, 'thickness', 3.2, T);
    s = editField(catalogue, s, 'finish', 'enig', T);
    s = editField(catalogue, s, 'material', 'rogers', T);
    expect(s.thickness!.value).toBeNull();
    expect(s.thickness!.confirmed).toBeNull();
    expect(s.finish!.confirmed).not.toBeNull();
  });

  it('drops the confirmation of a field that was hidden, so it must be confirmed again', () => {
    let s = editField(catalogue, olimex(), 'layers', 4, T);
    s = editField(catalogue, s, 'innerCopper', 1, T);
    s = editField(catalogue, s, 'layers', 2, T);
    s = editField(catalogue, s, 'layers', 4, T);
    expect(s.innerCopper!.confirmed).toBeNull();
  });
});

describe('customer actions', () => {
  it('bulk confirm touches only green fields in the group', () => {
    const s = confirmDetectedInGroup(catalogue, olimex(), 'board', T);
    expect(s.sizeX!.confirmed?.how).toBe('bulk');
    expect(s.sizeY!.confirmed?.how).toBe('bulk');
    expect(s.boardType!.confirmed).toBeNull(); // yellow
    expect(s.quantity!.confirmed).toBeNull(); // red
    expect(s.minHole!.confirmed).toBeNull(); // different group (vias)
  });

  it('never bulk-confirms a green field that has no usable value', () => {
    const s0 = initState(catalogue, { layers: gerber(null, 'broken', 'detected') });
    const s = confirmDetectedInGroup(catalogue, s0, 'board', T);
    expect(s.layers!.confirmed).toBeNull();
  });

  it('editing a green field makes the customer the source and confirms it', () => {
    const s = editField(catalogue, olimex(), 'sizeX', 30, T);
    expect(s.sizeX!.source).toBe('customer');
    expect(s.sizeX!.value).toBe(30);
    expect(s.sizeX!.confirmed).toEqual({ by: 'customer', at: T, how: 'edit' });
    expect(s.sizeX!.status).toBe('detected'); // original system confidence is kept for the audit trail
  });

  it('rejects invalid edits', () => {
    expect(() => editField(catalogue, olimex(), 'layers', 3, T)).toThrow(GateError);
    expect(() => editField(catalogue, olimex(), 'sizeX', -1, T)).toThrow(GateError);
    expect(() => editField(catalogue, olimex(), 'specialRequest', 'x'.repeat(201), T)).toThrow(GateError);
  });

  it('lets the customer choose a thickness before the material, assuming the standard material', () => {
    const s = editField(catalogue, olimex(), 'thickness', 1.6, T);
    expect(s.thickness!.value).toBe(1.6);
    expect(() => editField(catalogue, olimex(), 'thickness', 99, T)).toThrow(GateError);
    expect(acceptSuggestion(olimex(), 'thickness', T).thickness!.value).toBe(1.6);
  });

  it('cannot confirm a red field without a value, but can accept its suggestion', () => {
    expect(() => confirmField(olimex(), 'finish', T)).toThrow(GateError);
    const s = acceptSuggestion(olimex(), 'finish', T);
    expect(s.finish!.value).toBe('hasl_leadfree');
    expect(s.finish!.source).toBe('default');
    expect(s.finish!.confirmed?.how).toBe('field');
  });

  it('reopening a field leaves the others confirmed', () => {
    let s = editField(catalogue, olimex(), 'finish', 'enig', T);
    s = editField(catalogue, s, 'maskColor', 'black', T);
    s = reopenField(s, 'finish');
    expect(s.finish!.confirmed).toBeNull();
    expect(s.maskColor!.confirmed).not.toBeNull();
  });
});

describe('the gate', () => {
  function allConfirmed() {
    let s = olimex();
    for (const g of catalogue.groups) s = confirmDetectedInGroup(catalogue, s, g.id, T);
    for (let guard = 0; guard < 100; guard++) {
      const { remaining } = gateReport(catalogue, s);
      if (!remaining.length) break;
      const id = remaining[0]!;
      s = s[id]!.value !== null ? confirmField(s, id, T) : acceptSuggestion(s, id, T);
    }
    return s;
  }

  it('stays closed until the very last field is confirmed', () => {
    let s = olimex();
    expect(canFinalize(catalogue, s, true)).toBe(false);
    s = allConfirmed();
    expect(gateReport(catalogue, s).remaining).toEqual([]);
    expect(canFinalize(catalogue, s, false)).toBe(false); // final tick required
    expect(canFinalize(catalogue, s, true)).toBe(true);
  });

  it('closes again if one confirmed field is reopened', () => {
    const s = reopenField(allConfirmed(), 'quantity');
    expect(gateReport(catalogue, s).remaining).toEqual(['quantity']);
    expect(canFinalize(catalogue, s, true)).toBe(false);
  });

  it('builds a snapshot with sources and timestamps only when open', () => {
    expect(() => buildSnapshot(catalogue, olimex(), { sessionId: 'x', nowIso: T, finalTick: true })).toThrow(GateError);
    const snap = buildSnapshot(catalogue, allConfirmed(), { sessionId: 'abc', nowIso: T, finalTick: true });
    expect(snap.sessionId).toBe('abc');
    expect(snap.fields.find((f) => f.id === 'layers')).toMatchObject({ value: 2, source: 'gerber_x2', confirmed: { how: 'bulk' } });
    expect(snap.fields.find((f) => f.id === 'finish')).toMatchObject({ source: 'default', status: 'needed' });
    expect(snap.fields.map((f) => f.id)).not.toContain('innerCopper'); // hidden for 2 layers
    expect(snap.finalConfirmation.text).toMatch(/exact specifications/);
  });
});

describe('conflicts between customer values and the files', () => {
  const facts = { copperLayerCount: 2, boardSizeMm: { x: 27.94, y: 48.26 }, minDrillMm: 0.6 };

  it('finds none when the customer agrees with the files', () => {
    expect(detectConflicts(olimex(), facts)).toEqual([]);
  });

  it('flags a layer-count contradiction without changing the state', () => {
    const s = editField(catalogue, olimex(), 'layers', 4, T);
    const c = detectConflicts(s, facts);
    expect(c.map((x) => x.fieldId)).toEqual(['layers']);
    expect(s.layers!.value).toBe(4);
  });

  it('accepts swapped width and length, flags real size differences', () => {
    let s = editField(catalogue, olimex(), 'sizeX', 48.26, T);
    s = editField(catalogue, s, 'sizeY', 27.94, T);
    expect(detectConflicts(s, facts)).toEqual([]);
    s = editField(catalogue, s, 'sizeX', 60, T);
    expect(detectConflicts(s, facts).map((x) => x.fieldId)).toEqual(['sizeX']);
  });

  it('flags a min-hole tier larger than the smallest drill', () => {
    const s = editField(catalogue, olimex(), 'minHole', 0.3, T);
    expect(detectConflicts(s, { ...facts, minDrillMm: 0.2 }).map((x) => x.fieldId)).toEqual(['minHole']);
    expect(detectConflicts(s, facts)).toEqual([]);
  });
});

describe('measurement to option mapping', () => {
  const holes = catalogue.fields.find((f) => f.id === 'minHole')!.options!.map((o) => o.value);
  it('maps a 0.60 mm smallest drill to the "above 0.30 mm" tier', () => expect(largestOptionAtMost(holes, 0.6)).toBe(0.31));
  it('maps exactly 0.30 to the 0.3 tier', () => expect(largestOptionAtMost(holes, 0.3)).toBe(0.3));
  it('maps exactly 0.15 to the 0.15 tier', () => expect(largestOptionAtMost(holes, 0.15)).toBe(0.15));
  it('returns null when the drill is below every tier', () => expect(largestOptionAtMost(holes, 0.05)).toBeNull());
});
