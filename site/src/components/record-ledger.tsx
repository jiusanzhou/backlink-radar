import { useMemo, useState } from 'react';
import { ChevronDown, RotateCcw } from 'lucide-react';
import { ExternalLink } from '@/components/external-link';
import { ScoreMeter } from '@/components/score-meter';
import { SectionHeading } from '@/components/section-heading';
import { StatusBadge } from '@/components/status-badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group';
import { formatDate, formatLabel } from '@/lib/format';
import type { MeasuredRecord, RadarSnapshot } from '@/lib/types';
import { cn } from '@/lib/utils';

type FilterStatus = 'all' | 'live' | 'submitted' | 'dead';

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return <div><dt className="micro-label">{label}</dt><dd className="mt-1.5 break-words text-sm leading-5 text-foreground">{children}</dd></div>;
}

function RecordRow({ record, index, maxScore, threshold }: { record: MeasuredRecord; index: number; maxScore: number; threshold: number }) {
  const [open, setOpen] = useState(false);
  return (
    <Card className="record-card">
      <Collapsible open={open} onOpenChange={setOpen}>
        <div className="grid gap-6 p-5 sm:p-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,3fr)_minmax(13rem,2fr)_auto] xl:items-center">
          <div className="flex min-w-0 items-start gap-4">
            <span aria-hidden="true" className="mt-1 font-mono text-xs text-muted-foreground">{String(index + 1).padStart(2, '0')}</span>
            <div className="min-w-0">
              <div className="mb-2.5 flex flex-wrap items-center gap-2"><StatusBadge status={record.status} /><span className="micro-label">{formatLabel(record.category)}</span></div>
              <h3 className="break-words text-xl font-medium tracking-[-0.025em] [overflow-wrap:anywhere]">{record.host}</h3>
              <p className="mt-1.5 text-xs text-muted-foreground">Verified {formatDate(record.verified_date)}</p>
            </div>
          </div>
          <dl className="grid grid-cols-2 gap-x-5 gap-y-4 border-border sm:grid-cols-4 xl:border-l xl:pl-6">
            <Fact label="Fee">{formatLabel(record.fee)}</Fact>
            <Fact label="Login">{formatLabel(record.login)}</Fact>
            <Fact label="rel">{formatLabel(record.rel)}</Fact>
            <Fact label="AI signal">{record.ai_related === 'yes' ? 'Related' : record.ai_related === 'no' ? 'No' : formatLabel(record.ai_related)}</Fact>
          </dl>
          <ScoreMeter score={record.score} maxScore={maxScore} threshold={threshold} host={record.host} />
          <CollapsibleTrigger asChild>
            <Button variant="ghost" size="icon" className="justify-self-end text-muted-foreground" aria-label={`${open ? 'Hide' : 'Show'} details for ${record.host}`}>
              <ChevronDown aria-hidden="true" className={cn('transition-transform duration-200', open && 'rotate-180')} />
            </Button>
          </CollapsibleTrigger>
        </div>
        <CollapsibleContent className="collapsible-content">
          <div className="grid gap-7 border-t border-border bg-background px-5 py-6 sm:px-6 lg:grid-cols-12 lg:px-[4.5rem]">
            <div className="lg:col-span-7">
              <p className="micro-label">Field notes</p>
              <p className="mt-3 whitespace-pre-line break-words text-sm leading-7 text-foreground/85">{record.notes || 'No notes recorded.'}</p>
              <div className="mt-5 flex flex-wrap gap-x-6 gap-y-2">
                {record.submit_url ? <ExternalLink url={record.submit_url}>Submission page</ExternalLink> : <span className="text-xs text-muted-foreground">No submission URL recorded</span>}
                {record.evidence_url ? <ExternalLink url={record.evidence_url}>Open evidence</ExternalLink> : <span className="flex min-h-11 items-center text-xs text-muted-foreground">No evidence URL recorded</span>}
              </div>
            </div>
            <dl className="grid grid-cols-2 gap-5 border-t border-border pt-6 lg:col-span-5 lg:border-l lg:border-t-0 lg:pl-7 lg:pt-0">
              <Fact label="Submission target">{record.target_site || 'Not recorded'}</Fact>
              <Fact label="AI relevance">{record.ai_related === 'yes' ? 'AI-tools related' : record.ai_related === 'no' ? 'Not AI-specific' : formatLabel(record.ai_related)}</Fact>
              <Fact label="Measured status">{formatLabel(record.status)}</Fact>
              <Fact label="Link attribute">{record.rel ? formatLabel(record.rel) : 'Unverified—not evidence of a live link'}</Fact>
            </dl>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </Card>
  );
}

