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
  return <Button type="button" variant="outline" size="sm" className="rounded-md px-3 text-xs" onClick={onPrepare} aria-label={`Prepare agent prompt for ${host}`}><Bot aria-hidden="true" /><span>Agent prompt</span></Button>;
}

function FlowLink({ value }: { value: string }) {
  const url = publicFlowUrl(value);
  return url ? <ExternalLink url={url}>Measured flow JSON</ExternalLink> : <span className="flex min-h-11 items-center text-xs text-muted-foreground">No measured flow</span>;
}

function NoScore() {
  return <span className="inline-flex items-center gap-1.5 rounded-full border border-dashed border-primary/20 bg-background px-2.5 py-1 text-[10px] font-medium text-muted-foreground"><span>Unmeasured candidate</span><span aria-hidden="true">·</span><span>No score</span></span>;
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
  return (
    <Card className="record-card h-full overflow-hidden rounded-[12px]">
      <Collapsible open={open} onOpenChange={setOpen}>
        <div className="relative p-5">
          <SelectionCheckbox label={`Select ${record.host}`} checked={selected} onChange={onSelect} className="absolute right-2 top-2" />
          <div className="flex min-w-0 items-start gap-3 pr-10">
            <Monogram host={record.host} />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2"><h3 className="break-words text-[15px] font-semibold leading-6 [overflow-wrap:anywhere]">{record.host}</h3><AiBadge value={record.ai_related} /></div>
              <p className="mt-1 line-clamp-2 min-h-8 text-[11px] leading-4 text-muted-foreground">{formatLabel(record.category)} · Target {record.target_site || 'not recorded'}</p>
            </div>
          </div>
          <p className="mt-3 font-mono text-[10px] uppercase tracking-wide text-muted-foreground">Verified {formatDate(record.verified_date)}</p>
          <div className="mt-4 flex items-center gap-4 border-y border-border py-4">
            <ScoreMeter score={record.score} maxScore={maxScore} threshold={threshold} host={record.host} />
            <dl className="grid min-w-0 flex-1 grid-cols-2 gap-x-3 gap-y-3">
              <Fact label="Status"><StatusBadge status={record.status} /></Fact>
              <Fact label="AI">{record.ai_related === 'yes' ? 'Yes' : record.ai_related === 'no' ? 'No' : formatLabel(record.ai_related)}</Fact>
              <Fact label="Fee">{formatLabel(record.fee)}</Fact>
              <Fact label="Login">{formatLabel(record.login)}</Fact>
            </dl>
          </div>
          <div className="mt-4 flex items-center justify-between gap-2">
            <CollapsibleTrigger asChild>
              <Button type="button" variant="ghost" size="sm" className="rounded-md px-2.5 text-xs" aria-label={`${open ? 'Hide' : 'Show'} details for ${record.host}`}>
                {open ? 'Hide' : 'Show'}<ChevronDown aria-hidden="true" className={cn('transition-transform duration-150', open && 'rotate-180')} />
              </Button>
            </CollapsibleTrigger>
            <PrepareButton host={record.host} onPrepare={onPrepare} />
          </div>
        </div>
        <CollapsibleContent className="collapsible-content">
          <div className="border-t border-primary/10 bg-soft p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-primary/10 pb-3"><div><p className="micro-label text-primary">Measured evidence report</p><p className="mt-1 text-xs text-muted-foreground">Observed fields only; submission priority is not search-engine strength.</p></div><span className="font-mono text-xs text-muted-foreground">{formatDate(record.verified_date)}</span></div>
            <div className="mt-4 grid gap-6">
              <div>
                <p className="micro-label">Field notes</p>
                <p className="mt-2 whitespace-pre-line break-words text-sm leading-6 text-foreground/85">{record.notes || 'No notes recorded.'}</p>
                <div className="mt-3 flex flex-wrap gap-x-5">
                  {record.submit_url ? <ExternalLink url={record.submit_url}>Submission page</ExternalLink> : <span className="text-xs text-muted-foreground">No submission URL recorded</span>}
                  {record.evidence_url ? <ExternalLink url={record.evidence_url}>Open evidence</ExternalLink> : <span className="flex min-h-11 items-center text-xs text-muted-foreground">No evidence URL recorded</span>}
                  <FlowLink value={record.flow_url} />
                </div>
              </div>
              <dl className="grid grid-cols-2 gap-5 border-t border-primary/10 pt-4">
                <Fact label="Submission target">{record.target_site || 'Not recorded'}</Fact>
                <Fact label="AI relevance">{record.ai_related === 'yes' ? 'AI-tools related' : record.ai_related === 'no' ? 'Not AI-specific' : formatLabel(record.ai_related)}</Fact>
                <Fact label="Measured status">{formatLabel(record.status)}</Fact>
                <Fact label="Link attribute">{record.rel ? formatLabel(record.rel) : 'Unverified—not evidence of a live link'}</Fact>
              </dl>
            </div>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </Card>
  );
}

