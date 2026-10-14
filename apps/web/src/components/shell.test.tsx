import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { makeT } from '../lib/i18n';
import { Shell } from './Shell';

const t = makeT('en');
const shell = (onNew = vi.fn(), embed = false) =>
  render(<Shell lang="en" setLang={vi.fn()} t={t} onNew={onNew} embed={embed}><p>page</p></Shell>);

describe('left menu', () => {
  it('is narrow by default, with a short label under each icon, and marks the planned pages as soon', () => {
    shell();
    const nav = screen.getByRole('navigation', { name: 'Main menu' });
    expect(nav).toHaveTextContent('New');
    expect(nav).toHaveTextContent('Designs');
    expect(nav).toHaveTextContent('Orders');
    expect(screen.getByTitle('My designs (Soon)')).toHaveAttribute('aria-disabled', 'true');
    expect(screen.queryByText('Talk to an engineer')).toBeNull();
  });

  it('opens into a full panel while the pointer is on it, and closes when it leaves', () => {
    shell();
    const menu = screen.getByLabelText('Main', { selector: 'aside' });
    fireEvent.mouseEnter(menu);
    expect(screen.getByText('Talk to an engineer')).toBeInTheDocument();
    expect(screen.getByText('My designs')).toBeInTheDocument();
    fireEvent.mouseLeave(menu);
    expect(screen.queryByText('Talk to an engineer')).toBeNull();
  });

  it('opens for keyboard users too, and closes when focus moves out', () => {
    shell();
    const menu = screen.getByLabelText('Main', { selector: 'aside' });
    fireEvent.focus(screen.getByRole('button', { name: /New/ }));
    expect(screen.getByText('Talk to an engineer')).toBeInTheDocument();
    fireEvent.blur(menu, { relatedTarget: document.body });
    expect(screen.queryByText('Talk to an engineer')).toBeNull();
  });

  it('never moves the page: the content keeps a fixed gutter for the narrow menu', () => {
    shell();
    expect(screen.getByRole('main')).toHaveClass('md:pl-[88px]');
    fireEvent.mouseEnter(screen.getByLabelText('Main', { selector: 'aside' }));
    expect(screen.getByRole('main')).toHaveClass('md:pl-[88px]');
  });

  it('offers a skip link and one main landmark', () => {
    shell();
    expect(screen.getByRole('link', { name: 'Skip to main content' })).toHaveAttribute('href', '#main');
    expect(screen.getAllByRole('main')).toHaveLength(1);
  });

  it('starts a new project from the first entry', () => {
    const onNew = vi.fn();
    shell(onNew);
    fireEvent.click(screen.getByRole('button', { name: /New/ }));
    expect(onNew).toHaveBeenCalled();
  });

  it('shows no menu at all when embedded', () => {
    shell(vi.fn(), true);
    expect(screen.queryByRole('navigation', { name: 'Main menu' })).toBeNull();
  });
});
