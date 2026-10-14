import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { nextIndex, SHOWCASE, type ShowcaseBoard } from './showcase';

const dir = join(__dirname, '../../public/showcase');

describe('landing-page showcase', () => {
  it('rotates through the boards and wraps around', () => {
    expect(nextIndex(0, 6)).toBe(1);
    expect(nextIndex(5, 6)).toBe(0);
    expect(nextIndex(0, 0)).toBe(0);
  });

  it('has a texture pair and a usable outline for every board it promises (regenerate with /?export=showcase)', () => {
    const manifest = JSON.parse(readFileSync(join(dir, 'manifest.json'), 'utf8')) as ShowcaseBoard[];
    expect(manifest.map((b) => b.id)).toEqual(SHOWCASE.map((s) => s.id));
    for (const b of manifest) {
      expect(existsSync(join(dir, b.top)), b.top).toBe(true);
      expect(existsSync(join(dir, b.bottom)), b.bottom).toBe(true);
      expect(b.shape.box).toHaveLength(4);
      expect(b.shape.loops.some((l) => l.closed && !l.hole && l.points.length >= 3), `${b.id} outline`).toBe(true);
      expect(b.layers).toBeGreaterThanOrEqual(2);
    }
  });

  it('keeps the whole showcase small enough for a landing page', () => {
    const files = readFileSync(join(dir, 'manifest.json')).length;
    expect(files).toBeLessThan(60_000);
  });
});
