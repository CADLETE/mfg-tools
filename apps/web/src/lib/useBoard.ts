import type { BoardGeometry, SessionView } from '@cadlete/schema';
import { useEffect, useMemo, useState } from 'react';
import { api } from './api';
import { composeFace, lookFromSpec, planFace, type BoardShape, type Look, type Side } from './composite';

export interface Faces {
  top: HTMLCanvasElement | null;
  bottom: HTMLCanvasElement | null;
}

const FACE_WIDTH = 1800;

/** Fetches the board outline and holes, then builds the top and bottom face images, redoing only the faces when colours change. */
export function useBoard(session: SessionView) {
  const [geometry, setGeometry] = useState<BoardGeometry | null>(null);
  const [faces, setFaces] = useState<Faces>({ top: null, bottom: null });
  const [error, setError] = useState(false);

  const layerKey = session.layers.map((l) => `${l.id}:${l.use}:${l.side}:${l.svgUrl ? 1 : 0}`).join('|');
  useEffect(() => {
    let live = true;
    setGeometry(null);
    setFaces({ top: null, bottom: null });
    if (!session.hasFiles) return;
    api.board(session.id).then((g) => live && setGeometry(g)).catch(() => live && setError(true));
    return () => {
      live = false;
    };
  }, [session.id, session.hasFiles, layerKey]);

  const state = session.state;
  const look: Look = useMemo(() => lookFromSpec((id) => state[id]?.value ?? null), [state]);
  const lookKey = `${look.maskColor}|${look.silkColor}|${look.finish}`;

  const shape: BoardShape | null = useMemo(() => {
    if (!geometry || !geometry.box || geometry.loops.length === 0) return null;
    return { box: geometry.box, loops: geometry.loops, holes: geometry.holes };
  }, [geometry]);

  useEffect(() => {
    if (!shape) return;
    let live = true;
    (async () => {
      try {
        const [top, bottom] = await Promise.all(
          (['top', 'bottom'] as Side[]).map((side) =>
            composeFace({ plan: planFace(session.layers, side), shape, look, width: FACE_WIDTH, resolveUrl: api.layerUrl }),
          ),
        );
        if (live) setFaces({ top: top!, bottom: bottom! });
      } catch {
        if (live) setError(true);
      }
    })();
    return () => {
      live = false;
    };
    // layers identity is covered by layerKey; look by lookKey
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shape, lookKey, layerKey]);

  return { shape, faces, look, error, thickness: typeof state.thickness?.value === 'number' ? state.thickness.value : 1.6 };
}

export function webglAvailable(): boolean {
  try {
    const c = document.createElement('canvas');
    return Boolean(c.getContext('webgl2') || c.getContext('webgl'));
  } catch {
    return false;
  }
}
