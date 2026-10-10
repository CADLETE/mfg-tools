import { describe, expect, it } from 'vitest';
import type { OcctMesh } from 'occt-import-js';
import { mergeByColour } from './step-merge';

// two triangles forming a square at z=1, and one triangle at z=5
const square: OcctMesh = {
  name: 'board',
  color: [0.1, 0.2, 0.1],
  attributes: { position: { array: [0, 0, 1, 10, 0, 1, 10, 10, 1, 0, 10, 1] }, normal: { array: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1] } },
  index: { array: [0, 1, 2, 0, 2, 3] },
};
const chip: OcctMesh = {
  name: 'chip',
  attributes: { position: { array: [2, 2, 5, 4, 2, 5, 3, 4, 5] } },
  index: { array: [0, 1, 2] },
};

describe('mergeByColour', () => {
  it('groups meshes by colour and measures the box', () => {
    const m = mergeByColour([square, chip]);
    expect(m.parts).toHaveLength(2);
    expect(m.triangles).toBe(3);
    expect(m.box).toEqual([0, 0, 1, 10, 10, 5]);
    const board = m.parts.find((p) => p.color)!;
    expect(board.index.length).toBe(6);
    expect(board.position.length).toBe(12);
    expect(m.parts.find((p) => !p.color)!.index.length).toBe(3);
  });

  it('lets a face colour override its mesh colour and splits the triangles accordingly', () => {
    const gold: [number, number, number] = [0.9, 0.7, 0.2];
    const m = mergeByColour([{ ...square, brep_faces: [{ first: 0, last: 0, color: gold }, { first: 1, last: 1, color: null }] }]);
    expect(m.parts).toHaveLength(2);
    expect(m.parts.find((p) => p.color?.[0] === 0.9)!.index.length).toBe(3);
    expect(m.parts.find((p) => p.color?.[0] === 0.1)!.index.length).toBe(3);
  });

  it('fills missing normals with an up vector instead of failing', () => {
    const m = mergeByColour([chip]);
    expect(Array.from(m.parts[0]!.normal.slice(0, 3))).toEqual([0, 0, 1]);
  });

  it('does not touch the input vertex arrays (the loader caches and re-renders them)', () => {
    const before = JSON.stringify(square);
    mergeByColour([square]);
    expect(JSON.stringify(square)).toBe(before);
  });
});
