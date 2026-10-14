import { catalogue, type SessionView } from '@cadlete/schema';

/**
 * The rows that still need the customer: visible fields that are not confirmed yet, in page order, optionally for one
 * card. The Y half of the size row is reported as the X row, because they are drawn together.
 */
export function pendingIds(session: SessionView, group?: string): string[] {
  const ids: string[] = [];
  for (const f of catalogue.fields) {
    if (group && f.group !== group) continue;
    if (!session.visible.includes(f.id) || session.state[f.id]?.confirmed) continue;
    const id = f.id === 'sizeY' ? 'sizeX' : f.id;
    if (!ids.includes(id)) ids.push(id);
  }
  return ids;
}

/** Scrolls a row into the middle of the window unless it is already fully visible above the bottom bar. */
export function ensureVisible(id: string, bottomBar = 96): void {
  const el = document.querySelector(`[data-field="${id}"]`);
  if (!el) return;
  const r = el.getBoundingClientRect();
  if (r.top < 64 || r.bottom > window.innerHeight - bottomBar) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
}
