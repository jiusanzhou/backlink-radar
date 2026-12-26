import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithLocale as render } from '../test/render';
import { describe, expect, it, vi } from 'vitest';
import rawSnapshot from '../../data/radar.json';
import type { CandidateRecord, RadarSnapshot } from '@/lib/types';
import { useI18n } from '@/i18n/locale';
import { RecordLedger } from './record-ledger';
import { TooltipProvider } from './ui/tooltip';

const data = rawSnapshot as RadarSnapshot;

function candidate({ host, ...partial }: Partial<CandidateRecord> & Pick<CandidateRecord, 'host'>): CandidateRecord {
  return {
    host,
    added_date: '2026-12-24',
    suggested_category: 'directory',
    suggested_fee: 'free',
    suggested_login: 'none',
    probe_status: 'ok',
    probe_http: '200',
    probe_title: `${host} remote title`,
    ai_signal: 'no',
    submit_probe: `https://${host}/submit`,
    probed_date: '2026-12-24',
    submit_http: '',
    submit_title: '',
    submit_lang: '',
    submit_form: '',
    probe_category: '',
    probe_fee: '',
    probe_login: '',
    submission_priority: { score: 10, observed: 1, total: 5 },
    flow_url: '',
    ...partial,
  };
}

const candidates = [
  candidate({ host: 'zeta.example', probe_title: 'General startup directory', probe_category: 'directory', submission_priority: { score: 30, observed: 3, total: 5 }, probed_date: '2026-12-22' }),
  candidate({ host: 'alpha.example', suggested_category: 'directory', suggested_fee: 'paid', suggested_login: 'none', probe_title: 'AI tools for builders', ai_signal: 'yes', probe_category: 'launch', probe_fee: 'free_upsell', probe_login: 'account', submission_priority: { score: 55, observed: 5, total: 5 }, submit_http: '200', submit_title: 'Submit an AI tool', submit_lang: 'en', submit_form: 'yes', probed_date: '2026-12-20', flow_url: '/flows/alpha.example.json' }),
  candidate({ host: 'beta.example', probe_title: 'Beta product directory', probe_category: 'directory', probe_fee: 'paid', probe_login: 'account', submission_priority: { score: 30, observed: 4, total: 5 }, probed_date: '2026-12-24' }),
];

function fixture(overrides: Partial<RadarSnapshot> = {}): RadarSnapshot {
  return { ...data, candidate_records: candidates, candidates: { ...data.candidates, eligible: candidates.length, total: candidates.length }, ...overrides };
}

function renderLedger(value = fixture()) {
  const rendered = render(<TooltipProvider><RecordLedger data={value} /></TooltipProvider>);
  return { ...rendered, section: document.getElementById('records') as HTMLElement };
}

function EnglishSwitch() {
  const { setLocale } = useI18n();
  return <button type="button" onClick={() => setLocale('en')}>English</button>;
}

function blobText(blob: Blob) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsText(blob);
  });
}

async function selectOption(user: ReturnType<typeof userEvent.setup>, name: string | RegExp, option: string | RegExp) {
  await user.click(screen.getByRole('combobox', { name }));
  await user.click(await screen.findByRole('option', { name: option }));
}

