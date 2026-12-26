import { useEffect, useMemo, useRef, useState } from 'react';
import { Bot, ChevronDown, Database, Download, RotateCcw, Search } from 'lucide-react';
import { AgentPromptDialog, type PromptSelection } from '@/components/agent-prompt-dialog';
import { ExternalLink } from '@/components/external-link';
import { ScoreMeter } from '@/components/score-meter';
import { StatusBadge } from '@/components/status-badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group';
import { publicFlowUrl } from '@/lib/agent-prompt';
import { useI18n } from '@/i18n/locale';
import { formatDate, formatLabel, formatNumber } from '@/lib/format';
import {
  DEFAULT_LEDGER_FILTERS,
  downloadLedgerExport,
  filterCandidateRecords,
  filterMeasuredRecords,
  sortLedgerRecords,
  uniqueFilterValues,
  type LedgerFilters,
  type LedgerKind,
  type LedgerRecord,
  type LedgerSort,
} from '@/lib/ledger';
import type { CandidateRecord, MeasuredRecord, RadarSnapshot } from '@/lib/types';
import { cn } from '@/lib/utils';

const PAGE_SIZE = 40;

function rowKey(kind: LedgerKind, record: LedgerRecord) {
  return kind === 'measured' ? `measured:${record.host}:${(record as MeasuredRecord).target_site}` : `candidate:${record.host}`;
}

function Fact({ label, children, className }: { label: string; children: React.ReactNode; className?: string }) {
  return <div className={cn('min-w-0', className)}><dt className="micro-label">{label}</dt><dd className="mt-1 break-words text-xs font-medium leading-5 text-foreground">{children}</dd></div>;
}

function Monogram({ host }: { host: string }) {
  const letters = host.split('.')[0].replace(/[^a-z0-9]/gi, '').slice(0, 2).toUpperCase() || '--';
  return <span aria-hidden="true" className="flex size-9 shrink-0 items-center justify-center rounded-[9px] border border-primary/10 bg-accent font-mono text-[11px] font-semibold text-primary">{letters}</span>;
}

function AiBadge({ value }: { value: string }) {
  return value === 'yes' ? <span className="rounded-md bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary">AI</span> : null;
}

function SelectionCheckbox({ label, checked, indeterminate = false, onChange, className }: { label: string; checked: boolean; indeterminate?: boolean; onChange: (checked: boolean) => void; className?: string }) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = indeterminate;
  }, [indeterminate]);
  return (
    <label className={cn("inline-flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-md transition-colors hover:bg-soft focus-within:ring-2 focus-within:ring-ring", className)}>
      <input ref={ref} type="checkbox" className="size-4 accent-primary" aria-label={label} checked={checked} onChange={(event) => onChange(event.target.checked)} />
    </label>
  );
}

function PrepareButton({ host, onPrepare }: { host: string; onPrepare: () => void }) {
  const { t } = useI18n();
  return <Button type="button" variant="outline" size="sm" className="rounded-md px-3 text-xs" onClick={onPrepare} aria-label={t('ledger.prepareHost', { host })}><Bot aria-hidden="true" /><span>{t('ledger.agentPrompt')}</span></Button>;
}

function FlowLink({ value }: { value: string }) {
  const { t } = useI18n();
  const url = publicFlowUrl(value);
  return url ? <ExternalLink url={url}>{t('ledger.measuredFlow')}</ExternalLink> : <span className="flex min-h-11 items-center text-xs text-muted-foreground">{t('ledger.noMeasuredFlow')}</span>;
}

function CandidatePriority({ record, maxScore }: { record: CandidateRecord; maxScore: number }) {
  const { t } = useI18n();
  const priority = record.submission_priority;
  return (
    <div className="flex items-end justify-between gap-3">
      <div>
        <p className="micro-label">{t('ledger.candidatePriority')}</p>
        <p className="mt-1 font-mono leading-none"><strong className="text-2xl font-medium tabular-nums text-primary">{priority.score}</strong><span className="text-xs text-muted-foreground">/{maxScore}</span></p>
      </div>
      <div className="text-right">
        <span className="rounded-full border border-primary/15 px-2 py-1 text-[10px] font-medium text-primary">{t('ledger.unmeasured')}</span>
        <p className="mt-2 text-[11px] text-muted-foreground">{t('ledger.probeCoverage', { observed: priority.observed, total: priority.total })}</p>
      </div>
    </div>
  );
}

