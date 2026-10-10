/* Pure helpers for the STEP loader, kept apart from the worker so they can be unit tested. */
import type { OcctMesh } from 'occt-import-js';

export interface StepRequest { buffer: ArrayBuffer; coarse?: boolean }
export interface StepPart {
  /** sRGB 0..1, or null when the STEP file gave no colour. */
  color: [number, number, number] | null;
  position: Float32Array;
  normal: Float32Array;
  index: Uint32Array;
}
export interface StepModel {
  parts: StepPart[];
  /** [minx, miny, minz, maxx, maxy, maxz] in millimetres, STEP axes (Z up). */
  box: [number, number, number, number, number, number];
  triangles: number;
}
export type StepResponse = { ok: true; model: StepModel } | { ok: false; error: string };

interface Bucket { color: StepPart['color']; pos: number[]; nor: number[]; idx: number[] }

const key = (c: StepPart['color']) => (c ? c.map((v) => v.toFixed(3)).join(',') : 'none');

/** Merges every mesh of a STEP file into one mesh per colour (a face's own colour wins over its mesh's colour). */
export function mergeByColour(meshes: OcctMesh[]): StepModel {
  const buckets = new Map<string, Bucket>();
  const box: StepModel['box'] = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
  let triangles = 0;

  for (const m of meshes) {
    const pos = m.attributes.position.array;
    const nor = m.attributes.normal?.array;
    const idx = m.index.array;
    const total = Math.floor(idx.length / 3);
    const faces = m.brep_faces && m.brep_faces.length > 0 ? m.brep_faces : [{ first: 0, last: total - 1, color: null }];
    const meshColor = m.color ?? null;

    for (const f of faces) {
      const color = f.color ?? meshColor;
      let b = buckets.get(key(color));
      if (!b) buckets.set(key(color), (b = { color, pos: [], nor: [], idx: [] }));
      const remap = new Map<number, number>();
      for (let t = f.first; t <= f.last && t < total; t++) {
        for (let k = 0; k < 3; k++) {
          const v = idx[t * 3 + k]!;
          let n = remap.get(v);
          if (n === undefined) {
            n = b.pos.length / 3;
            remap.set(v, n);
            const x = pos[v * 3]!, y = pos[v * 3 + 1]!, z = pos[v * 3 + 2]!;
            b.pos.push(x, y, z);
            b.nor.push(nor ? nor[v * 3]! : 0, nor ? nor[v * 3 + 1]! : 0, nor ? nor[v * 3 + 2]! : 1);
            if (x < box[0]) box[0] = x; if (y < box[1]) box[1] = y; if (z < box[2]) box[2] = z;
            if (x > box[3]) box[3] = x; if (y > box[4]) box[4] = y; if (z > box[5]) box[5] = z;
          }
          b.idx.push(n);
        }
        triangles++;
      }
    }
  }

  const parts: StepPart[] = [...buckets.values()]
    .filter((b) => b.idx.length > 0)
    .map((b) => ({ color: b.color, position: new Float32Array(b.pos), normal: new Float32Array(b.nor), index: new Uint32Array(b.idx) }));
  return { parts, box, triangles };
}
