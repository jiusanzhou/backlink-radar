import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import App from './App';
import { Pipeline } from './components/pipeline';
import { TooltipProvider } from './components/ui/tooltip';
import rawSnapshot from '../data/radar.json';
import type { RadarSnapshot } from './lib/types';

const data: RadarSnapshot = rawSnapshot;

describe('radar presentation', () => {
  it('renders the measured evidence in descending score order', () => {
    render(<App />);
    expect(screen.getByRole('status')).toHaveTextContent('Showing 5 of 5 measured records');
    const headings = screen.getAllByRole('heading', { level: 3 }).filter((heading) => heading.textContent?.includes('.'));
    expect(headings.map((heading) => heading.textContent)).toEqual([
      'yesaas.com', 'aitoolscapital.com', 'aisotools.com', 'aibrew.io', 'agman.app',
    ]);
    expect(screen.getByRole('progressbar', { name: /yesaas\.com: 78 out of 110\. First-tier/ })).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: /aisotools\.com: 58 out of 110\. Below the first-tier/ })).toBeInTheDocument();
  });

  it('combines status and category filters and exposes a useful empty state', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('radio', { name: 'Live status, 1 records' }));
    expect(screen.getByRole('status')).toHaveTextContent('Showing 1 of 5 measured records');
    expect(screen.getByRole('heading', { name: 'yesaas.com' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'aibrew.io' })).not.toBeInTheDocument();

    await user.click(screen.getByRole('combobox', { name: 'Filter records by category' }));
    await user.click(await screen.findByRole('option', { name: 'Directory' }));
    expect(screen.getByText('No records match this combination.')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Showing 0 of 5 measured records');

    await user.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(screen.getByRole('status')).toHaveTextContent('Showing 5 of 5 measured records');
    expect(screen.getByRole('button', { name: 'Reset record filters' })).toBeDisabled();
  });

  it('filters by category and resets both controls', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('combobox', { name: 'Filter records by category' }));
    await user.click(await screen.findByRole('option', { name: 'Launch' }));
    expect(screen.getByRole('status')).toHaveTextContent('Showing 1 of 5 measured records');
    expect(screen.getByRole('heading', { name: 'aitoolscapital.com' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Reset record filters' }));
    expect(screen.getByRole('status')).toHaveTextContent('Showing 5 of 5 measured records');
    expect(screen.getByRole('combobox', { name: 'Filter records by category' })).toHaveTextContent('All categories');
  });

  it('expands a receipt with real links and collapses it again', async () => {
    const user = userEvent.setup();
    render(<App />);
    expect(screen.queryByText(/Profile page published instantly/)).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Show details for yesaas.com' }));
    expect(screen.getByText(/Profile page published instantly/)).toBeInTheDocument();
    const details = screen.getByText(/Profile page published instantly/).closest('.grid');
    expect(details).not.toBeNull();
    const evidence = within(details as HTMLElement).getByRole('link', { name: 'Open evidence' });
    expect(evidence).toHaveAttribute('href', 'https://yesaas.com/website/wuma.dev/');
    expect(evidence).toHaveAttribute('rel', 'noopener noreferrer');
    expect(screen.getAllByText('wuma.dev').length).toBeGreaterThan(0);

    await user.click(screen.getByRole('button', { name: 'Hide details for yesaas.com' }));
    expect(screen.queryByText(/Profile page published instantly/)).not.toBeInTheDocument();
  });

  it('does not imply an evidence link exists for submitted records', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'Show details for aibrew.io' }));
    expect(screen.getByText('No evidence URL recorded')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Open evidence' })).not.toBeInTheDocument();
  });
});

describe('pipeline boundaries', () => {
  it('handles an entirely empty candidate pool without invalid percentages', () => {
    const empty: RadarSnapshot = {
      ...data,
      candidates: { total: 0, reachable: 0, submit_entry: 0, ai_submit: 0, pending: 0 },
    };
    render(<TooltipProvider><Pipeline data={empty} /></TooltipProvider>);
    const bars = screen.getAllByRole('progressbar');
    expect(bars).toHaveLength(4);
    for (const bar of bars) expect(bar).toHaveAttribute('aria-valuenow', '0');
    expect(screen.getAllByText('0%')).toHaveLength(4);
  });
});
