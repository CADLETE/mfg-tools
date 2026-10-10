import type { LayerInfo } from '@cadlete/schema';
import { describe, expect, it } from 'vitest';
import { lookFromSpec, planFace, resolveColors } from './composite';

const layer = (id: string, use: string, side: string, svgUrl: string | null = `/svg/${id}.svg`): LayerInfo => ({
  id, name: id, original: id, kind: 'gerber', role: null, use, side, via: 'x2', svgUrl, color: null, notes: [],
});

describe('face planning', () => {
  const layers = [layer('a', 'copper', 'top'), layer('b', 'copper', 'bottom'), layer('c', 'mask', 'top'), layer('d', 'silk', 'bottom'), layer('e', 'silk', 'top', null), layer('f', 'outline', 'none')];
  it('picks the layers of the requested side only', () => {
    expect(planFace(layers, 'top')).toEqual({ copper: '/svg/a.svg', mask: '/svg/c.svg', silk: null }); // top silk has no image
    expect(planFace(layers, 'bottom')).toEqual({ copper: '/svg/b.svg', mask: null, silk: '/svg/d.svg' });
  });
});

describe('look', () => {
  const spec: Record<string, unknown> = { maskColor: 'black', silkColor: 'yellow', finish: 'enig' };
  it('reads colours from the spec with safe defaults', () => {
    expect(lookFromSpec((id) => spec[id])).toEqual({ maskColor: 'black', silkColor: 'yellow', finish: 'enig' });
    expect(lookFromSpec(() => null)).toEqual({ maskColor: 'green', silkColor: 'white', finish: 'hasl_leadfree' });
  });
  it('maps finish to a copper colour, gold for ENIG and silver for HASL', () => {
    const gold = resolveColors({ maskColor: 'green', silkColor: 'white', finish: 'enig' }).copper;
    const silver = resolveColors({ maskColor: 'green', silkColor: 'white', finish: 'hasl_leadfree' }).copper;
    expect(gold).not.toBe(silver);
    expect(parseInt(gold.slice(1, 3), 16)).toBeGreaterThan(parseInt(gold.slice(5, 7), 16)); // more red than blue = warm
  });
  it('handles a board with no mask and unknown colours', () => {
    expect(resolveColors({ maskColor: 'none', silkColor: 'none', finish: 'enig' }).hasMask).toBe(false);
    expect(resolveColors({ maskColor: 'mystery', silkColor: 'mystery', finish: 'mystery' }).mask).toBeTruthy();
  });
});