describe('candidate directory', () => {
  it('searches host and title, combines AI/category filters, and resets', async () => {
    const user = userEvent.setup();
    const { section } = renderLedger();
    expect(within(section).getByRole('status')).toHaveTextContent('Showing 3 of 3 eligible candidates');
    expect(within(section).getAllByRole('heading', { level: 3 }).map((item) => item.textContent)).toEqual(['alpha.example', 'beta.example', 'zeta.example']);
    expect(within(section).getAllByText('Submission priority')).toHaveLength(3);
    expect(within(section).getAllByText('Category (inferred from page text)')).toHaveLength(3);
    expect(within(section).getByText('5/5 dimensions probed')).toBeInTheDocument();
    expect(within(section).queryByRole('progressbar')).not.toBeInTheDocument();
    expect(within(section).getAllByText('Unmeasured candidate')).toHaveLength(3);

    await user.type(screen.getByRole('searchbox', { name: 'Search records' }), 'AI tools for builders');
    expect(within(section).getByRole('status')).toHaveTextContent('Showing 1 of 1 eligible candidates (3 total)');
    expect(screen.getByRole('heading', { name: 'alpha.example' })).toBeInTheDocument();
    await user.clear(screen.getByRole('searchbox', { name: 'Search records' }));
    await selectOption(user, 'Filter records by AI relevance', 'AI related');
    expect(screen.getByRole('heading', { name: 'alpha.example' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'beta.example' })).not.toBeInTheDocument();
    await selectOption(user, 'Filter records by category', 'Directory');
    expect(screen.getByText('No records match this combination.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(within(section).getByRole('status')).toHaveTextContent('Showing 3 of 3 eligible candidates');
    expect(screen.getByRole('button', { name: 'Reset record filters' })).toBeDisabled();
  });

  it('labels missing candidate categories as undetected rather than pending', async () => {
    const user = userEvent.setup();
    const unknown = candidate({ host: 'unknown.example', probe_title: 'Independent notes for makers' });
    renderLedger(fixture({ candidate_records: [unknown], candidates: { ...data.candidates, eligible: 1, total: 1 } }));
    expect(screen.getByText('Category (inferred from page text)').parentElement).toHaveTextContent('Not detected');
    await selectOption(user, 'Filter records by category', 'Not detected');
    expect(screen.getByRole('heading', { name: 'unknown.example' })).toBeInTheDocument();
  });

  it('sorts candidates by probe date and progressively loads only on request', async () => {
    const user = userEvent.setup();
    const first = renderLedger();
    await selectOption(user, 'Sort records', 'Probe date: newest first');
    expect(screen.getAllByRole('heading', { level: 3 }).slice(0, 3).map((item) => item.textContent)).toEqual(['beta.example', 'zeta.example', 'alpha.example']);
    await user.click(screen.getByRole('button', { name: 'Reset record filters' }));
    expect(screen.getAllByRole('heading', { level: 3 }).slice(0, 3).map((item) => item.textContent)).toEqual(['alpha.example', 'beta.example', 'zeta.example']);
    first.unmount();

    const many = Array.from({ length: 45 }, (_, index) => candidate({ host: `host-${String(index).padStart(2, '0')}.example` }));
    const { section, unmount } = renderLedger(fixture({ candidate_records: many, candidates: { ...data.candidates, eligible: 45, total: 45 } }));
    expect(within(section).getByRole('status')).toHaveTextContent('Showing 40 of 45 eligible candidates');
    expect(within(section).queryByRole('heading', { name: 'host-40.example' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Load 5 more/ }));
    expect(within(section).getByRole('status')).toHaveTextContent('Showing 45 of 45 eligible candidates');
    expect(screen.getByRole('heading', { name: 'host-44.example' })).toBeInTheDocument();
    unmount();
  });

  it('preserves selected rows across clear and reset, and exposes entry-page signals', async () => {
    const user = userEvent.setup();
    renderLedger();
    await user.click(screen.getByRole('checkbox', { name: 'Select zeta.example' }));
    await user.type(screen.getByRole('searchbox', { name: 'Search records' }), 'no-such-host.example');
    await user.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(screen.getByRole('checkbox', { name: 'Select zeta.example' })).toBeChecked();

    await selectOption(user, 'Sort records', 'Probe date: newest first');
    await user.click(screen.getByRole('button', { name: 'Reset record filters' }));
    expect(screen.getByRole('checkbox', { name: 'Select zeta.example' })).toBeChecked();

    await user.click(screen.getByRole('button', { name: 'Show details for alpha.example' }));
    expect(screen.getByText('Static form').parentElement).toHaveTextContent('Detected');
    expect(screen.getByText('Submit an AI tool')).toBeInTheDocument();
    expect(screen.getByText('Entry HTTP')).toBeInTheDocument();
  });

  it('exports hidden selected rows in stable sort order after changing filters', async () => {
    const user = userEvent.setup();
    const { section } = renderLedger();
    await user.click(screen.getByRole('checkbox', { name: 'Select zeta.example' }));
    await user.click(screen.getByRole('checkbox', { name: 'Select alpha.example' }));
    expect(within(section).getByRole('status')).toHaveTextContent('2 selected');
    await user.type(screen.getByRole('searchbox', { name: 'Search records' }), 'beta.example');
    expect(screen.getByRole('button', { name: 'Export selected (2)' })).toBeEnabled();
    expect(within(section).getByRole('status')).toHaveTextContent('2 selected');

    let exportedBlob: Blob | null = null;
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: vi.fn((blob: Blob) => { exportedBlob = blob; return 'blob:selected-export'; }) });
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() });
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    await user.click(screen.getByRole('button', { name: 'Export selected (2)' }));
    if (!exportedBlob) throw new Error('Expected an exported Blob.');
    const payload = JSON.parse(await blobText(exportedBlob));
    expect(payload.schema_version).toBe(3);
    expect(payload.kind).toBe('candidate');
    expect(payload.filters.query).toBe('beta.example');
    expect(payload.records.map((row: CandidateRecord) => row.host)).toEqual(['alpha.example', 'zeta.example']);
    click.mockRestore();
    delete (URL as unknown as Record<string, unknown>).createObjectURL;
    delete (URL as unknown as Record<string, unknown>).revokeObjectURL;
  });

  it('exports byte-identical canonical rows after switching from Chinese to English', async () => {
    const user = userEvent.setup();
    render(<TooltipProvider><EnglishSwitch /><RecordLedger data={fixture()} /></TooltipProvider>, 'zh-CN');
    await user.type(screen.getByRole('searchbox', { name: '搜索记录' }), 'example');
    await user.click(screen.getByRole('checkbox', { name: '选择 alpha.example' }));

    const blobs: Blob[] = [];
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: vi.fn((blob: Blob) => { blobs.push(blob); return `blob:export-${blobs.length}`; }) });
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() });
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    try {
      vi.setSystemTime(new Date('2026-12-25T12:00:00Z'));
      await user.click(screen.getByRole('button', { name: '导出筛选结果（3）' }));
      await user.click(screen.getByRole('button', { name: 'English' }));
      expect(screen.getByRole('searchbox', { name: 'Search records' })).toHaveValue('example');
      expect(screen.getByRole('checkbox', { name: 'Select alpha.example' })).toBeChecked();
      await user.click(screen.getByRole('button', { name: 'Export filtered (3)' }));
      expect(blobs).toHaveLength(2);
      expect(await blobText(blobs[0])).toBe(await blobText(blobs[1]));
    } finally {
      vi.useRealTimers();
      click.mockRestore();
      delete (URL as unknown as Record<string, unknown>).createObjectURL;
      delete (URL as unknown as Record<string, unknown>).revokeObjectURL;
    }
  });
});

