import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { Sample } from '@cadlete/schema';
import { makeT } from '../lib/i18n';
import { SamplePicker } from './SamplePicker';
import { StartScreen } from './StartScreen';

const t = makeT('en');
const s = (id: string, name: string, layers: number): Sample => ({ id, name, description: `${name} board`, licence: 'MIT', source: 'https://example.com', tag: `${layers} layers`, layers });
const samples = [s('a', 'Simple One', 2), s('c', 'Eight Layer', 8), s('b', 'Four Layer', 4)];

describe('landing page samples', () => {
  const start = (onSample = vi.fn()) => render(<StartScreen t={t} config={null} samples={samples} busy={false} error={null} preview={false} embed={false} onFiles={vi.fn()} onSample={onSample} onQuick={vi.fn()} />);

  it('shows one Try Sample Boards button instead of listing every board', () => {
    start();
    expect(screen.getByRole('button', { name: /Try Sample Boards/ })).toBeInTheDocument();
    expect(screen.queryByText('Eight Layer')).toBeNull();
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('opens a picker grouped simple then complex (4 to 8 layers, fewest layers first) and loads the chosen board', () => {
    const onSample = vi.fn();
    start(onSample);
    fireEvent.click(screen.getByRole('button', { name: /Try Sample Boards/ }));
    const dialog = screen.getByRole('dialog');
    const names = within(dialog).getAllByRole('button').filter((b) => /Simple One|Four Layer|Eight Layer/.test(b.textContent ?? '')).map((b) => b.textContent!.match(/Simple One|Four Layer|Eight Layer/)![0]);
    expect(names).toEqual(['Simple One', 'Four Layer', 'Eight Layer']);
    fireEvent.click(within(dialog).getByRole('button', { name: /Eight Layer/ }));
    expect(onSample).toHaveBeenCalledWith('c');
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('closes on Escape', () => {
    start();
    fireEvent.click(screen.getByRole('button', { name: /Try Sample Boards/ }));
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});

describe('SamplePicker', () => {
  it('disables the cards while a board is loading', () => {
    render(<SamplePicker t={t} samples={samples} busy onPick={vi.fn()} onClose={vi.fn()} />);
    for (const b of screen.getAllByRole('button').filter((x) => /layers/.test(x.textContent ?? ''))) expect(b).toBeDisabled();
  });
});

describe('landing hero', () => {
  it('shows no fake illustration when 3D is unavailable (jsdom has no WebGL), and no leftover SVG board', () => {
    render(<StartScreen t={t} config={null} samples={samples} busy={false} error={null} preview={false} embed={false} onFiles={vi.fn()} onSample={vi.fn()} onQuick={vi.fn()} />);
    expect(screen.queryByRole('img', { name: /Illustration of a printed circuit board/ })).toBeNull();
  });
});
