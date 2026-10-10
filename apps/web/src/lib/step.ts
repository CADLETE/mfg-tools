/* Loads the customer's own STEP model so the 3D view can show the real board with its components. */
import { useEffect, useState } from 'react';
import { api } from './api';
import type { StepModel, StepRequest, StepResponse } from './step-merge';

export type { StepModel, StepPart } from './step-merge';

const cache = new Map<string, Promise<StepModel>>();
const COARSE_ABOVE_BYTES = 12 * 1024 * 1024;

/** Downloads and tessellates a STEP file in a worker. The result is cached per URL for the life of the page. */
export function loadStepModel(url: string): Promise<StepModel> {
  let p = cache.get(url);
  if (!p) {
    p = (async () => {
      const res = await fetch(api.modelUrl(url));
      if (!res.ok) throw new Error(`download ${res.status}`);
      const buffer = await res.arrayBuffer();
      return new Promise<StepModel>((resolve, reject) => {
        const w = new Worker(new URL('./step.worker.ts', import.meta.url), { type: 'module' });
        w.onmessage = (e: MessageEvent<StepResponse>) => {
          w.terminate();
          if (e.data.ok) resolve(e.data.model);
          else reject(new Error(e.data.error));
        };
        w.onerror = (e) => {
          w.terminate();
          reject(new Error(e.message || 'worker failed'));
        };
        const msg: StepRequest = { buffer, coarse: buffer.byteLength > COARSE_ABOVE_BYTES };
        w.postMessage(msg, [buffer]);
      });
    })();
    p.catch(() => cache.delete(url)); // a failed load may be retried
    cache.set(url, p);
  }
  return p;
}

export type StepState = { status: 'none' } | { status: 'loading' } | { status: 'ready'; model: StepModel } | { status: 'error' };

export function useStepModel(url: string | null): StepState {
  const [state, setState] = useState<StepState>({ status: url ? 'loading' : 'none' });
  useEffect(() => {
    if (!url) {
      setState({ status: 'none' });
      return;
    }
    let live = true;
    setState({ status: 'loading' });
    loadStepModel(url)
      .then((model) => live && setState({ status: 'ready', model }))
      .catch(() => live && setState({ status: 'error' }));
    return () => {
      live = false;
    };
  }, [url]);
  return state;
}
