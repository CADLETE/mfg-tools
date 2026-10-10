import raw from '../catalogue.json';
import { CatalogueSchema, type Catalogue, type CatalogueField } from './types';

/** The spec field catalogue (PCBWay field set and order). Validated once at load. */
export const catalogue: Catalogue = CatalogueSchema.parse(raw);

const byId = new Map<string, CatalogueField>(catalogue.fields.map((f) => [f.id, f]));

export function getField(id: string): CatalogueField {
  const f = byId.get(id);
  if (!f) throw new Error(`Unknown field: ${id}`);
  return f;
}