function CandidateRow({ record, selected, onSelect, onPrepare }: {
  record: CandidateRecord;
  selected: boolean;
  onSelect: (checked: boolean) => void;
  onPrepare: () => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <Card className="record-card h-full overflow-hidden rounded-[12px]">
      <Collapsible open={open} onOpenChange={setOpen}>
        <div className="relative p-5">
          <SelectionCheckbox label={`Select ${record.host}`} checked={selected} onChange={onSelect} className="absolute right-2 top-2" />
          <div className="flex min-w-0 items-start gap-3 pr-10">
            <Monogram host={record.host} />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2"><h3 className="break-words text-[15px] font-semibold leading-6 [overflow-wrap:anywhere]">{record.host}</h3><AiBadge value={record.ai_signal} /></div>
              <p className="mt-1 line-clamp-2 min-h-8 text-[11px] leading-4 text-muted-foreground">{record.probe_title || 'No probe title recorded'}</p>
            </div>
          </div>
          <p className="mt-3 font-mono text-[10px] uppercase tracking-wide text-muted-foreground">HTTP {record.probe_http || 'unrecorded'} · {formatDate(record.probed_date)}</p>
          <div className="mt-4"><NoScore /></div>
          <dl className="mt-4 grid grid-cols-3 gap-3 border-y border-border py-4">
            <Fact label="AI signal">{record.ai_signal === 'yes' ? 'Yes' : record.ai_signal === 'no' ? 'No' : 'Unknown'}</Fact>
            <Fact label="Fee">{record.suggested_fee ? formatLabel(record.suggested_fee) : 'Not suggested'}</Fact>
            <Fact label="Login">{record.suggested_login ? formatLabel(record.suggested_login) : 'Not suggested'}</Fact>
          </dl>
          <div className="mt-4 flex items-center justify-between gap-2">
            <CollapsibleTrigger asChild>
              <Button type="button" variant="ghost" size="sm" className="rounded-md px-2.5 text-xs" aria-label={`${open ? 'Hide' : 'Show'} details for ${record.host}`}>
                {open ? 'Hide' : 'Show'}<ChevronDown aria-hidden="true" className={cn('transition-transform duration-150', open && 'rotate-180')} />
              </Button>
            </CollapsibleTrigger>
            <PrepareButton host={record.host} onPrepare={onPrepare} />
          </div>
        </div>
        <CollapsibleContent className="collapsible-content">
          <div className="border-t border-primary/10 bg-soft p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-primary/10 pb-3"><div><p className="micro-label text-primary">Candidate probe report</p><p className="mt-1 text-xs text-muted-foreground">Discovery evidence only. Unmeasured and unscored.</p></div><span className="rounded-full border border-primary/15 px-2 py-1 text-[10px] font-medium text-primary">No score</span></div>
            <dl className="mt-4 grid grid-cols-2 gap-5">
              <Fact label="Added">{formatDate(record.added_date)}</Fact>
              <Fact label="Probed">{formatDate(record.probed_date)}</Fact>
              <Fact label="Probe status">{formatLabel(record.probe_status)}</Fact>
              <Fact label="Category">{record.suggested_category ? formatLabel(record.suggested_category) : 'Not suggested'}</Fact>
            </dl>
            <div className="mt-5 rounded-[8px] bg-background/75 p-3">
              <p className="micro-label">Probe title · untrusted remote text</p>
              <p className="mt-1.5 break-words text-xs leading-5 text-muted-foreground">{record.probe_title || 'No title recorded'}</p>
            </div>
            <div className="flex flex-wrap gap-x-5">
              {record.submit_probe ? <ExternalLink url={record.submit_probe}>Suspected submission entry</ExternalLink> : <span className="text-xs text-muted-foreground">No submission entry recorded</span>}
              <FlowLink value={record.flow_url} />
            </div>
            <p className="max-w-2xl text-xs leading-5 text-muted-foreground">A reachable page and a suspected entry are discovery signals, not evidence of a submission or live backlink. No score is assigned until independent measurement.</p>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </Card>
  );
}

