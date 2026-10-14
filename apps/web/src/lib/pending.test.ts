import { SessionViewSchema, type SessionView } from '@cadlete/schema';
import { describe, expect, it } from 'vitest';
import golden from '../../../../packages/schema/test/golden/session-olimex-rev-d.json';
import { pendingIds } from './pending';

const base: SessionView = SessionViewSchema.parse(golden);
const confirm = (s: SessionView, ids: string[]): SessionView => ({
  ...s,
  state: Object.fromEntries(Object.entries(s.state).map(([k, v]) => [k, ids.includes(k) ? { ...v, confirmed: { by: 'customer' as const, at: '2026-10-14T00:00:00Z', how: 'field' as const } } : v])),
});

describe('pendingIds', () => {
  it('lists every visible row that is not confirmed, in page order, with the size row once', () => {
    const ids = pendingIds(base);
    expect(ids[0]).toBe('boardType');
    expect(ids.filter((i) => i === 'sizeX')).toHaveLength(1);
    expect(ids).not.toContain('sizeY');
    expect(ids).not.toContain('innerCopper'); // hidden on a 2-layer board
    expect(ids.length).toBe(base.gate.total - 1); // width and length share one row
  });

  it('can be limited to one card, and shrinks as rows get confirmed', () => {
    const copper = pendingIds(base, 'copper');
    expect(copper).toContain('minTrackSpace');
    const after = confirm(base, ['outerCopper', 'impedanceControl']);
    expect(pendingIds(after, 'copper')).toEqual(copper.filter((i) => i !== 'outerCopper' && i !== 'impedanceControl'));
  });

  it('is empty when everything is confirmed', () => {
    expect(pendingIds(confirm(base, Object.keys(base.state)))).toEqual([]);
  });
});