describe('measured ledger', () => {
  it('sorts by score, searches targets, filters status and exposes an empty state', async () => {
    const user = userEvent.setup();
    const { section } = renderLedger();
    await user.click(screen.getByRole('radio', { name: 'Measured records, 5' }));
    expect(within(section).getAllByRole('heading', { level: 3 }).map((item) => item.textContent)).toEqual(['yesaas.com', 'aitoolscapital.com', 'aisotools.com', 'aibrew.io', 'agman.app']);
    await user.type(screen.getByRole('searchbox', { name: 'Search records' }), 'wuma.dev');
    expect(within(section).getByRole('status')).toHaveTextContent('Showing 5 of 5 measured records');
    await selectOption(user, 'Filter records by status', 'Live (1)');
    expect(screen.getByRole('heading', { name: 'yesaas.com' })).toBeInTheDocument();
    await selectOption(user, 'Filter records by category', 'Directory');
    expect(screen.getByText('No records match this combination.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Clear filters' }));
    await user.clear(screen.getByRole('searchbox', { name: 'Search records' }));
    await selectOption(user, 'Sort records', 'Host: A to Z');
    expect(within(section).getAllByRole('heading', { level: 3 }).map((item) => item.textContent)).toEqual(['agman.app', 'aibrew.io', 'aisotools.com', 'aitoolscapital.com', 'yesaas.com']);
  });

  it('opens an accessible prompt dialog, generates bounded content and closes with Escape', async () => {
    const user = userEvent.setup();
    renderLedger();
    const trigger = screen.getByRole('button', { name: 'Prepare agent prompt for alpha.example' });
    await user.click(trigger);
    const dialog = screen.getByRole('dialog', { name: 'Prepare agent prompt' });
    expect(dialog).toBeInTheDocument();
    await user.type(screen.getByLabelText('Target URL'), 'https://wuma.dev/path');
    await user.type(screen.getByLabelText('Display name'), 'Wuma');
    await user.type(screen.getByLabelText('Description'), 'Independent developer notes.');
    await user.click(screen.getByRole('button', { name: 'Generate one-host prompt' }));
    const output = screen.getByLabelText('Prepared prompt') as HTMLTextAreaElement;
    expect(output.value).toContain('Host: alpha.example');
    expect(output.value).toContain('https://backlink.wencai.app/flows/alpha.example.json');
    expect(output.value).toContain('At most 3 submissions per operator target per day');
    expect(output.value).not.toContain('AI tools for builders');
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });
});
