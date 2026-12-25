import type { CandidateRecord, MeasuredRecord } from '@/lib/types';

export type LedgerKind = 'measured' | 'candidate';
export type LedgerRecord = MeasuredRecord | CandidateRecord;
export type LedgerFilters = {
  query: string;
  category: string;
  fee: string;
  login: string;
  ai: string;
  status: string;
};

export const DEFAULT_LEDGER_FILTERS: LedgerFilters = {
  query: '',
  category: 'all',
  fee: 'all',
  login: 'all',
  ai: 'all',
  status: 'all',
};

export type LedgerSort = 'score-desc' | 'priority-desc' | 'host-asc' | 'date-desc';

function text(value: unknown) {
  return String(value ?? '').trim().toLocaleLowerCase();
}

function matchesChoice(value: string, choice: string) {
  return choice === 'all' || value === choice || (choice === 'unknown' && !value);
}

function matchesQuery(values: unknown[], query: string) {
  const needle = text(query);
  return !needle || values.some((value) => text(value).includes(needle));
}

function matchesAi(value: string, filter: string) {
  return filter === 'all' || (filter === 'unknown' ? !value : value === filter);
}

export function filterMeasuredRecords(records: MeasuredRecord[], filters: LedgerFilters) {
  return records.filter((record) =>
    matchesQuery([record.host, record.target_site, record.category], filters.query)
    && matchesChoice(record.category, filters.category)
    && matchesChoice(record.fee, filters.fee)
    && matchesChoice(record.login, filters.login)
    && matchesAi(record.ai_related, filters.ai)
    && (filters.status === 'all' || record.status === filters.status),
  );
}

export function filterCandidateRecords(records: CandidateRecord[], filters: LedgerFilters) {
  return records.filter((record) =>
    matchesQuery([record.host, record.probe_title, record.submit_title, record.probe_category], filters.query)
    && matchesChoice(record.probe_category, filters.category)
    && matchesChoice(record.probe_fee, filters.fee)
    && matchesChoice(record.probe_login, filters.login)
    && matchesAi(record.ai_signal, filters.ai),
  );
}

export function filterLedgerRecords(kind: 'measured', records: MeasuredRecord[], filters: LedgerFilters): MeasuredRecord[];
export function filterLedgerRecords(kind: 'candidate', records: CandidateRecord[], filters: LedgerFilters): CandidateRecord[];
export function filterLedgerRecords(kind: LedgerKind, records: LedgerRecord[], filters: LedgerFilters): LedgerRecord[] {
  return kind === 'measured'
    ? filterMeasuredRecords(records as MeasuredRecord[], filters)
    : filterCandidateRecords(records as CandidateRecord[], filters);
}

function compareText(a: string, b: string) {
  return a.localeCompare(b, 'en', { sensitivity: 'base' });
}

export function sortLedgerRecords<T extends LedgerRecord>(records: T[], kind: LedgerKind, sort: LedgerSort): T[] {
  return records
    .map((record, index) => ({ record, index }))
    .sort((a, b) => {
      let difference = 0;
      if (sort === 'host-asc') {
        difference = compareText(a.record.host, b.record.host);
      } else if (sort === 'date-desc') {
        const aDate = kind === 'measured' ? (a.record as MeasuredRecord).verified_date : (a.record as CandidateRecord).probed_date;
        const bDate = kind === 'measured' ? (b.record as MeasuredRecord).verified_date : (b.record as CandidateRecord).probed_date;
        difference = compareText(bDate, aDate) || compareText(a.record.host, b.record.host);
      } else if (sort === 'priority-desc' && kind === 'candidate') {
        const aPriority = (a.record as CandidateRecord).submission_priority;
        const bPriority = (b.record as CandidateRecord).submission_priority;
        difference = bPriority.score - aPriority.score || bPriority.observed - aPriority.observed || compareText(a.record.host, b.record.host);
      } else if (kind === 'measured') {
        difference = (b.record as MeasuredRecord).score - (a.record as MeasuredRecord).score || compareText(a.record.host, b.record.host);
      } else {
        difference = compareText(a.record.host, b.record.host);
      }
      return difference || a.index - b.index;
    })
    .map(({ record }) => record);
}

export function uniqueFilterValues(records: LedgerRecord[], field: 'category' | 'fee' | 'login') {
  const values = records.map((record) => {
    if ('suggested_category' in record) {
      if (field === 'category') return record.probe_category;
      if (field === 'fee') return record.probe_fee;
      return record.probe_login;
    }
    return record[field];
  });
  return [...new Set(values)].sort(compareText);
}

export type LedgerExport = {
  schema_version: 3;
  kind: LedgerKind;
  filters: LedgerFilters;
  exported_at: string;
  count: number;
  records: LedgerRecord[];
};

export function buildLedgerExport<T extends LedgerRecord>({
  kind,
  records,
  filters,
  exportedAt = new Date(),
}: {
  kind: LedgerKind;
  records: T[];
  filters: LedgerFilters;
  exportedAt?: Date;
}): LedgerExport {
  return {
    schema_version: 3,
    kind,
    filters: { ...filters },
    exported_at: exportedAt.toISOString(),
    count: records.length,
    records: [...records],
  };
}

export function ledgerExportFilename(kind: LedgerKind, exportedAt = new Date()) {
  return `backlink-radar-${kind}-${exportedAt.toISOString().slice(0, 10)}.json`;
}

export function createLedgerExportBlob<T extends LedgerRecord>(options: Parameters<typeof buildLedgerExport<T>>[0]) {
  return new Blob([`${JSON.stringify(buildLedgerExport(options), null, 2)}\n`], { type: 'application/json;charset=utf-8' });
}

export function downloadLedgerExport<T extends LedgerRecord>(options: Parameters<typeof buildLedgerExport<T>>[0]) {
  const blob = createLedgerExportBlob(options);
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = ledgerExportFilename(options.kind, options.exportedAt);
  link.hidden = true;
  document.body.appendChild(link);
  try {
    link.click();
  } finally {
    link.remove();
    URL.revokeObjectURL(url);
  }
}
