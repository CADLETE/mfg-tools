import { act, renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { useMaximize } from './useMaximize';

describe('useMaximize', () => {
  const ref = { current: document.createElement('div') };

  it('maximises, and Esc brings it back', () => {
    const { result } = renderHook(() => useMaximize(ref));
    expect(result.current.max).toBe(false);
    act(() => result.current.enter());
    expect(result.current.max).toBe(true);
    expect(document.body.style.overflow).toBe('hidden');
    act(() => { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); });
    expect(result.current.max).toBe(false);
    expect(document.body.style.overflow).not.toBe('hidden');
  });

  it('ignores Esc when not maximised and toggles with the button', () => {
    const { result } = renderHook(() => useMaximize(ref));
    act(() => { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); });
    expect(result.current.max).toBe(false);
    act(() => result.current.toggle());
    expect(result.current.max).toBe(true);
    act(() => result.current.toggle());
    expect(result.current.max).toBe(false);
  });
});
