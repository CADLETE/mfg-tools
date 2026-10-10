/** Embed support. The tool runs standalone; when framed with ?embed=1 it can report its height to the host page. */

export interface EmbedContext {
  embed: boolean;
  lang: 'en' | 'de';
  currency: string | null;
  /** ?audit=1 shows the supplier-form question behind every option, for Cadlete staff checking coverage. */
  audit: boolean;
}

export function readContext(search: string, navigatorLang: string): EmbedContext {
  const q = new URLSearchParams(search);
  const lang = q.get('lang') === 'de' ? 'de' : q.get('lang') === 'en' ? 'en' : navigatorLang.toLowerCase().startsWith('de') ? 'de' : 'en';
  const currency = q.get('currency');
  return { embed: q.get('embed') === '1', lang, currency: currency && /^[A-Za-z]{3}$/.test(currency) ? currency.toUpperCase() : null, audit: q.get('audit') === '1' };
}

/** Parse the comma separated list of parent origins allowed to receive messages. Only exact http(s) origins are kept. */
export function parseAllowedOrigins(raw: string | undefined): string[] {
  return (raw ?? '')
    .split(',')
    .map((s) => s.trim())
    .filter((s) => {
      try {
        const u = new URL(s);
        return (u.protocol === 'https:' || u.protocol === 'http:') && u.origin === s;
      } catch {
        return false;
      }
    });
}

export const HEIGHT_MESSAGE = 'cadlete-pcb:height';

/** Tells the parent page how tall the tool is. Does nothing unless embedded, framed, and a parent origin is allow-listed. */
export function startHeightReporter(ctx: EmbedContext, allowed: string[], win: Window = window): () => void {
  if (!ctx.embed || win.parent === win || allowed.length === 0) return () => {};
  const target = allowed[0]!;
  const send = () => win.parent.postMessage({ type: HEIGHT_MESSAGE, height: Math.ceil(win.document.documentElement.scrollHeight) }, target);
  const ro = new ResizeObserver(send);
  ro.observe(win.document.documentElement);
  send();
  return () => ro.disconnect();
}
