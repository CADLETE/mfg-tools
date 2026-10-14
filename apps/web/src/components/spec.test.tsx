import { SessionViewSchema, getField, type SessionView } from '@cadlete/schema';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import golden from '../../../../packages/schema/test/golden/session-olimex-rev-d.json';
import { makeT } from '../lib/i18n';
import { Essentials } from './Essentials';
import { SpecField } from './SpecField';
import { SpecPage } from './SpecPage';
import { AuditContext, FlashContext } from './ui/Controls';

const base: SessionView = SessionViewSchema.parse(golden);
const t = makeT('en');
const acts = () => ({ edit: vi.fn(), confirm: vi.fn(), accept: vi.fn() });

function setField(session: SessionView, id: string, patch: Partial<SessionView['state'][string]>): SessionView {
  return { ...session, state: { ...session.state, [id]: { ...session.state[id]!, ...patch } } };
}

function renderField(id: string, session: SessionView = base, act = acts(), sibling = id === 'sizeX') {
  render(<SpecField field={getField(id)} session={session} lang="en" t={t} busy={false} act={act} sizeSibling={sibling ? getField('sizeY') : undefined} />);
  return act;
}

describe('click to confirm', () => {
  it('clicking the already-selected chip confirms it (layers: detected, unconfirmed)', () => {
    const act = renderField('layers');
    const two = screen.getByRole('radio', { name: '2' });
    expect(two).toHaveAttribute('aria-checked', 'true');
    fireEvent.click(two);
    expect(act.confirm).toHaveBeenCalledWith('layers');
    expect(act.edit).not.toHaveBeenCalled();
  });

  it('clicking another chip is a customer edit', () => {
    const act = renderField('layers');
    fireEvent.click(screen.getByRole('radio', { name: '4' }));
    expect(act.edit).toHaveBeenCalledWith('layers', 4);
  });

  it('clicking the suggested chip on a red row accepts our suggestion', () => {
    const act = renderField('maskColor');
    fireEvent.click(screen.getByRole('radio', { name: /^Green/ }));
    expect(act.accept).toHaveBeenCalledWith('maskColor');
  });

  it('does nothing when a confirmed chip is clicked again', () => {
    const confirmed = setField(base, 'layers', { confirmed: { by: 'customer', at: '2026-10-10T00:00:00Z', how: 'field' } });
    const act = renderField('layers', confirmed);
    fireEvent.click(screen.getByRole('radio', { name: '2' }));
    expect(act.confirm).not.toHaveBeenCalled();
    expect(act.edit).not.toHaveBeenCalled();
  });

  it('shows Ask us options disabled and cannot pick them', () => {
    const act = renderField('material');
    const flex = screen.getByRole('radio', { name: /Flex/ });
    expect(flex).toBeDisabled();
    fireEvent.click(flex);
    expect(act.edit).not.toHaveBeenCalled();
    expect(within(flex).getByText('Ask us')).toBeInTheDocument();
  });

  it('size row commits typed numbers as edits and has confirm ticks', () => {
    const act = renderField('sizeX');
    const width = screen.getByLabelText('Width') as HTMLInputElement;
    expect(width.value).toBe('27.94');
    fireEvent.change(width, { target: { value: '30' } });
    fireEvent.blur(width);
    expect(act.edit).toHaveBeenCalledWith('sizeX', 30);
    fireEvent.click(screen.getAllByRole('button', { name: 'Confirm this value' })[1]!);
    expect(act.confirm).toHaveBeenCalledWith('sizeY');
  });

  it('puts the long special-process list behind a collapsed summary and offers None needed', () => {
    const act = renderField('advancedOptions');
    fireEvent.click(screen.getByRole('button', { name: 'None needed' }));
    expect(act.accept).toHaveBeenCalledWith('advancedOptions');
    expect(document.querySelector('details')!.open).toBe(false);
  });

  it('greys out a dependent row instead of hiding it (inner copper on 2 layers)', () => {
    renderField('innerCopper');
    const row = document.querySelector('[data-field=innerCopper]')!;
    expect(row).toHaveAttribute('data-state', 'disabled');
    for (const r of within(row as HTMLElement).getAllByRole('radio')) expect(r).toBeDisabled();
  });
});

