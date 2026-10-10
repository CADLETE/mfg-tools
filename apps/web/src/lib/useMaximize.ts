import { useCallback, useEffect, useState, type RefObject } from 'react';

/**
 * Full-screen for one element. Uses the browser's Fullscreen API when allowed and always keeps a CSS fallback
 * (an iframe without allow="fullscreen" is refused), so the button works everywhere. Esc exits in both cases.
 */
export function useMaximize(ref: RefObject<HTMLElement | null>) {
  const [max, setMax] = useState(false);

  const enter = useCallback(() => {
    setMax(true);
    try {
      void ref.current?.requestFullscreen?.().catch(() => {});
    } catch {
      /* fallback is already on */
    }
  }, [ref]);

  const exit = useCallback(() => {
    setMax(false);
    if (document.fullscreenElement) void document.exitFullscreen().catch(() => {});
  }, []);

  useEffect(() => {
    if (!max) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && exit();
    // the browser leaves native full screen on Esc without telling us through a key event
    const onFs = () => {
      if (!document.fullscreenElement) setMax(false);
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('fullscreenchange', onFs);
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('fullscreenchange', onFs);
      document.body.style.overflow = prev;
    };
  }, [max, exit]);

  return { max, enter, exit, toggle: () => (max ? exit() : enter()) };
}
