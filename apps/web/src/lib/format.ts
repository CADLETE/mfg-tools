import { optionsFor, type Answer, type CatalogueField, type Locale, type SpecState } from '@cadlete/schema';

export function optionLabel(field: CatalogueField, value: string | number | boolean, lang: Locale, state: SpecState): string {
  const opt = optionsFor(field, state).find((o) => o.value === value) ?? (field.options ?? []).find((o) => o.value === value);
  const text = opt?.label?.[lang] ?? String(value);
  return field.unit && !opt?.label && typeof value === 'number' ? `${text} ${field.unit}` : text;
}

export function displayValue(field: CatalogueField, value: Answer, lang: Locale, state: SpecState, none: string): string {
  if (value === null) return '—';
  if (Array.isArray(value)) return value.length ? value.map((v) => optionLabel(field, v, lang, state)).join(', ') : none;
  if (value === '') return none;
  if (field.kind === 'select') return optionLabel(field, value, lang, state);
  if (field.kind === 'number' && field.unit) return `${value} ${field.unit}`;
  return String(value);
}

/** Layer display order, bottom of the stack first. */
export function layerZ(use: string | null): number {
  switch (use) {
    case 'copper': return 2;
    case 'mask': return 3;
    case 'paste': return 4;
    case 'silk': return 5;
    case 'outline': return 6;
    case 'drill_pth':
    case 'drill_npth':
    case 'drill': return 7;
    default: return 0;
  }
}