describe('spec page (detail cards below the viewer)', () => {
  const page = () => render(<SpecPage session={base} lang="en" t={t} busy={false} act={acts()} onStandard={vi.fn()} />);

  it('shows the six cards in order, with only Material and thickness open; the essentials live elsewhere', () => {
    page();
    const titles = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent);
    expect(titles).toEqual(['Material and thickness', 'Surface and colour', 'Copper and stack-up', 'Vias and drilling', 'Edges and special processes', 'Quality and delivery']);
    expect(document.querySelector('#card-material-body')).not.toBeNull();
    expect(document.querySelector('#card-surface-body')).toBeNull();
    expect(document.querySelector('#card-copper-body')).toBeNull();
    expect(document.querySelector('[data-field=layers]')).toBeNull();
  });

  it('each card with red rows offers Use standard options, which calls back with that card', () => {
    const onStandard = vi.fn();
    render(<SpecPage session={base} lang="en" t={t} busy={false} act={acts()} onStandard={onStandard} />);
    const buttons = screen.getAllByRole('button', { name: 'Use standard options' });
    expect(buttons.length).toBe(6);
    fireEvent.click(buttons[1]!);
    expect(onStandard).toHaveBeenCalledWith('surface');
  });

  it('opens a collapsed card on click and shows its rows', () => {
    page();
    fireEvent.click(screen.getAllByRole('button', { name: 'Copper and stack-up' })[0]!);
    expect(document.querySelector('#card-copper-body')).not.toBeNull();
    expect(screen.getByText('Outer copper weight')).toBeInTheDocument();
  });

  it('tells what is set on a collapsed card without opening it', () => {
    page();
    const vias = document.querySelector('#card-vias-h')!.closest('section')!;
    expect(vias.textContent).toMatch(/Tented/);
  });
});

describe('essentials panel', () => {
  it('holds only board type, size, quantity and layers, with the label above the options', () => {
    render(<Essentials session={base} lang="en" t={t} busy={false} act={acts()} onStandard={vi.fn()} />);
    for (const id of ['boardType', 'sizeX', 'quantity', 'layers']) expect(document.querySelector(`[data-field=${id}]`), id).not.toBeNull();
    for (const id of ['material', 'thickness', 'finish']) expect(document.querySelector(`[data-field=${id}]`), id).toBeNull();
  });
});

describe('essentials fit on one line', () => {
  it('uses short labels for the type and size rows and short option labels for the board type', () => {
    render(<Essentials session={base} lang="en" t={t} busy={false} act={acts()} onStandard={vi.fn()} />);
    expect(screen.getByRole('radio', { name: 'Single' })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'Supplier panel' })).toBeInTheDocument();
    expect(document.querySelector('[data-field=boardType]')!.textContent).toMatch(/Type/);
    expect(document.querySelector('[data-field=sizeX]')!.textContent).toMatch(/Size, mm/);
  });
});

describe('material card', () => {
  it('draws the base material as picture tiles and keeps the usual thicknesses in the first row', () => {
    render(<SpecPage session={base} lang="en" t={t} busy={false} act={acts()} onStandard={vi.fn()} />);
    const mat = document.querySelector('[data-field=material]') as HTMLElement;
    expect(within(mat).getAllByRole('radio').length).toBeGreaterThanOrEqual(4);
    const row = document.querySelector('[data-field=thickness]') as HTMLElement;
    expect(within(row).queryByRole('radio', { name: '3.2 mm' })).toBeNull();
    fireEvent.click(within(row).getByRole('button', { name: /More/ }));
    expect(within(row).getByRole('radio', { name: '3.2 mm' })).toBeInTheDocument();
  });
});

describe('pending rows pulse', () => {
  it('marks a row that is being pointed out, and not the others', () => {
    render(<FlashContext.Provider value={new Set(['minTrackSpace'])}><SpecPage session={base} lang="en" t={t} busy={false} act={acts()} onStandard={vi.fn()} /></FlashContext.Provider>);
    // the card holding the pointed-out row opens by itself
    const row = document.querySelector('[data-field=minTrackSpace]') as HTMLElement;
    expect(row).not.toBeNull();
    expect(row).toHaveClass('flash-pending');
    expect(row).toHaveAttribute('data-flash', 'true');
    expect(document.querySelector('[data-field=outerCopper]')).not.toHaveClass('flash-pending');
  });

  it('does not pulse anything by default', () => {
    render(<SpecPage session={base} lang="en" t={t} busy={false} act={acts()} onStandard={vi.fn()} />);
    expect(document.querySelector('.flash-pending')).toBeNull();
  });
});

describe('audit mode', () => {
  it('shows the supplier-form question and tick-box id behind each row and option, only when asked', () => {
    const { unmount } = render(<SpecField field={getField('finish')} session={base} lang="en" t={t} busy={false} act={acts()} />);
    expect(document.body.textContent).not.toMatch(/FAB-055/);
    unmount();
    render(<AuditContext.Provider value><SpecField field={getField('finish')} session={base} lang="en" t={t} busy={false} act={acts()} /></AuditContext.Provider>);
    expect(document.body.textContent).toMatch(/FAB-055/);
    expect(screen.getByRole('radio', { name: /ENIG/ })).toHaveAttribute('title', 'FAB-055: ENIG (immersion gold)');
  });
});
