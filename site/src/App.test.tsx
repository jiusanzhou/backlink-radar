import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithLocale as render } from './test/render';
import { describe, expect, it, vi } from 'vitest';
import App from './App';
import { Pipeline } from './components/pipeline';
import { TooltipProvider } from './components/ui/tooltip';
import rawSnapshot from '../data/radar.json';
import type { RadarSnapshot } from './lib/types';
import { render as baseRender } from '@testing-library/react';
import { LocaleProvider } from './i18n/locale';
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

describe('Chinese-first localization', () => {
  it('defaults to Chinese and switches metadata and accessible names through a real round trip', async () => {
    const user = userEvent.setup();
    baseRender(<LocaleProvider><App /></LocaleProvider>);
    expect(document.documentElement.lang).toBe('zh-CN');
    expect(document.title).toBe('backlink-radar — 有证据的外链候选目录');
    expect(document.querySelector('meta[name="description"]')?.getAttribute('content')).toContain('外链候选');
    expect(screen.getByRole('radio', { name: `有效候选，${data.candidate_records.length} 条` })).toHaveAttribute('data-state', 'on');
    expect(screen.getAllByText('初探优先级').length).toBeGreaterThan(0);
    expect(screen.getByText('候选初探优先级')).toBeInTheDocument();
    expect(screen.getByText('MAX 65')).toBeInTheDocument();

    await user.selectOptions(screen.getByRole('combobox', { name: '界面语言' }), 'en');
    expect(document.documentElement.lang).toBe('en');
    expect(document.title).toBe('backlink-radar — measured backlink intelligence');
    expect(screen.getByRole('radio', { name: `Eligible candidates, ${data.candidate_records.length}` })).toHaveAttribute('data-state', 'on');
    expect(window.localStorage.getItem('backlink-radar.locale:v1')).toBe('en');

    await user.selectOptions(screen.getByRole('combobox', { name: 'Interface language' }), 'zh-CN');
    expect(screen.getByRole('radio', { name: `有效候选，${data.candidate_records.length} 条` })).toHaveAttribute('data-state', 'on');
    expect(window.localStorage.getItem('backlink-radar.locale:v1')).toBe('zh-CN');
  });

  it('preserves filters, selection and target details when switching the prompt language', async () => {
    const user = userEvent.setup();
    baseRender(<LocaleProvider><App /></LocaleProvider>);
    const host = data.candidate_records[0].host;

    await user.type(screen.getByRole('searchbox', { name: '搜索记录' }), host);
    await user.click(screen.getByRole('checkbox', { name: `选择 ${host}` }));
    await user.click(screen.getByRole('button', { name: `为 ${host} 准备 Agent prompt` }));
    await user.type(screen.getByLabelText('目标 URL'), 'https://wuma.dev/path');
    await user.type(screen.getByLabelText('显示名称'), 'Wuma');
    await user.type(screen.getByLabelText('描述'), 'Independent developer notes.');
    await user.click(screen.getByRole('button', { name: '生成单站 prompt' }));
    expect((screen.getByLabelText('已生成 prompt') as HTMLTextAreaElement).value).toContain(`主机: ${host}`);

    await user.selectOptions(screen.getByRole('combobox', { name: '界面语言' }), 'en');
    expect(screen.getByRole('searchbox', { name: 'Search records', hidden: true })).toHaveValue(host);
    expect(screen.getByRole('checkbox', { name: `Select ${host}`, hidden: true })).toBeChecked();
    expect(screen.getByLabelText('Target URL')).toHaveValue('https://wuma.dev/path');
    expect(screen.getByLabelText('Display name')).toHaveValue('Wuma');
    expect(screen.getByLabelText('Description')).toHaveValue('Independent developer notes.');
    expect(screen.queryByLabelText('Prepared prompt')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Generate one-host prompt' }));
    expect((screen.getByLabelText('Prepared prompt') as HTMLTextAreaElement).value).toContain(`Host: ${host}`);
  });

  it('restores an explicit language choice and falls back safely for unknown stored values', () => {
    window.localStorage.setItem('backlink-radar.locale:v1', 'en');
    const first = baseRender(<LocaleProvider><App /></LocaleProvider>);
    expect(screen.getByRole('combobox', { name: 'Interface language' })).toHaveValue('en');
    first.unmount();

    window.localStorage.setItem('backlink-radar.locale:v1', 'invalid');
    baseRender(<LocaleProvider><App /></LocaleProvider>);
    expect(screen.getByRole('combobox', { name: '界面语言' })).toHaveValue('zh-CN');
  });
  it('falls back to Chinese when storage is unavailable and still switches visibly', async () => {
    const user = userEvent.setup();
    const getItem = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('Storage disabled'); });
    const setItem = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Storage disabled'); });
    try {
      baseRender(<LocaleProvider><App /></LocaleProvider>);
      expect(screen.getByRole('combobox', { name: '界面语言' })).toHaveValue('zh-CN');
      await user.selectOptions(screen.getByRole('combobox', { name: '界面语言' }), 'en');
      expect(screen.getByRole('radio', { name: `Eligible candidates, ${data.candidate_records.length}` })).toHaveAttribute('data-state', 'on');
    } finally {
      getItem.mockRestore();
      setItem.mockRestore();
    }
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
