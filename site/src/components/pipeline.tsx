import { Card, CardContent } from '@/components/ui/card';
import { Progress } from '@/components/ui/progress';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { formatNumber, formatPercent } from '@/lib/format';
import type { RadarSnapshot } from '@/lib/types';

function PipelineBar({ label, value, total, note }: { label: string; value: number; total: number; note: string }) {
  const percentage = formatPercent(value, total);
  return (
    <div className="group">
      <div className="mb-2.5 flex items-baseline justify-between gap-4">
        <div>
          <h3 className="text-sm font-medium text-foreground">{label}</h3>
          <p className="mt-1 text-xs leading-5 text-muted-foreground">{note}</p>
        </div>
        <div className="shrink-0 text-right font-mono text-sm tabular-nums text-foreground">
          {formatNumber(value)} <span className="text-xs text-muted-foreground">/ {formatNumber(total)}</span>
        </div>
      </div>
      <div className="flex items-center gap-3">
        <Tooltip>
          <TooltipTrigger asChild>
            <div className="-my-4 flex min-h-11 flex-1 items-center rounded-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring" tabIndex={0}>
              <Progress value={percentage} className="h-2 bg-well" aria-label={`${label}: ${value} of ${total}, ${percentage} percent. ${note}`} />
            </div>
          </TooltipTrigger>
          <TooltipContent sideOffset={8}>{formatNumber(value)} of {formatNumber(total)} · {percentage}%</TooltipContent>
        </Tooltip>
        <span className="w-9 text-right font-mono text-xs tabular-nums text-muted-foreground">{percentage}%</span>
      </div>
    </div>
  );
}

export function Pipeline({ data }: { data: RadarSnapshot }) {
  const candidates = data.candidates;
  return (
    <section id="pipeline" className="workspace section-space scroll-mt-20 border-t border-border">
      <div className="grid gap-10 lg:grid-cols-12 lg:gap-16">
        <div className="lg:col-span-4">
          <div className="mb-5 flex items-center gap-3"><span className="font-mono text-xs text-primary">/02</span><span className="micro-label">Discovery signal</span></div>
          <h2 className="text-balance text-3xl font-medium leading-[1.08] tracking-[-0.04em] sm:text-4xl">A wide net.<br />A narrow claim.</h2>
          <p className="mt-5 text-pretty text-[15px] leading-7 text-muted-foreground">
            Candidate probes tell us where a submission route might exist. They do not manufacture evidence of a successful submission.
          </p>
          <div className="mt-8 border-l-2 border-primary/50 pl-4 text-sm leading-6 text-muted-foreground">
            The {data.summary.total} measured records are an independent verification set—not a conversion funnel from the current candidate queue.
          </div>
        </div>

        <Card className="lg:col-span-8">
          <CardContent className="p-6 sm:p-8">
            <div className="mb-8 flex flex-wrap items-end justify-between gap-3 border-b border-border pb-5">
              <div><p className="micro-label">Candidate discovery snapshot</p><p className="mt-2 text-sm text-muted-foreground">One denominator for each probe stage. No inferred submissions.</p></div>
              <span className="font-mono text-xs text-muted-foreground">{formatNumber(data.candidates.eligible)} eligible · {formatNumber(data.candidates.withheld)} withheld</span>
            </div>
            <div className="space-y-7">
              <PipelineBar label="Discovered" value={candidates.total} total={candidates.total} note="Hosts in the latest discovery aggregate, including hosts withheld from the public row-level directory." />
              <PipelineBar label="Reachable" value={candidates.reachable} total={candidates.total} note="probe_status = ok. A live page, not a live backlink." />
              <PipelineBar label="Eligible candidates" value={candidates.eligible} total={candidates.total} note="Reachable hosts with a plausible entry. Published as unmeasured rows with no score." />
            </div>
            <div className="mt-8 border-t border-border pt-7">
              <PipelineBar label="AI signal within submit-entry candidates" value={candidates.ai_submit} total={candidates.submit_entry} note="An overlapping attribute of this subset, not a fourth pipeline stage." />
            </div>
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