export function RecordLedger({ data }: { data: RadarSnapshot }) {
  const [kind, setKind] = useState<LedgerKind>('candidate');
  const [filters, setFilters] = useState<LedgerFilters>({ ...DEFAULT_LEDGER_FILTERS });
  const [sort, setSort] = useState<LedgerSort>('host-asc');
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const [selectedKeys, setSelectedKeys] = useState<Set<string>>(new Set());
  const [promptSelection, setPromptSelection] = useState<PromptSelection | null>(null);
  const promptTrigger = useRef<HTMLElement | null>(null);
  const records: LedgerRecord[] = kind === 'measured' ? data.records : data.candidate_records;
  const defaultSort: LedgerSort = kind === 'measured' ? 'score-desc' : 'host-asc';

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
    setSort(next === 'measured' ? 'score-desc' : 'host-asc');
    setVisibleCount(PAGE_SIZE);
    setSelectedKeys(new Set());
  };
  const reset = () => {
    setFilters({ ...DEFAULT_LEDGER_FILTERS });
    setSort(defaultSort);
    setVisibleCount(PAGE_SIZE);
    setSelectedKeys(new Set());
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
  const kindName = kind === 'measured' ? 'measured records' : 'eligible candidates';
  const filterOptions = (field: 'category' | 'fee' | 'login') => uniqueFilterValues(records, field).map((value) => value || 'unknown');

  return (
    <section id="records" className="workspace scroll-mt-20 pb-12 pt-6 sm:pb-16 sm:pt-8">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-2xl">
          <p className="flex items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.18em] text-muted-foreground"><span className="font-mono text-xs text-primary">/01</span>Public candidate directory</p>
          <h2 className="mt-4 text-balance text-3xl font-medium leading-[1.08] tracking-[-0.04em] text-foreground sm:text-[32px]">Explore directories</h2>
          <p className="mt-4 text-pretty text-[15px] leading-7 text-muted-foreground">Browse eligible, unmeasured candidates or switch to independently measured records. Probe data is a lead, not a backlink claim.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 lg:justify-end">
          <ToggleGroup type="single" value={kind} onValueChange={changeKind} aria-label="Choose record type" className="max-w-full flex-wrap gap-1 rounded-lg bg-muted p-1">
            <ToggleGroupItem value="candidate" className="gap-2 rounded-md px-3 text-xs data-[state=on]:bg-lime data-[state=on]:text-forest" aria-label={`Eligible candidates, ${data.candidate_records.length}`}>Candidates <span className="font-mono text-[11px] tabular-nums opacity-80">{formatNumber(data.candidate_records.length)}</span></ToggleGroupItem>
            <ToggleGroupItem value="measured" className="gap-2 rounded-md px-3 text-xs data-[state=on]:bg-lime data-[state=on]:text-forest" aria-label={`Measured records, ${data.records.length}`}>Measured <span className="font-mono text-[11px] tabular-nums opacity-80">{data.records.length}</span></ToggleGroupItem>
          </ToggleGroup>
          <Button asChild variant="ghost" size="sm" className="rounded-md text-xs"><a href="/backlinks.json" download="backlinks.json"><Database aria-hidden="true" />Full snapshot</a></Button>
        </div>
      </div>

      <div className="mt-6 rounded-[12px] border border-border bg-card p-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {([
            ['category', 'Categories', 'Filter records by category'],
            ['fee', 'Pricing', 'Filter records by fee'],
            ['login', 'Login', 'Filter records by login'],
          ] as const).map(([field, label, ariaLabel]) => (
            <div key={field} className="min-w-0">
              <label htmlFor={`${field}-filter`} className="micro-label mb-1.5 block">{label}</label>
              <Select value={filters[field]} onValueChange={(value) => updateFilter(field, value)}>
                <SelectTrigger id={`${field}-filter`} aria-label={ariaLabel} className="w-full rounded-md bg-background text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All {field === 'category' ? 'categories' : `${label.toLowerCase()} values`}</SelectItem>
                  {filterOptions(field).map((value) => <SelectItem key={value} value={value}>{value === 'unknown' ? 'Unspecified' : formatLabel(value)}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          ))}
          <div className="min-w-0">
            <label htmlFor="ai-filter" className="micro-label mb-1.5 block">AI signal</label>
            <Select value={filters.ai} onValueChange={(value) => updateFilter('ai', value)}>
              <SelectTrigger id="ai-filter" aria-label="Filter records by AI relevance" className="w-full rounded-md bg-background text-xs"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="all">All AI signals</SelectItem><SelectItem value="yes">AI related</SelectItem><SelectItem value="no">Not AI related</SelectItem></SelectContent>
            </Select>
          </div>
        </div>
        <div className="mt-4 flex flex-col gap-3 border-t border-border pt-4 md:flex-row md:items-end">
          <div className="min-w-0 flex-1">
            <label htmlFor="record-search" className="micro-label mb-1.5 block">Search directories</label>
            <div className="relative"><Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" /><Input id="record-search" type="search" aria-label="Search records" placeholder={kind === 'measured' ? 'Search host, category or target' : 'Search host, title or category'} value={filters.query} onChange={(event) => updateFilter('query', event.target.value)} className="rounded-md bg-background pl-9 text-xs" /></div>
          </div>
          <div className="min-w-0 md:w-48">
            <label htmlFor="sort-records" className="micro-label mb-1.5 block">Sort by</label>
            <Select value={sort} onValueChange={(value) => { setSort(value as LedgerSort); setVisibleCount(PAGE_SIZE); }}>
              <SelectTrigger id="sort-records" aria-label="Sort records" className="w-full rounded-md bg-background text-xs"><SelectValue /></SelectTrigger>
              <SelectContent>
                {kind === 'measured' ? <SelectItem value="score-desc">Score: high to low</SelectItem> : null}
                <SelectItem value="host-asc">Host: A to Z</SelectItem>
                <SelectItem value="date-desc">{kind === 'measured' ? 'Verified: newest first' : 'Probe date: newest first'}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          {kind === 'measured' ? (
            <div className="min-w-0 md:w-44">
              <label htmlFor="status-filter" className="micro-label mb-1.5 block">Measured status</label>
              <Select value={filters.status} onValueChange={(value) => updateFilter('status', value)}>
                <SelectTrigger id="status-filter" aria-label="Filter records by status" className="w-full rounded-md bg-background text-xs"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="all">All statuses</SelectItem><SelectItem value="live">Live ({data.summary.live})</SelectItem><SelectItem value="submitted">Submitted ({data.summary.submitted})</SelectItem><SelectItem value="dead">Dead ({data.summary.dead})</SelectItem></SelectContent>
              </Select>
            </div>
          ) : null}
          <Button type="button" variant="ghost" onClick={reset} disabled={!isFiltered} aria-label="Reset record filters" className="h-11 self-end rounded-md px-3 text-xs md:shrink-0"><RotateCcw aria-hidden="true" />Reset</Button>
        </div>
      </div>

      <div className="my-5 flex flex-col gap-2 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex min-w-0 items-center gap-1">
          <SelectionCheckbox label={`Select all ${filtered.length} filtered ${kindName}`} checked={allSelected} indeterminate={filteredSelectedCount > 0 && !allSelected} onChange={selectAll} />
          <p className="text-[11px] leading-5 text-muted-foreground" role="status" aria-live="polite">Showing <strong className="font-mono text-foreground">{visible.length}</strong> of <strong className="font-mono text-foreground">{filtered.length}</strong> {kindName}{filtered.length !== records.length ? ` (${records.length} total)` : ''}{selected.length ? ` · ${selected.length} selected` : ''}</p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Button type="button" variant="outline" size="sm" className="rounded-md px-3 text-xs" onClick={() => exportRows(filtered)} disabled={filtered.length === 0}><Download aria-hidden="true" />Export filtered ({filtered.length})</Button>
          <Button type="button" variant="outline" size="sm" className="rounded-md px-3 text-xs" onClick={() => exportRows(selected)} disabled={selected.length === 0}><Download aria-hidden="true" />Export selected{selected.length ? ` (${selected.length})` : ''}</Button>
        </div>
      </div>

      {visible.length > 0 ? (
        <ol className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{visible.map((record) => {
          const key = rowKey(kind, record);
          const shared = { selected: selectedKeys.has(key), onSelect: (checked: boolean) => setSelectedKeys((current) => { const next = new Set(current); if (checked) next.add(key); else next.delete(key); return next; }), onPrepare: () => { promptTrigger.current = document.activeElement instanceof HTMLElement ? document.activeElement : null; setPromptSelection({ kind, record }); } };
          return <li key={key}>{kind === 'measured' ? <MeasuredRow record={record as MeasuredRecord} {...shared} maxScore={data.max_score} threshold={data.tier_threshold} /> : <CandidateRow record={record as CandidateRecord} {...shared} />}</li>;
        })}</ol>
      ) : (
        <div className="rounded-[12px] border border-dashed border-border bg-card px-6 py-12 text-center">
          <Search aria-hidden="true" className="mx-auto size-5 text-muted-foreground" />
          <p className="mt-3 text-lg font-medium">No records match this combination.</p>
          <p className="mt-2 text-sm text-muted-foreground">Try a broader search or clear the filters. Candidate rows never receive an inferred score.</p>
          <Button type="button" variant="outline" onClick={reset} className="mt-5">Clear filters</Button>
        </div>
      )}
      {visible.length < filtered.length ? <div className="mt-5 text-center"><Button type="button" variant="outline" onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}>Load {Math.min(PAGE_SIZE, filtered.length - visible.length)} more <span className="font-mono text-xs text-muted-foreground">({filtered.length - visible.length} remaining)</span></Button></div> : null}
      <AgentPromptDialog selection={promptSelection} onClose={() => setPromptSelection(null)} returnFocus={promptTrigger.current} />
    </section>
  );
}