export function RecordLedger({ data }: { data: RadarSnapshot }) {
  const [status, setStatus] = useState<FilterStatus>('all');
  const [category, setCategory] = useState('all');
  const filtered = useMemo(() => data.records.filter((record) =>
    (status === 'all' || record.status === status) && (category === 'all' || record.category === category),
  ), [data.records, status, category]);
  const isFiltered = status !== 'all' || category !== 'all';
  const reset = () => { setStatus('all'); setCategory('all'); };
  const statusOptions: Array<{ value: FilterStatus; label: string; count: number }> = [
    { value: 'all', label: 'All', count: data.summary.total },
    { value: 'live', label: 'Live', count: data.summary.live },
    { value: 'submitted', label: 'Submitted', count: data.summary.submitted },
    { value: 'dead', label: 'Dead', count: data.summary.dead },
  ];

  return (
    <section id="records" className="workspace section-space scroll-mt-20 border-t border-border">
      <SectionHeading index="02" eyebrow="Evidence ledger" title="Every row has a receipt." description="Ranked by the score recomputed from observed fields, then by host. Open a record to inspect its notes, target, submission route, and available evidence." />
      <div className="mt-10 flex flex-col gap-4 border-y border-border py-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <span className="micro-label mb-2 block">Submission status</span>
          <ToggleGroup type="single" value={status} onValueChange={(value) => { if (value) setStatus(value as FilterStatus); }} aria-label="Filter records by status" className="max-w-full flex-wrap">
            {statusOptions.map((option) => <ToggleGroupItem key={option.value} value={option.value} aria-label={`${option.label} status, ${option.count} records`} className="gap-2"><span>{option.label}</span><span className="font-mono text-xs tabular-nums opacity-70">{option.count}</span></ToggleGroupItem>)}
          </ToggleGroup>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor="category-filter" className="micro-label mb-2 block">Category</label>
            <Select value={category} onValueChange={setCategory}>
              <SelectTrigger id="category-filter" className="w-full min-w-52 bg-card sm:w-52" aria-label="Filter records by category"><SelectValue placeholder="All categories" /></SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All categories</SelectItem>
                {data.summary.categories.map((item) => <SelectItem key={item} value={item}>{formatLabel(item)}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <Button type="button" variant="ghost" onClick={reset} disabled={!isFiltered} aria-label="Reset record filters"><RotateCcw aria-hidden="true" />Reset</Button>
        </div>
      </div>
      <div className="my-5 flex items-center justify-between gap-4">
        <p className="text-xs text-muted-foreground" role="status" aria-live="polite">Showing <strong className="font-mono text-foreground">{filtered.length}</strong> of {data.summary.total} measured records</p>
        <span className="hidden text-[11px] uppercase tracking-[0.14em] text-muted-foreground sm:block">Score / {data.max_score}</span>
      </div>
      {filtered.length > 0 ? (
        <ol className="space-y-3">{filtered.map((record) => <li key={`${record.host}-${record.target_site}`}><RecordRow record={record} index={data.records.indexOf(record)} maxScore={data.max_score} threshold={data.tier_threshold} /></li>)}</ol>
      ) : (
        <div className="border border-dashed border-border px-6 py-14 text-center">
          <p className="text-lg font-medium">No records match this combination.</p>
          <p className="mt-2 text-sm text-muted-foreground">The ledger is unfiltered evidence; try another status or category.</p>
          <Button type="button" variant="outline" onClick={reset} className="mt-6">Clear filters</Button>
        </div>
      )}
    </section>
  );
}
