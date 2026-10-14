import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { makeT } from '../lib/i18n';
import { JourneyStrip } from './JourneyStrip';

const t = makeT('en');
afterEach(() => vi.useRealTimers());

describe('journey strip', () => {
  it('names all six stages in order, each readable by a screen reader with its description', () => {
    render(<JourneyStrip t={t} />);
    const items = screen.getAllByRole('listitem').map((li) => li.textContent ?? '');
    expect(items).toHaveLength(6);
    expect(items[0]).toMatch(/Fabrication: Boards made/);
    expect(items[3]).toMatch(/QA\/QC testing: Inspected/);
    expect(items[5]).toMatch(/DDP delivery: Delivered to your door/);
  });

  it('lights the stages one after another, rests on the last, then starts again', () => {
    vi.useFakeTimers();
    render(<JourneyStrip t={t} />);
    const current = () => screen.queryByRole('button', { current: 'step' })?.textContent ?? '';
    act(() => { vi.advanceTimersByTime(300); });
    expect(current()).toMatch(/Fabrication/);
    for (let i = 0; i < 5; i++) act(() => { vi.advanceTimersByTime(1900); }); // each stage schedules the next after it renders
    expect(current()).toMatch(/DDP delivery/);
    act(() => { vi.advanceTimersByTime(3300); });
    expect(current()).toMatch(/Fabrication/);
  });

  it('shows a stage when it is pointed at and pauses the loop while it is', () => {
    vi.useFakeTimers();
    const { container } = render(<JourneyStrip t={t} />);
    act(() => { vi.advanceTimersByTime(300); });
    fireEvent.mouseEnter(screen.getByRole('button', { name: /Box build/ }));
    expect(container.querySelector('p.fade-in')?.textContent).toMatch(/Enclosure, cabling and final assembly/);
    act(() => { vi.advanceTimersByTime(10_000); });
    expect(screen.getByRole('button', { current: 'step' }).textContent).toMatch(/Box build/);
    fireEvent.mouseLeave(container.querySelector('ol')!.parentElement!);
    act(() => { vi.advanceTimersByTime(2000); });
    expect(screen.getByRole('button', { current: 'step' }).textContent).toMatch(/DDP delivery/);
  });

  it('shows every stage lit and does not loop when reduced motion is on', () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener() {}, removeEventListener() {} }));
    render(<JourneyStrip t={t} />);
    expect(screen.getByRole('button', { current: 'step' }).textContent).toMatch(/DDP delivery/);
    vi.unstubAllGlobals();
  });
});
