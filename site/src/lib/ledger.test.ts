import { describe, expect, it, vi } from 'vitest';
import rawSnapshot from '../../data/radar.json';
import type { CandidateRecord, MeasuredRecord, RadarSnapshot } from './types';
import {
  DEFAULT_LEDGER_FILTERS,
  buildLedgerExport,
  createLedgerExportBlob,
  downloadLedgerExport,
  filterCandidateRecords,
  filterMeasuredRecords,
  ledgerExportFilename,
  sortLedgerRecords,
} from './ledger';

const data = rawSnapshot as RadarSnapshot;

function blobText(blob: Blob) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsText(blob);
  });
}

describe('ledger filtering and sorting', () => {
  it('searches candidate host, title and category and combines attributes', () => {
    const records: CandidateRecord[] = [
      { ...data.candidate_records[0], host: 'alpha.example', probe_category: 'launch', probe_title: 'AI Launch List', submit_title: 'Submit your launch', ai_signal: 'yes' },
      { ...data.candidate_records[1], host: 'beta.example', probe_category: 'directory', probe_title: 'General List', ai_signal: 'no' },
    ];
    expect(filterCandidateRecords(records, { ...DEFAULT_LEDGER_FILTERS, query: 'launch list', ai: 'yes' }).map((row) => row.host)).toEqual(['alpha.example']);
    expect(filterCandidateRecords(records, { ...DEFAULT_LEDGER_FILTERS, query: 'submit your launch' }).map((row) => row.host)).toEqual(['alpha.example']);
    expect(filterCandidateRecords(records, { ...DEFAULT_LEDGER_FILTERS, query: 'directory' }).map((row) => row.host)).toEqual(['beta.example']);
  });

  it('searches measured targets and keeps score ordering stable with host tiebreaks', () => {
    expect(filterMeasuredRecords(data.records, { ...DEFAULT_LEDGER_FILTERS, query: 'WUMA.DEV' })).toHaveLength(5);
    expect(sortLedgerRecords(data.records, 'measured', 'score-desc').map((row) => row.score)).toEqual([78, 63, 58, 55, 33]);
    const a = { ...data.records[0], host: 'same.example', score: 50 } as MeasuredRecord;
    const b = { ...data.records[1], host: 'same.example', score: 50 } as MeasuredRecord;
    expect(sortLedgerRecords([a, b], 'measured', 'score-desc')).toEqual([a, b]);
  });

  it('sorts candidates by priority, coverage, host or probe date without mutating input', () => {
    const records = [
      { ...data.candidate_records[0], host: 'z.example', probed_date: '2026-01-01', submission_priority: { score: 30, observed: 2, total: 5 } },
      { ...data.candidate_records[1], host: 'a.example', probed_date: '2026-01-02', submission_priority: { score: 30, observed: 4, total: 5 } },
      { ...data.candidate_records[2], host: 'm.example', probed_date: '2026-01-03', submission_priority: { score: 55, observed: 5, total: 5 } },
    ];
    expect(sortLedgerRecords(records, 'candidate', 'priority-desc').map((row) => row.host)).toEqual(['m.example', 'a.example', 'z.example']);
    expect(sortLedgerRecords(records, 'candidate', 'host-asc').map((row) => row.host)).toEqual(['a.example', 'm.example', 'z.example']);
    expect(sortLedgerRecords(records, 'candidate', 'date-desc').map((row) => row.host)).toEqual(['m.example', 'a.example', 'z.example']);
    expect(records.map((row) => row.host)).toEqual(['z.example', 'a.example', 'm.example']);
  });
});

describe('ledger exports', () => {
  it('includes the exact supplied rows, kind, filters and export timestamp', async () => {
    const exportedAt = new Date('2026-12-25T10:20:30.000Z');
    const filters = { ...DEFAULT_LEDGER_FILTERS, query: 'ai', ai: 'yes' };
    const records = [data.candidate_records[0]];
    const result = buildLedgerExport({ kind: 'candidate', records, filters, exportedAt });
    expect(result).toEqual({ schema_version: 3, kind: 'candidate', filters, exported_at: '2026-12-25T10:20:30.000Z', count: 1, records });
    expect(result.filters).not.toBe(filters);
    const blob = createLedgerExportBlob({ kind: 'candidate', records, filters, exportedAt });
    expect(blob.type).toBe('application/json;charset=utf-8');
    expect(JSON.parse(await blobText(blob))).toEqual(result);
    expect(ledgerExportFilename('candidate', exportedAt)).toBe('backlink-radar-candidate-2026-12-25.json');
    expect(result.records[0]).not.toHaveProperty('score');
    expect(result.records[0]).toHaveProperty('submission_priority');
  });

  it('uses a dated download filename and revokes the object URL', () => {
    const create = vi.fn(() => 'blob:test-export');
    const revoke = vi.fn();
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: create });
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: revoke });
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    downloadLedgerExport({ kind: 'measured', records: data.records.slice(0, 1), filters: DEFAULT_LEDGER_FILTERS, exportedAt: new Date('2026-12-25T10:20:30.000Z') });
    expect(click).toHaveBeenCalledOnce();
    expect(create).toHaveBeenCalledOnce();
    expect(revoke).toHaveBeenCalledWith('blob:test-export');
    expect(document.querySelector('a[download]')).toBeNull();
    click.mockRestore();
    delete (URL as unknown as Record<string, unknown>).createObjectURL;
    delete (URL as unknown as Record<string, unknown>).revokeObjectURL;
  });
});
