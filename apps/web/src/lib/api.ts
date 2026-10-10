import {
  AppConfigSchema, ApiErrorSchema, BoardGeometrySchema, BoardSpecSnapshotSchema, SampleSchema, SessionViewSchema,
  type Answer, type AppConfig, type BoardGeometry, type BoardSpecSnapshot, type Sample, type SessionView,
} from '@cadlete/schema';
import { z } from 'zod';

const BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, '') ?? '';

export class ApiError extends Error {
  constructor(public code: string, message: string, public status: number) {
    super(message);
  }
}

async function request<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, init);
  } catch {
    throw new ApiError('network', 'Could not reach the server.', 0);
  }
  if (res.status === 204) return undefined as T;
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    /* not JSON */
  }
  if (!res.ok) {
    const e = ApiErrorSchema.safeParse(body);
    throw new ApiError(e.success ? e.data.error : 'http_error', e.success ? e.data.message : `Request failed (${res.status}).`, res.status);
  }
  const parsed = schema.safeParse(body);
  if (!parsed.success) throw new ApiError('bad_response', 'The server sent an unexpected answer.', res.status);
  return parsed.data;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const api = {
  config: (): Promise<AppConfig> => request('/api/config', AppConfigSchema),
  samples: (): Promise<Sample[]> => request('/api/samples', z.array(SampleSchema)),
  upload: (files: File[]): Promise<SessionView> => {
    const fd = new FormData();
    for (const f of files) fd.append('files', f, f.name);
    return request('/api/sessions', SessionViewSchema, { method: 'POST', body: fd });
  },
  blank: (): Promise<SessionView> => request('/api/sessions/blank', SessionViewSchema, json('POST')),
  board: (sid: string): Promise<BoardGeometry> => request(`/api/sessions/${sid}/board`, BoardGeometrySchema),
  acceptStandard: (sid: string, group: string): Promise<SessionView> => request(`/api/sessions/${sid}/groups/${group}/accept-standard`, SessionViewSchema, json('POST')),
  setProject: (sid: string, name: string, notes: string): Promise<SessionView> => request(`/api/sessions/${sid}/project`, SessionViewSchema, json('PUT', { name, notes })),
  fromSample: (id: string): Promise<SessionView> => request(`/api/sessions/from-sample/${encodeURIComponent(id)}`, SessionViewSchema, json('POST')),
  edit: (sid: string, field: string, value: Answer): Promise<SessionView> => request(`/api/sessions/${sid}/fields/${field}/edit`, SessionViewSchema, json('POST', { value })),
  confirm: (sid: string, field: string): Promise<SessionView> => request(`/api/sessions/${sid}/fields/${field}/confirm`, SessionViewSchema, json('POST')),
  accept: (sid: string, field: string): Promise<SessionView> => request(`/api/sessions/${sid}/fields/${field}/accept-suggestion`, SessionViewSchema, json('POST')),
  confirmGroup: (sid: string, group: string): Promise<SessionView> => request(`/api/sessions/${sid}/groups/${group}/confirm-detected`, SessionViewSchema, json('POST')),
  assignRole: (sid: string, name: string, use: string, side: string): Promise<SessionView> =>
    request(`/api/sessions/${sid}/files/${encodeURIComponent(name)}/role`, SessionViewSchema, json('PUT', { use, side })),
  finalize: (sid: string, finalTick: boolean): Promise<BoardSpecSnapshot> => request(`/api/sessions/${sid}/finalize`, BoardSpecSnapshotSchema, json('POST', { finalTick })),
  snapshotUrl: (sid: string): string => `${BASE}/api/sessions/${sid}/snapshot`,
  layerUrl: (svgUrl: string): string => BASE + svgUrl,
  modelUrl: (url: string): string => BASE + url,
};
