import { useCallback, useEffect, useRef, useState } from 'react';

export interface View { k: number; x: number; y: number }
const HOME: View = { k: 1, x: 0, y: 0 };

/** Wheel zoom around the cursor plus drag to pan, for the 2D views. At zoom 1 the board is fitted and does not pan. */
export function useZoomPan(maxZoom = 40) {
  const [view, setView] = useState<View>(HOME);
  const frame = useRef<HTMLDivElement>(null);
  const drag = useRef<{ px: number; py: number; x: number; y: number } | null>(null);

  const zoom = useCallback((factor: number, cx?: number, cy?: number) => {
    setView((v) => {
      const k = Math.min(maxZoom, Math.max(1, v.k * factor));
      const r = frame.current?.getBoundingClientRect();
      const px = cx !== undefined && r ? cx - r.left - r.width / 2 : 0;
      const py = cy !== undefined && r ? cy - r.top - r.height / 2 : 0;
      const ratio = k / v.k;
      return k === 1 ? HOME : { k, x: px - (px - v.x) * ratio, y: py - (py - v.y) * ratio };
    });
  }, [maxZoom]);

  const reset = useCallback(() => setView(HOME), []);

  useEffect(() => {
    const el = frame.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      zoom(e.deltaY < 0 ? 1.15 : 1 / 1.15, e.clientX, e.clientY);
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  });

  const handlers = {
    onPointerDown: (e: React.PointerEvent<HTMLDivElement>) => {
      drag.current = { px: e.clientX, py: e.clientY, x: view.x, y: view.y };
      e.currentTarget.setPointerCapture(e.pointerId);
    },
    onPointerMove: (e: React.PointerEvent<HTMLDivElement>) => {
      const d = drag.current;
      if (d && view.k > 1) setView((v) => ({ ...v, x: d.x + (e.clientX - d.px), y: d.y + (e.clientY - d.py) }));
    },
    onPointerUp: () => { drag.current = null; },
    onPointerCancel: () => { drag.current = null; },
  };

  return { view, zoom, reset, frame, handlers };
}
