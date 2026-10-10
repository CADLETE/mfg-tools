/* Builds the realistic top and bottom face of the board in the browser from the per-layer SVGs the server already made.
   Colour and finish changes are instant: no server round trip. */
import type { LayerInfo } from '@cadlete/schema';
import { FINISH_COLOR, MASK_COLOR, SILK_COLOR } from './layout';

export type Side = 'top' | 'bottom';

export interface FacePlan {
  copper: string | null;
  mask: string | null;
  silk: string | null;
}

/** Picks which layer images make up one face of the board. Pure, so it is unit tested. */
export function planFace(layers: LayerInfo[], side: Side): FacePlan {
  const pick = (use: string) => layers.find((l) => l.use === use && l.side === side && l.svgUrl)?.svgUrl ?? null;
  return { copper: pick('copper'), mask: pick('mask'), silk: pick('silk') };
}

export interface Look {
  maskColor: string;
  silkColor: string;
  finish: string;
}

export function lookFromSpec(get: (id: string) => unknown): Look {
  const str = (v: unknown, d: string) => (typeof v === 'string' ? v : d);
  return { maskColor: str(get('maskColor'), 'green'), silkColor: str(get('silkColor'), 'white'), finish: str(get('finish'), 'hasl_leadfree') };
}

export const SUBSTRATE = '#cbb98a';

export function resolveColors(look: Look) {
  return {
    mask: MASK_COLOR[look.maskColor] ?? MASK_COLOR.green!,
    silk: SILK_COLOR[look.silkColor] ?? SILK_COLOR.white!,
    copper: FINISH_COLOR[look.finish] ?? FINISH_COLOR.hasl_leadfree!,
    hasMask: look.maskColor !== 'none',
  };
}

export interface BoardShape {
  box: number[]; // [minx, miny, maxx, maxy] frame the layer images were rendered with
  loops: { points: [number, number][]; closed: boolean; hole: boolean }[];
  holes: number[][];
}

const cache = new Map<string, Promise<HTMLImageElement>>();
export function loadImage(url: string): Promise<HTMLImageElement> {
  let p = cache.get(url);
  if (!p) {
    p = new Promise((resolve, reject) => {
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error(`Could not load ${url}`));
      img.src = url;
    });
    cache.set(url, p);
  }
  return p;
}

function layerCanvas(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return [c, c.getContext('2d')!];
}

function tinted(img: HTMLImageElement, color: string, w: number, h: number): HTMLCanvasElement {
  const [c, g] = layerCanvas(w, h);
  g.drawImage(img, 0, 0, w, h);
  g.globalCompositeOperation = 'source-in';
  g.fillStyle = color;
  g.fillRect(0, 0, w, h);
  return c;
}

/** Draws one face to a canvas whose transparent areas are outside the board and inside its holes. */
export async function composeFace(opts: {
  plan: FacePlan;
  shape: BoardShape;
  look: Look;
  width: number;
  resolveUrl: (u: string) => string;
}): Promise<HTMLCanvasElement> {
  const { plan, shape, look, resolveUrl } = opts;
  const [bx0, by0, bx1, by1] = shape.box as [number, number, number, number];
  const bw = bx1 - bx0;
  const bh = by1 - by0;
  const W = Math.round(opts.width);
  const H = Math.max(2, Math.round((W * bh) / bw));
  const px = (x: number) => ((x - bx0) / bw) * W;
  const py = (y: number) => ((by1 - y) / bh) * H;
  const col = resolveColors(look);

  const [out, g] = layerCanvas(W, H);

  // board area: outer loops filled, cut-out loops removed
  const area = new Path2D();
  for (const lp of shape.loops) {
    if (!lp.closed || lp.points.length < 3) continue;
    lp.points.forEach(([x, y], i) => (i === 0 ? area.moveTo(px(x), py(y)) : area.lineTo(px(x), py(y))));
    area.closePath();
  }
  g.save();
  g.clip(area, 'evenodd');

  g.fillStyle = SUBSTRATE;
  g.fillRect(0, 0, W, H);

  const [copperImg, maskImg, silkImg] = await Promise.all(
    [plan.copper, plan.mask, plan.silk].map((u) => (u ? loadImage(resolveUrl(u)).catch(() => null) : Promise.resolve(null))),
  );

  if (copperImg) g.drawImage(tinted(copperImg, col.copper, W, H), 0, 0);

  if (col.hasMask) {
    const [coat, cg] = layerCanvas(W, H);
    cg.globalAlpha = 0.9;
    cg.fillStyle = col.mask;
    cg.fillRect(0, 0, W, H);
    cg.globalAlpha = 1;
    if (maskImg) {
      cg.globalCompositeOperation = 'destination-out';
      cg.drawImage(maskImg, 0, 0, W, H); // the mask file draws the openings
    }
    g.drawImage(coat, 0, 0);
  }

  if (silkImg && col.silk !== 'transparent') g.drawImage(tinted(silkImg, col.silk, W, H), 0, 0);
  g.restore();

  // drill holes are see-through
  g.globalCompositeOperation = 'destination-out';
  g.fillStyle = '#000';
  g.strokeStyle = '#000';
  g.lineCap = 'round';
  for (const h of shape.holes) {
    const [x, y, d] = h as [number, number, number];
    const r = Math.max(1, (d / 2 / bw) * W);
    if (h.length === 6) {
      g.lineWidth = r * 2;
      g.beginPath();
      g.moveTo(px(x), py(y));
      g.lineTo(px(h[4]!), py(h[5]!));
      g.stroke();
    } else {
      g.beginPath();
      g.arc(px(x), py(y), r, 0, Math.PI * 2);
      g.fill();
    }
  }
  g.globalCompositeOperation = 'source-over';
  return out;
}
