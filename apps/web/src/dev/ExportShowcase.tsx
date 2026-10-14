/* Dev-only page: /?export=showcase. Loads each showcase board through the real API, draws its top and bottom face with the
   same code the viewer uses, and saves WebP textures plus a manifest into public/showcase (through the dev server).
   Run it with `npm run dev` and the API running; then commit the result. */
import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import { composeFace, planFace, type BoardShape } from '../lib/composite';
import { SHOWCASE, type ShowcaseBoard } from '../lib/showcase';

const WIDTH = 1400;

async function save(name: string, body: Blob | string) {
  const r = await fetch(`/__showcase?name=${encodeURIComponent(name)}`, { method: 'POST', body });
  if (!r.ok) throw new Error(`could not save ${name}`);
}

const toWebp = (c: HTMLCanvasElement) => new Promise<Blob>((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error('webp'))), 'image/webp', 0.9));

export default function ExportShowcase() {
  const [log, setLog] = useState<string[]>([]);
  useEffect(() => {
    let live = true;
    (async () => {
      const say = (m: string) => live && setLog((l) => [...l, m]);
      const samples = await api.samples();
      const manifest: ShowcaseBoard[] = [];
      for (const s of SHOWCASE) {
        say(`loading ${s.id}…`);
        const info = samples.find((x) => x.id === s.id);
        const session = await api.fromSample(s.id);
        const g = await api.board(session.id);
        if (!g.box) throw new Error(`${s.id} has no outline`);
        const shape: BoardShape = { box: g.box, loops: g.loops, holes: g.holes.length <= 300 ? g.holes : [] }; // the texture already has the holes cut out
        const look = { maskColor: s.maskColor, silkColor: s.silkColor, finish: s.finish };
        for (const side of ['top', 'bottom'] as const) {
          const canvas = await composeFace({ plan: planFace(session.layers, side), shape: { ...shape, holes: g.holes }, look, width: WIDTH, resolveUrl: api.layerUrl });
          await save(`${s.id}-${side}.webp`, await toWebp(canvas));
        }
        const [x0, y0, x1, y1] = g.box;
        manifest.push({
          id: s.id, name: info?.name ?? s.id, tag: info?.tag ?? '', layers: session.facts.copperLayerCount ?? 2,
          sizeMm: [Number((x1! - x0!).toFixed(1)), Number((y1! - y0!).toFixed(1))], thickness: 1.6, look, shape,
          top: `${s.id}-top.webp`, bottom: `${s.id}-bottom.webp`,
        });
        say(`saved ${s.id}`);
      }
      await save('manifest.json', JSON.stringify(manifest));
      say('done: public/showcase is ready');
    })().catch((e) => setLog((l) => [...l, `ERROR ${e instanceof Error ? e.message : e}`]));
    return () => { live = false; };
  }, []);
  return <pre data-export-log className="p-6 text-sm">{log.join('\n')}</pre>;
}
