import type { BoardShape } from './composite';

/** One board of the landing-page showcase, as written by the exporter (public/showcase/manifest.json). */
export interface ShowcaseBoard {
  id: string;
  name: string;
  tag: string;
  layers: number;
  sizeMm: [number, number];
  thickness: number;
  /** Colour choices only for the picture; the customer picks their own in the form. */
  look: { maskColor: string; silkColor: string; finish: string };
  shape: BoardShape;
  top: string;
  bottom: string;
}

/** Which boards the showcase shows, in order, and how each is dressed. Real designs from the sample set. */
export const SHOWCASE: { id: string; maskColor: string; silkColor: string; finish: string }[] = [
  { id: 'olimex-esp32-devkit-lipo-rev-d', maskColor: 'green', silkColor: 'white', finish: 'hasl_leadfree' },
  { id: 'ulx3s', maskColor: 'matte_black', silkColor: 'white', finish: 'enig' },
  { id: 'butterstick', maskColor: 'blue', silkColor: 'white', finish: 'enig' },
  { id: 'librevna', maskColor: 'green', silkColor: 'white', finish: 'enig' },
  { id: 'orangecrab', maskColor: 'red', silkColor: 'white', finish: 'enig' },
  { id: 'cm5-minima', maskColor: 'purple', silkColor: 'white', finish: 'enig' },
];

/** Next index in the rotation, wrapping around. */
export const nextIndex = (i: number, n: number): number => (n === 0 ? 0 : (i + 1) % n);