function MeasuredRow({ record, selected, onSelect, onPrepare, maxScore, threshold }: {
  record: MeasuredRecord;
  selected: boolean;
  onSelect: (checked: boolean) => void;
  onPrepare: () => void;
  maxScore: number;
  threshold: number;
}) {
  const [open, setOpen] = useState(false);
  const { locale, t } = useI18n();
  return (
    <Card className="record-card h-full overflow-hidden rounded-[12px]">
      <Collapsible open={open} onOpenChange={setOpen}>
        <div className="relative p-5">
          <SelectionCheckbox label={t('ledger.selectHost', { host: record.host })} checked={selected} onChange={onSelect} className="absolute right-2 top-2" />
          <div className="flex min-w-0 items-start gap-3 pr-10">
            <Monogram host={record.host} />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2"><h3 className="break-words text-[15px] font-semibold leading-6 [overflow-wrap:anywhere]">{record.host}</h3><AiBadge value={record.ai_related} /></div>
              <p className="mt-1 line-clamp-2 min-h-8 text-[11px] leading-4 text-muted-foreground">{formatLabel(record.category, locale)} · {t('ledger.target', { target: record.target_site || t('ledger.notRecorded') })}</p>
            </div>
          </div>
          <p className="mt-3 font-mono text-[10px] uppercase tracking-wide text-muted-foreground">{t('ledger.verified', { date: formatDate(record.verified_date, locale) })}</p>
          <div className="mt-4 flex items-center gap-4 border-y border-border py-4">
            <ScoreMeter score={record.score} maxScore={maxScore} threshold={threshold} host={record.host} />
            <dl className="grid min-w-0 flex-1 grid-cols-2 gap-x-3 gap-y-3">
              <Fact label={t('ledger.status')}><StatusBadge status={record.status} /></Fact>
              <Fact label="AI">{record.ai_related === 'yes' ? t('common.yes') : record.ai_related === 'no' ? t('common.no') : formatLabel(record.ai_related, locale)}</Fact>
              <Fact label={t('ledger.fee')}>{formatLabel(record.fee, locale)}</Fact>
              <Fact label={t('ledger.login')}>{formatLabel(record.login, locale)}</Fact>
            </dl>
          </div>
          <div className="mt-4 flex items-center justify-between gap-2">
            <CollapsibleTrigger asChild>
              <Button type="button" variant="ghost" size="sm" className="rounded-md px-2.5 text-xs" aria-label={t(open ? 'ledger.hideDetails' : 'ledger.showDetails', { host: record.host })}>
                {t(open ? 'ledger.hide' : 'ledger.show')}<ChevronDown aria-hidden="true" className={cn('transition-transform duration-150', open && 'rotate-180')} />
              </Button>
            </CollapsibleTrigger>
            <PrepareButton host={record.host} onPrepare={onPrepare} />
          </div>
        </div>
        <CollapsibleContent className="collapsible-content">
          <div className="border-t border-primary/10 bg-soft p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-primary/10 pb-3"><div><p className="micro-label text-primary">{t('ledger.measuredEvidence')}</p><p className="mt-1 text-xs text-muted-foreground">{t('ledger.evidenceNote')}</p></div><span className="font-mono text-xs text-muted-foreground">{formatDate(record.verified_date, locale)}</span></div>
            <div className="mt-4 grid gap-6">
              <div>
                <p className="micro-label">{t('ledger.fieldNotes')}</p>
                <p className="mt-2 whitespace-pre-line break-words text-sm leading-6 text-foreground/85">{record.notes || t('ledger.noNotes')}</p>
                <div className="mt-3 flex flex-wrap gap-x-5">
                  {record.submit_url ? <ExternalLink url={record.submit_url}>{t('ledger.submissionPage')}</ExternalLink> : <span className="text-xs text-muted-foreground">{t('ledger.noSubmissionUrl')}</span>}
                  {record.evidence_url ? <ExternalLink url={record.evidence_url}>{t('ledger.openEvidence')}</ExternalLink> : <span className="flex min-h-11 items-center text-xs text-muted-foreground">{t('ledger.noEvidence')}</span>}
                  <FlowLink value={record.flow_url} />
                </div>
              </div>
              <dl className="grid grid-cols-2 gap-5 border-t border-primary/10 pt-4">
                <Fact label={t('ledger.submissionTarget')}>{record.target_site || t('ledger.notRecorded')}</Fact>
                <Fact label={t('ledger.aiRelevance')}>{record.ai_related === 'yes' ? t('ledger.aiToolsRelated') : record.ai_related === 'no' ? t('ledger.notAiSpecific') : formatLabel(record.ai_related, locale)}</Fact>
                <Fact label={t('ledger.measuredStatus')}>{formatLabel(record.status, locale)}</Fact>
                <Fact label={t('ledger.linkAttribute')}>{record.rel ? formatLabel(record.rel, locale) : t('ledger.unverifiedLink')}</Fact>
              </dl>
            </div>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </Card>
  );
}

