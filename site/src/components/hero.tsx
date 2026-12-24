import { ArrowDownRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { formatDate, formatNumber } from '@/lib/format';
import type { RadarSnapshot } from '@/lib/types';

type HeroProps = { data: RadarSnapshot };

export function Hero({ data }: HeroProps) {
  return (
    <section id="overview" className="scroll-mt-24 border-b border-border">
      <div className="workspace grid gap-10 py-12 sm:py-16 lg:grid-cols-12 lg:items-end lg:gap-8 lg:py-24">
        <div className="lg:col-span-7 lg:pr-10">
          <div className="mb-7 flex items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.2em] text-primary">
            <span className="h-px w-8 bg-primary" />
            Field intelligence, not a link dump
          </div>
          <h1 className="max-w-3xl text-balance text-[clamp(3.5rem,8vw,7.25rem)] font-medium leading-[0.87] tracking-[-0.072em] text-foreground">
            Backlinks,<br />under observation.
          </h1>
          <p className="mt-8 max-w-xl text-pretty text-base leading-7 text-muted-foreground sm:text-lg sm:leading-8">
            A living record of submission attempts—what worked, what stalled, and what the evidence actually says.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            <Button asChild size="lg">
              <a href="#records">Inspect the ledger <ArrowDownRight aria-hidden="true" /></a>
            </Button>
            <Button asChild variant="ghost" size="lg">
              <a href="#scoring">Read the method</a>
            </Button>
          </div>
        </div>

        <Card className="instrument-panel relative overflow-hidden lg:col-span-5" aria-label="Measured record summary">
          <span aria-hidden="true" className="registration-mark registration-mark-top" />
          <CardContent className="p-6 sm:p-8">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">
              <span>Measured records</span>
              <span className="font-mono tracking-normal">SET / 001</span>
            </div>
            <div className="my-7 flex items-end justify-between gap-4 border-y border-border py-5">
              <strong className="hero-number leading-none text-foreground">{String(data.summary.total).padStart(2, '0')}</strong>
              <span className="mb-3 max-w-24 text-right text-xs leading-5 text-muted-foreground">independently verified entries</span>
            </div>
            <dl className="grid grid-cols-3 gap-4">
              <div><dt className="micro-label">Live</dt><dd className="mt-1 font-mono text-lg tabular-nums">{data.summary.live}</dd></div>
              <div><dt className="micro-label">Submitted</dt><dd className="mt-1 font-mono text-lg tabular-nums">{data.summary.submitted}</dd></div>
              <div><dt className="micro-label">Dead ends</dt><dd className="mt-1 font-mono text-lg tabular-nums">{data.summary.dead}</dd></div>
            </dl>
          </CardContent>
        </Card>
      </div>

      <div className="workspace pb-8">
        <Separator />
        <div className="grid gap-5 pt-5 text-xs leading-5 text-muted-foreground sm:grid-cols-3">
          <p><span className="micro-label mr-2">Measured snapshot</span><time>{formatDate(data.snapshots.measured)}</time></p>
          <p><span className="micro-label mr-2">Candidate probe</span><time>{formatDate(data.snapshots.candidates)}</time></p>
          <p className="sm:text-right"><span className="micro-label mr-2">Candidate pool</span><span className="font-mono tabular-nums text-foreground">{formatNumber(data.candidates.total)}</span> hosts</p>
        </div>
      </div>
    </section>
  );
}
