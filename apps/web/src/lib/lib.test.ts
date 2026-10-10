import { catalogue, getField, initState } from '@cadlete/schema';
import { describe, expect, it, vi } from 'vitest';
import { HEIGHT_MESSAGE, parseAllowedOrigins, readContext, startHeightReporter } from './embed';
import { displayValue, layerZ, optionLabel } from './format';
import { dictionaries, errorText, makeT } from './i18n';

describe('i18n', () => {
  it('has the same keys in English and German, none empty', () => {
    expect(Object.keys(dictionaries.de).sort()).toEqual(Object.keys(dictionaries.en).sort());
    for (const lang of ['en', 'de'] as const) for (const [k, v] of Object.entries(dictionaries[lang])) expect(v.length, `${lang}.${k}`).toBeGreaterThan(0);
  });

  it('keeps the same placeholders in both languages', () => {
    const vars = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join();
    for (const k of Object.keys(dictionaries.en) as (keyof typeof dictionaries.en)[]) expect(vars(dictionaries.de[k]), k).toBe(vars(dictionaries.en[k]));
  });

  it('substitutes variables and maps API error codes', () => {
    const t = makeT('en');
    expect(t('cardProgress', { done: 2, total: 5 })).toBe('2 of 5 confirmed');
    expect(errorText(t, 'path_escape', 'server text')).toMatch(/unsafe file path/);
    expect(errorText(t, 'something_new', 'server text')).toBe('server text');
    expect(errorText(t, 'something_new', '')).toBe(t('errGeneric'));
  });
});

describe('embed context', () => {
  it('reads lang, embed and currency from the URL', () => {
    expect(readContext('?lang=de&embed=1&currency=eur', 'en-US')).toEqual({ embed: true, lang: 'de', currency: 'EUR', audit: false })
    expect(readContext('?audit=1', 'en').audit).toBe(true);
    expect(readContext('', 'de-AT').lang).toBe('de');
    expect(readContext('', 'fr-FR').lang).toBe('en');
    expect(readContext('?currency=nonsense&embed=2', 'en').currency).toBeNull();
    expect(readContext('?embed=2', 'en').embed).toBe(false);
  });

  it('keeps only exact http(s) origins', () => {
    expect(parseAllowedOrigins('https://cadletedesigns.com, http://localhost:4321,*, https://x.com/path, javascript:alert(1)')).toEqual([
      'https://cadletedesigns.com',
      'http://localhost:4321',
    ]);
    expect(parseAllowedOrigins(undefined)).toEqual([]);
  });

  it('does nothing unless embedded, framed and an origin is allow-listed', () => {
    const post = vi.fn();
    const win = { parent: { postMessage: post }, document: { documentElement: { scrollHeight: 640 } } } as unknown as Window;
    class RO { observe() {} disconnect() {} constructor(public cb: () => void) {} }
    vi.stubGlobal('ResizeObserver', RO);
    startHeightReporter({ embed: false, lang: 'en', currency: null, audit: false }, ['https://a.com'], win)();
    startHeightReporter({ embed: true, lang: 'en', currency: null, audit: false }, [], win)();
    expect(post).not.toHaveBeenCalled();
    startHeightReporter({ embed: true, lang: 'en', currency: null, audit: false }, ['https://a.com', 'https://b.com'], win)();
    expect(post).toHaveBeenCalledWith({ type: HEIGHT_MESSAGE, height: 640 }, 'https://a.com');
    const self = { parent: undefined as unknown, document: win.document } as unknown as Window;
    (self as { parent: unknown }).parent = self;
    post.mockClear();
    startHeightReporter({ embed: true, lang: 'en', currency: null, audit: false }, ['https://a.com'], self)();
    expect(post).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});

describe('format', () => {
  const state = initState(catalogue);
  it('labels options in both languages', () => {
    expect(optionLabel(getField('maskColor'), 'matte_black', 'en', state)).toBe('Matte black');
    expect(optionLabel(getField('maskColor'), 'matte_black', 'de', state)).toBe('Schwarz matt');
  });
  it('shows units, none and dashes', () => {
    expect(displayValue(getField('sizeX'), 27.94, 'en', state, 'None')).toBe('27.94 mm');
    expect(displayValue(getField('advancedOptions'), [], 'en', state, 'None')).toBe('None');
    expect(displayValue(getField('layers'), null, 'en', state, 'None')).toBe('—');
  });
  it('stacks layers bottom to top', () => {
    expect(layerZ('copper')).toBeLessThan(layerZ('silk'));
    expect(layerZ('silk')).toBeLessThan(layerZ('outline'));
    expect(layerZ('outline')).toBeLessThan(layerZ('drill_pth'));
  });
});
