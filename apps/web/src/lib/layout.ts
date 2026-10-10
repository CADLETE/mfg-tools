/* How catalogue fields are drawn: which get pictures, which sit under another row, which cards start open. */

export const ART: Record<string, Record<string, string>> = {
  material: { fr4: 'fr4', flex: 'flex', aluminium: 'aluminium', copper_base: 'copper_base', rogers: 'rogers' },
  finish: {
    hasl_leaded: 'hasl_leaded', hasl_leadfree: 'hasl_leadfree', enig: 'enig', osp: 'osp', hard_gold: 'hard_gold',
    imm_silver: 'imm_silver', imm_tin: 'imm_tin', enepig: 'enepig', none: 'none',
  },
  viaProcess: { tenting: 'via_tenting', open: 'via_open', plugged: 'via_plugged', epoxy_filled: 'via_epoxy_filled', copper_filled: 'via_copper_filled' },
};

/** Fields drawn as a single row of picture tiles. Everything else is a one-line chip row (with a small picture where it helps). */
export const TILES: Record<string, 'lg' | 'sm'> = { material: 'lg' };

/** Rows drawn indented under the row above (they only matter when the row above says Yes). */
export const NESTED = new Set(['edgeBevel', 'impedanceValue', 'layerOrder', 'rogersModel', 'thermalConductivity', 'materialType', 'viaPlating', 'panelBreakAwayRail', 'panelRouteProcess', 'panelXOut', 'panelDesigns']);

/** Detail cards that start open. The rest are collapsed and show their current choices in the header. */
export const OPEN_CARDS = ['material'];

/** The group drawn as the compact essentials panel beside the viewer. Every other group is a detail card below it. */
export const ESSENTIALS_GROUP = 'board';

/** Material wording for the 3D view: the finish decides the exposed copper colour. */
export const FINISH_COLOR: Record<string, string> = {
  hasl_leaded: '#b9c0c8', hasl_leadfree: '#d3d8de', enig: '#e0ae3a', osp: '#c98a3a', hard_gold: '#f0c24a',
  imm_silver: '#e3e6ea', imm_tin: '#cdd1d6', enepig: '#d8a93a', none: '#b9772e',
};
export const MASK_COLOR: Record<string, string> = {
  green: '#1f7a3a', red: '#c8281f', yellow: '#e8bf10', blue: '#1b4fa8', white: '#ecece8', black: '#17181b',
  purple: '#6c3a9e', matte_black: '#262729', matte_green: '#2f6b3f', none: '#cdbb85',
};
export const SILK_COLOR: Record<string, string> = { white: '#f6f6f2', black: '#141414', yellow: '#f2c400', blue: '#2f63c4', grey: '#9a9ea4', none: 'transparent' };

/** Values shown in the first row; the rest sit under a "More" chip. Only for lists whose options come from another field. */
export const PRIMARY: Record<string, (string | number)[]> = {
  thickness: [0.8, 1.0, 1.2, 1.6, 2.0],
  finish: ['hasl_leaded', 'hasl_leadfree', 'enig'],
};