function CandidateRow({ record, selected, onSelect, onPrepare, maxScore }: {
  record: CandidateRecord;
  selected: boolean;
  onSelect: (checked: boolean) => void;
  onPrepare: () => void;
  maxScore: number;
}) {
  const [open, setOpen] = useState(false);
  const { locale, t } = useI18n();
  return (
    <Card className="record-card h-full overflow-hidden rounded-[12px]">
      <Collapsible open={open} onOpenChange={setOpen}>
        <div className="relative p-5">
          <SelectionCheckbox label={t('ledger.selectHost', { host: record.host })} checked={selected} onChange={onSelect} className="absolute right-2 top-2" />
          <div className="flex min-w-0 items-start gap-3 pr-10">
            <Monogram host={record.host} />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2"><h3 className="break-words text-[15px] font-semibold leading-6 [overflow-wrap:anywhere]">{record.host}</h3><AiBadge value={record.ai_signal} /></div>
              <p className="mt-1 line-clamp-2 min-h-8 text-[11px] leading-4 text-muted-foreground">{record.probe_title || t('ledger.noProbeTitle')}</p>
            </div>
          </div>
          <p className="mt-3 font-mono text-[10px] uppercase tracking-wide text-muted-foreground">HTTP {record.probe_http || t('ledger.httpUnrecorded')} · {formatDate(record.probed_date, locale)}</p>
          <div className="mt-4 border-y border-border py-4">
            <CandidatePriority record={record} maxScore={maxScore} />
            <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Fact label={t('ledger.aiSignal')}>{record.ai_signal === 'yes' ? t('common.yes') : record.ai_signal === 'no' ? t('ledger.aiNotDetected') : t('common.unknown')}</Fact>
              <Fact label={t('ledger.inferredCategory')}>{record.probe_category ? formatLabel(record.probe_category, locale) : t('ledger.categoryUnknown')}</Fact>
              <Fact label={t('ledger.fee')}>{record.probe_fee ? formatLabel(record.probe_fee, locale) : t('ledger.pendingSignal')}</Fact>
              <Fact label={t('ledger.login')}>{record.probe_login ? formatLabel(record.probe_login, locale) : t('ledger.pendingSignal')}</Fact>
            </dl>
          </div>
          <div className="mt-4 flex items-center justify-between gap-2">
            <CollapsibleTrigger asChild>
              <Button type="button" variant="ghost" size="sm" className="rounded-md px-2.5 text-xs" aria-label={t(open ? 'ledger.hideDetails' : 'ledger.showDetails', { host: record.host })}>
                {t(open ? 'ledger.hide' : 'ledger.show')}<ChevronDown aria-hidden="true" className={cn('transition-transform duration-150', open && 'rotate-180')} />
              </Button>
            </CollapsibleTrigger>
            <PrepareButton host={record.host} onPrepare={onPrepare} />
          </div>
        </div>
        <CollapsibleContent className="collapsible-content">
          <div className="border-t border-primary/10 bg-soft p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-primary/10 pb-3"><div><p className="micro-label text-primary">{t('ledger.candidateReport')}</p><p className="mt-1 text-xs text-muted-foreground">{t('ledger.candidateEvidence')}</p></div><span className="rounded-full border border-primary/15 px-2 py-1 font-mono text-[10px] font-medium text-primary">{record.submission_priority.score}/{maxScore}</span></div>
            <dl className="mt-4 grid grid-cols-2 gap-5">
              <Fact label={t('ledger.added')}>{formatDate(record.added_date, locale)}</Fact>
              <Fact label={t('ledger.probed')}>{formatDate(record.probed_date, locale)}</Fact>
              <Fact label={t('ledger.probeStatus')}>{formatLabel(record.probe_status, locale)}</Fact>
              <Fact label={t('ledger.inferredCategory')}>{record.probe_category ? formatLabel(record.probe_category, locale) : t('ledger.categoryUnknown')}</Fact>
              <Fact label={t('ledger.homepageHttp')}>{record.probe_http || t('ledger.httpUnrecorded')}</Fact>
              <Fact label={t('ledger.entryHttp')}>{record.submit_http || t('ledger.httpUnrecorded')}</Fact>
              <Fact label={t('ledger.staticForm')}>{record.submit_form === 'yes' ? t('ledger.formDetected') : record.submit_form === 'no' ? t('ledger.formNotDetected') : t('ledger.pendingSignal')}</Fact>
              <Fact label={t('ledger.pageLanguage')}>{record.submit_lang || t('ledger.pendingSignal')}</Fact>
              <Fact label={t('ledger.feeSignal')}>{record.probe_fee ? formatLabel(record.probe_fee, locale) : t('ledger.pendingSignal')}</Fact>
              <Fact label={t('ledger.loginSignal')}>{record.probe_login ? formatLabel(record.probe_login, locale) : t('ledger.pendingSignal')}</Fact>
            </dl>
            <div className="mt-5 grid gap-3 rounded-[8px] bg-background/75 p-3">
              <div><p className="micro-label">{t('ledger.probeTitle')}</p><p className="mt-1.5 break-words text-xs leading-5 text-muted-foreground">{record.probe_title || t('ledger.noTitle')}</p></div>
              <div><p className="micro-label">{t('ledger.submitTitle')}</p><p className="mt-1.5 break-words text-xs leading-5 text-muted-foreground">{record.submit_title || t('ledger.pendingSignal')}</p></div>
            </div>
            <div className="flex flex-wrap gap-x-5">
              {record.submit_probe ? <ExternalLink url={record.submit_probe}>{t('ledger.suspectedEntry')}</ExternalLink> : <span className="text-xs text-muted-foreground">{t('ledger.noEntry')}</span>}
              <FlowLink value={record.flow_url} />
            </div>
            <p className="max-w-2xl text-xs leading-5 text-muted-foreground">{t('ledger.candidateDisclaimer')}</p>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </Card>
  );
}

