/* Reads a STEP file with OpenCascade (occt-import-js, LGPL-2.1, loaded as a separate WASM file) off the main thread,
   and groups the triangles by colour so the 3D view needs only a few meshes. A big assembly can take a minute. */
import occtimportjs, { type OcctMesh } from 'occt-import-js';
import wasmUrl from 'occt-import-js/dist/occt-import-js.wasm?url';
import { mergeByColour, type StepRequest, type StepResponse } from './step-merge';

self.onmessage = async (e: MessageEvent<StepRequest>) => {
  try {
    const occt = await occtimportjs({ locateFile: () => wasmUrl });
    const r = occt.ReadStepFile(new Uint8Array(e.data.buffer), {
      linearUnit: 'millimeter',
      linearDeflectionType: 'bounding_box_ratio',
      linearDeflection: e.data.coarse ? 0.004 : 0.001,
      angularDeflection: 0.5,
    });
    if (!r.success || r.meshes.length === 0) throw new Error('empty');
    const model = mergeByColour(r.meshes as OcctMesh[]);
    const res: StepResponse = { ok: true, model };
    (self as unknown as Worker).postMessage(res, model.parts.flatMap((p) => [p.position.buffer, p.normal.buffer, p.index.buffer]) as Transferable[]);
  } catch (err) {
    const res: StepResponse = { ok: false, error: err instanceof Error ? err.message : 'failed' };
    (self as unknown as Worker).postMessage(res);
  }
};
