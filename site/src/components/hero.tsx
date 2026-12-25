import { ArrowDownRight, ArrowUpRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { formatDate, formatNumber } from '@/lib/format';
import type { RadarSnapshot } from '@/lib/types';

type HeroProps = { data: RadarSnapshot };

export function Hero({ data }: HeroProps) {
  return (
    <section id="overview" className="scroll-mt-24">
      <div className="workspace grid gap-8 py-8 sm:py-10 lg:grid-cols-[minmax(0,0.9fr)_minmax(28rem,1.1fr)] lg:items-center lg:gap-12 lg:py-12">
        <div>
          <p className="flex items-center gap-2 font-mono text-[10px] font-medium uppercase tracking-[0.16em] text-primary"><span className="size-1.5 rounded-full bg-primary" />Public backlink research</p>
          <h1 className="mt-4 max-w-xl text-balance text-[clamp(1.875rem,4vw,3.125rem)] font-medium leading-[1.08] tracking-[-0.045em] text-foreground">
            Backlink candidates,<br className="hidden sm:block" /> with evidence.
          </h1>
          <p className="mt-4 max-w-md text-pretty text-[15px] leading-6 text-muted-foreground">
            Explore reachable hosts with plausible submission entries, then inspect the separate measured set for observed outcomes and evidence.
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-2">
            <Button asChild className="bg-lime text-forest hover:bg-lime/85">
              <a href="#records">Explore directory <ArrowDownRight aria-hidden="true" /></a>
            </Button>
            <Button asChild variant="ghost">
              <a href="#scoring">Read the method <ArrowUpRight aria-hidden="true" /></a>
            </Button>
          </div>
        </div>

        <Card className="overflow-hidden rounded-[14px] border-forest bg-forest text-primary-foreground shadow-none" aria-label="Directory and measured record summary">
          <CardContent className="p-0">
            <div className="flex items-center justify-between border-b border-white/10 px-5 py-4 text-[10px] font-semibold uppercase tracking-[0.14em] text-white/60 sm:px-6">
              <span>Discovery snapshot</span>
              <span className="flex items-center gap-2"><span className="size-1.5 rounded-full bg-lime" />Public data</span>
            </div>
            <dl className="grid grid-cols-2 px-5 py-5 sm:px-6">
              <div className="border-r border-white/10 pr-5">
                <dt className="text-xs font-medium text-white/65">Reachable hosts</dt>
                <dd className="mt-2 font-mono text-[clamp(2rem,4vw,2.75rem)] font-medium leading-none tabular-nums">{formatNumber(data.candidates.reachable)}</dd>
                <dd className="mt-2 text-xs leading-5 text-white/65">Homepage probe returned OK</dd>
              </div>
              <div className="pl-5">
                <dt><p className="text-xs font-medium text-lime">Eligible candidates</p></dt>
                <dd className="mt-2 font-mono text-[clamp(2rem,4vw,2.75rem)] font-medium leading-none tabular-nums text-lime">{formatNumber(data.candidates.eligible)}</dd>
                <dd className="mt-2 text-xs leading-5 text-white/65">Suspected entry · unmeasured · no score</dd>
              </div>
            </dl>
            <div className="mx-5 mb-5 rounded-[10px] bg-white/[0.065] p-4 sm:mx-6 sm:mb-6">
              <div className="flex items-center gap-4">
                <strong className="font-mono text-3xl font-medium tabular-nums">{data.summary.total}</strong>
                <div><p className="text-sm font-medium">Measured records</p><p className="mt-0.5 text-xs text-white/65">A separate verification set, not a candidate conversion stage.</p></div>
              </div>
              <dl className="mt-4 grid grid-cols-3 border-t border-white/10 pt-3 text-xs">
                <div><dt className="text-white/65">Live observed</dt><dd className="mt-1 font-mono text-white/90">{data.summary.live}</dd></div>
                <div><dt className="text-white/65">Submitted</dt><dd className="mt-1 font-mono text-white/90">{data.summary.submitted}</dd></div>
                <div><dt className="text-white/65">Dead ends</dt><dd className="mt-1 font-mono text-white/90">{data.summary.dead}</dd></div>
              </dl>
            </div>
          </CardContent>
        </Card>
      </div>
      <div className="workspace flex flex-wrap gap-x-5 gap-y-1 pb-5 text-[11px] leading-5 text-muted-foreground">
        <p><span className="font-medium text-foreground">Measured snapshot</span> · <time>{formatDate(data.snapshots.measured)}</time></p>
        <p><span className="font-medium text-foreground">Candidate probe</span> · <time>{formatDate(data.snapshots.candidates)}</time></p>
        <p><span className="font-medium text-foreground">Discovered</span> · <span className="font-mono tabular-nums">{formatNumber(data.candidates.total)}</span> hosts</p>
      </div>
    </section>
  );
}