export function RecordLedger({ data }: { data: RadarSnapshot }) {
  const { locale, t } = useI18n();
  const [kind, setKind] = useState<LedgerKind>('candidate');
  const [filters, setFilters] = useState<LedgerFilters>({ ...DEFAULT_LEDGER_FILTERS });
  const [sort, setSort] = useState<LedgerSort>('priority-desc');
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const [selectedKeys, setSelectedKeys] = useState<Set<string>>(new Set());
  const [promptSelection, setPromptSelection] = useState<PromptSelection | null>(null);
  const promptTrigger = useRef<HTMLElement | null>(null);
  const records: LedgerRecord[] = kind === 'measured' ? data.records : data.candidate_records;
  const defaultSort: LedgerSort = kind === 'measured' ? 'score-desc' : 'priority-desc';

  const filtered = useMemo(() => {
    const matching = kind === 'measured'
      ? filterMeasuredRecords(data.records, filters)
      : filterCandidateRecords(data.candidate_records, filters);
    return sortLedgerRecords(matching as LedgerRecord[], kind, sort);
  }, [data.records, data.candidate_records, filters, kind, sort]);
  const visible = filtered.slice(0, visibleCount);
  const selected = sortLedgerRecords(records.filter((record) => selectedKeys.has(rowKey(kind, record))), kind, sort);
  const filteredSelectedCount = filtered.reduce((count, record) => count + Number(selectedKeys.has(rowKey(kind, record))), 0);
  const allSelected = filtered.length > 0 && filteredSelectedCount === filtered.length;

  const updateFilter = (field: keyof LedgerFilters, value: string) => {
    setFilters((current) => ({ ...current, [field]: value }));
    setVisibleCount(PAGE_SIZE);
  };
  const changeKind = (value: string) => {
    if (!value) return;
    const next = value as LedgerKind;
    setKind(next);
    setFilters({ ...DEFAULT_LEDGER_FILTERS });
    setSort(next === 'measured' ? 'score-desc' : 'priority-desc');
    setVisibleCount(PAGE_SIZE);
    setSelectedKeys(new Set());
  };
  const reset = () => {
    setFilters({ ...DEFAULT_LEDGER_FILTERS });
    setSort(defaultSort);
    setVisibleCount(PAGE_SIZE);
  };
  const isFiltered = Object.entries(filters).some(([key, value]) => value !== DEFAULT_LEDGER_FILTERS[key as keyof LedgerFilters]) || sort !== defaultSort;
  const selectAll = (checked: boolean) => {
    setSelectedKeys((current) => {
      const next = new Set(current);
      for (const record of filtered) {
        const key = rowKey(kind, record);
        if (checked) next.add(key); else next.delete(key);
      }
      return next;
    });
  };
  const exportRows = (rows: LedgerRecord[]) => downloadLedgerExport({ kind, records: rows, filters, exportedAt: new Date() });
  const kindName = t(kind === 'measured' ? 'ledger.measuredKind' : 'ledger.eligibleKind');
  const filterOptions = (field: 'category' | 'fee' | 'login') => uniqueFilterValues(records, field).map((value) => value || 'unknown');

  return (
    <section id="records" className="workspace scroll-mt-20 pb-12 pt-6 sm:pb-16 sm:pt-8">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-2xl">
          <p className="flex items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.18em] text-muted-foreground"><span className="font-mono text-xs text-primary">/01</span>{t('ledger.eyebrow')}</p>
          <h2 className="mt-4 text-balance text-3xl font-medium leading-[1.08] tracking-[-0.04em] text-foreground sm:text-[32px]">{t('ledger.title')}</h2>
          <p className="mt-4 text-pretty text-[15px] leading-7 text-muted-foreground">{t('ledger.intro')}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 lg:justify-end">
          <ToggleGroup type="single" value={kind} onValueChange={changeKind} aria-label={t('ledger.chooseKind')} className="max-w-full flex-wrap gap-1 rounded-lg bg-muted p-1">
            <ToggleGroupItem value="candidate" className="gap-2 rounded-md px-3 text-xs data-[state=on]:bg-lime data-[state=on]:text-forest" aria-label={t('ledger.candidatesAria', { count: data.candidate_records.length })}>{t('ledger.candidates')} <span className="font-mono text-[11px] tabular-nums opacity-80">{formatNumber(data.candidate_records.length, locale)}</span></ToggleGroupItem>
            <ToggleGroupItem value="measured" className="gap-2 rounded-md px-3 text-xs data-[state=on]:bg-lime data-[state=on]:text-forest" aria-label={t('ledger.measuredAria', { count: data.records.length })}>{t('ledger.measured')} <span className="font-mono text-[11px] tabular-nums opacity-80">{data.records.length}</span></ToggleGroupItem>
          </ToggleGroup>
          <Button asChild variant="ghost" size="sm" className="rounded-md text-xs"><a href="/backlinks.json" download="backlinks.json"><Database aria-hidden="true" />{t('ledger.fullSnapshot')}</a></Button>
        </div>
      </div>

      <div className="mt-6 rounded-[12px] border border-border bg-card p-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {([
            ['category', 'ledger.categories', 'ledger.filterCategory', 'ledger.allCategories'],
            ['fee', 'ledger.pricing', 'ledger.filterFee', 'ledger.allPricing'],
            ['login', 'ledger.login', 'ledger.filterLogin', 'ledger.allLogin'],
          ] as const).map(([field, labelKey, ariaKey, allKey]) => (
            <div key={field} className="min-w-0">
              <label htmlFor={`${field}-filter`} className="micro-label mb-1.5 block">{t(labelKey)}</label>
              <Select value={filters[field]} onValueChange={(value) => updateFilter(field, value)}>
                <SelectTrigger id={`${field}-filter`} aria-label={t(ariaKey)} className="w-full rounded-md bg-background text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">{t(allKey)}</SelectItem>
                  {filterOptions(field).map((value) => <SelectItem key={value} value={value}>{value === 'unknown' ? t(kind === 'candidate' && field === 'category' ? 'ledger.categoryUnknown' : 'ledger.unspecified') : formatLabel(value, locale)}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          ))}
          <div className="min-w-0">
            <label htmlFor="ai-filter" className="micro-label mb-1.5 block">{t('ledger.aiSignal')}</label>
            <Select value={filters.ai} onValueChange={(value) => updateFilter('ai', value)}>
              <SelectTrigger id="ai-filter" aria-label={t('ledger.filterAi')} className="w-full rounded-md bg-background text-xs"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="all">{t('ledger.allAi')}</SelectItem><SelectItem value="yes">{t('ledger.aiRelated')}</SelectItem><SelectItem value="no">{t('ledger.notAiRelated')}</SelectItem></SelectContent>
            </Select>
          </div>
        </div>
        <div className="mt-4 flex flex-col gap-3 border-t border-border pt-4 md:flex-row md:items-end">
          <div className="min-w-0 flex-1">
            <label htmlFor="record-search" className="micro-label mb-1.5 block">{t('ledger.searchLabel')}</label>
            <div className="relative"><Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" /><Input id="record-search" type="search" aria-label={t('ledger.searchAria')} placeholder={t(kind === 'measured' ? 'ledger.searchMeasured' : 'ledger.searchCandidate')} value={filters.query} onChange={(event) => updateFilter('query', event.target.value)} className="rounded-md bg-background pl-9 text-xs" /></div>
          </div>
          <div className="min-w-0 md:w-48">
            <label htmlFor="sort-records" className="micro-label mb-1.5 block">{t('ledger.sortBy')}</label>
            <Select value={sort} onValueChange={(value) => { setSort(value as LedgerSort); setVisibleCount(PAGE_SIZE); }}>
              <SelectTrigger id="sort-records" aria-label={t('ledger.sortAria')} className="w-full rounded-md bg-background text-xs"><SelectValue /></SelectTrigger>
              <SelectContent>
                {kind === 'measured' ? <SelectItem value="score-desc">{t('ledger.scoreHighLow')}</SelectItem> : <SelectItem value="priority-desc">{t('ledger.priorityHighLow')}</SelectItem>}
                <SelectItem value="host-asc">{t('ledger.hostAsc')}</SelectItem>
                <SelectItem value="date-desc">{t(kind === 'measured' ? 'ledger.verifiedNewest' : 'ledger.probeNewest')}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          {kind === 'measured' ? (
            <div className="min-w-0 md:w-44">
              <label htmlFor="status-filter" className="micro-label mb-1.5 block">{t('ledger.measuredStatus')}</label>
              <Select value={filters.status} onValueChange={(value) => updateFilter('status', value)}>
                <SelectTrigger id="status-filter" aria-label={t('ledger.filterStatus')} className="w-full rounded-md bg-background text-xs"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="all">{t('ledger.allStatuses')}</SelectItem><SelectItem value="live">{t('ledger.liveCount', { count: data.summary.live })}</SelectItem><SelectItem value="submitted">{t('ledger.submittedCount', { count: data.summary.submitted })}</SelectItem><SelectItem value="dead">{t('ledger.deadCount', { count: data.summary.dead })}</SelectItem></SelectContent>
              </Select>
            </div>
          ) : null}
          <Button type="button" variant="ghost" onClick={reset} disabled={!isFiltered} aria-label={t('ledger.resetAria')} className="h-11 self-end rounded-md px-3 text-xs md:shrink-0"><RotateCcw aria-hidden="true" />{t('ledger.reset')}</Button>
        </div>
      </div>

      <div className="my-5 flex flex-col gap-2 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex min-w-0 items-center gap-1">
          <SelectionCheckbox label={t('ledger.selectAll', { count: filtered.length, kind: kindName })} checked={allSelected} indeterminate={filteredSelectedCount > 0 && !allSelected} onChange={selectAll} />
          <p className="text-[11px] leading-5 text-muted-foreground" role="status" aria-live="polite">{t('ledger.showing', { visible: visible.length, filtered: filtered.length, kind: kindName })}{filtered.length !== records.length ? t('ledger.totalSuffix', { count: records.length }) : ''}{selected.length ? t('ledger.selectedSuffix', { count: selected.length }) : ''}</p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Button type="button" variant="outline" size="sm" className="rounded-md px-3 text-xs" onClick={() => exportRows(filtered)} disabled={filtered.length === 0}><Download aria-hidden="true" />{t('ledger.exportFiltered', { count: filtered.length })}</Button>
          <Button type="button" variant="outline" size="sm" className="rounded-md px-3 text-xs" onClick={() => exportRows(selected)} disabled={selected.length === 0}><Download aria-hidden="true" />{t('ledger.exportSelected', { suffix: selected.length ? t('ledger.selectedCountSuffix', { count: selected.length }) : '' })}</Button>
        </div>
      </div>

      {visible.length > 0 ? (
        <ol className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{visible.map((record) => {
          const key = rowKey(kind, record);
          const shared = { selected: selectedKeys.has(key), onSelect: (checked: boolean) => setSelectedKeys((current) => { const next = new Set(current); if (checked) next.add(key); else next.delete(key); return next; }), onPrepare: () => { promptTrigger.current = document.activeElement instanceof HTMLElement ? document.activeElement : null; setPromptSelection({ kind, record }); } };
          return <li key={key}>{kind === 'measured' ? <MeasuredRow record={record as MeasuredRecord} {...shared} maxScore={data.max_score} threshold={data.tier_threshold} /> : <CandidateRow record={record as CandidateRecord} {...shared} maxScore={data.candidate_max_score} />}</li>;
        })}</ol>
      ) : (
        <div className="rounded-[12px] border border-dashed border-border bg-card px-6 py-12 text-center">
          <Search aria-hidden="true" className="mx-auto size-5 text-muted-foreground" />
          <p className="mt-3 text-lg font-medium">{t('ledger.emptyTitle')}</p>
          <p className="mt-2 text-sm text-muted-foreground">{t('ledger.emptyBody')}</p>
          <Button type="button" variant="outline" onClick={reset} className="mt-5">{t('ledger.clearFilters')}</Button>
        </div>
      )}
      {visible.length < filtered.length ? <div className="mt-5 text-center"><Button type="button" variant="outline" onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}>{t('ledger.loadMore', { count: Math.min(PAGE_SIZE, filtered.length - visible.length), remaining: filtered.length - visible.length })}</Button></div> : null}
      <AgentPromptDialog selection={promptSelection} onClose={() => setPromptSelection(null)} returnFocus={promptTrigger.current} />
    </section>
  );
}
