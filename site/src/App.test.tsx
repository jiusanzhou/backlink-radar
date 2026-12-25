import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import App from './App';
import { Pipeline } from './components/pipeline';
import { TooltipProvider } from './components/ui/tooltip';
import rawSnapshot from '../data/radar.json';
import type { RadarSnapshot } from './lib/types';
import { formatNumber } from './lib/format';

const data: RadarSnapshot = rawSnapshot;

describe('radar presentation', () => {
  it('defaults to eligible candidates and visibly distinguishes the measured set', async () => {
    const user = userEvent.setup();
    render(<App />);
    const eligibleCount = data.candidate_records.length;
    expect(screen.getByRole('radio', { name: `Eligible candidates, ${eligibleCount}` })).toHaveAttribute('data-state', 'on');
    expect(within(document.getElementById('records') as HTMLElement).getByRole('status')).toHaveTextContent(`Showing ${Math.min(40, eligibleCount)} of ${eligibleCount} eligible candidates`);
    expect(screen.getByText('Eligible candidates', { selector: 'p' }).parentElement?.parentElement).toHaveTextContent(formatNumber(data.candidates.eligible));

    await user.click(screen.getByRole('radio', { name: 'Measured records, 5' }));
    const headings = within(document.getElementById('records') as HTMLElement).getAllByRole('heading', { level: 3 });
    expect(headings.map((heading) => heading.textContent)).toEqual([
      'yesaas.com', 'aitoolscapital.com', 'aisotools.com', 'aibrew.io', 'agman.app',
    ]);
    expect(screen.getByRole('progressbar', { name: /yesaas\.com: 78 out of 110\. First-tier/ })).toBeInTheDocument();
  });

  it('expands measured evidence and restores its details trigger', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('radio', { name: 'Measured records, 5' }));
    expect(screen.queryByText(/Profile page published instantly/)).not.toBeInTheDocument();
    const trigger = screen.getByRole('button', { name: 'Show details for yesaas.com' });
    await user.click(trigger);
    expect(screen.getByText(/Profile page published instantly/)).toBeInTheDocument();
    const details = screen.getByText(/Profile page published instantly/).closest('.grid');
    const evidence = within(details as HTMLElement).getByRole('link', { name: 'Open evidence' });
    expect(evidence).toHaveAttribute('href', 'https://yesaas.com/website/wuma.dev/');
    expect(evidence).toHaveAttribute('rel', 'noopener noreferrer');
    await user.click(screen.getByRole('button', { name: 'Hide details for yesaas.com' }));
    expect(screen.queryByText(/Profile page published instantly/)).not.toBeInTheDocument();
  });

  it('publishes the agent skill, protocol, canonical data and exact install command', () => {
    render(<App />);
    expect(screen.getByRole('link', { name: 'Download SKILL.md' })).toHaveAttribute('href', '/skill/SKILL.md');
    expect(screen.getByRole('link', { name: 'Read the agent protocol' })).toHaveAttribute('href', '/agent-protocol.md');
    expect(screen.getAllByRole('link', { name: /canonical full JSON snapshot|Full snapshot|Full JSON/ }).some((link) => link.getAttribute('href') === '/backlinks.json')).toBe(true);
    expect(screen.getByLabelText('Agent skill install command')).toHaveTextContent('mkdir -p ~/.claude/skills/backlink-radar && curl -fL https://backlink.wencai.app/skill/SKILL.md -o ~/.claude/skills/backlink-radar/SKILL.md');
    expect(screen.getByLabelText('Agent skill install command')).not.toHaveTextContent('npx');
  });
});

describe('pipeline boundaries', () => {
  it('handles an entirely empty candidate pool without invalid percentages', () => {
    const empty: RadarSnapshot = {
      ...data,
      candidates: { ...data.candidates, total: 0, probed: 0, reachable: 0, submit_entry: 0, eligible: 0, withheld: 0, ai_submit: 0, pending: 0 },
    };
    render(<TooltipProvider><Pipeline data={empty} /></TooltipProvider>);
    const bars = screen.getAllByRole('progressbar');
    expect(bars).toHaveLength(4);
    for (const bar of bars) expect(bar).toHaveAttribute('aria-valuenow', '0');
    expect(screen.getAllByText('0%')).toHaveLength(4);
  });
});
