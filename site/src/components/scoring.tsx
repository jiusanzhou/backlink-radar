import { Card, CardContent } from '@/components/ui/card';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { formatLabel } from '@/lib/format';
import type { RadarSnapshot } from '@/lib/types';

export function Scoring({ data }: { data: RadarSnapshot }) {
  return (
    <section id="scoring" className="workspace section-space scroll-mt-20 border-t border-border">
      <div className="grid gap-10 lg:grid-cols-12 lg:gap-16">
        <div className="lg:col-span-4">
          <div className="mb-5 flex items-center gap-3"><span className="font-mono text-xs text-primary">/03</span><span className="micro-label">Operating principles</span></div>
          <h2 className="text-balance text-3xl font-medium leading-[1.08] tracking-[-0.04em] sm:text-4xl">A score you can recompute.</h2>
          <p className="mt-5 text-pretty text-[15px] leading-7 text-muted-foreground">
            Seven observed inputs. A maximum of {data.max_score}. A score of {data.tier_threshold} or more marks first-tier submission priority—not search-engine ranking potential.
          </p>
          <div className="mt-8 space-y-6">
            {[
              ['01', 'Manual by design', 'Submissions are performed by hand, with time between attempts. Captcha means stop.'],
              ['02', 'Never in bulk', 'This is a measurement protocol, not an automated link-spam tool.'],
              ['03', 'No ranking promises', 'Evidence describes the submission route. It does not guarantee indexing or rank.'],
            ].map(([index, title, copy]) => (
              <div key={index} className="grid grid-cols-[2rem_1fr] gap-3">
                <span className="font-mono text-xs leading-6 text-primary">{index}</span>
                <div><h3 className="text-sm font-semibold">{title}</h3><p className="mt-1 text-sm leading-6 text-muted-foreground">{copy}</p></div>
              </div>
            ))}
          </div>
        </div>

        <Card className="self-start lg:col-span-8">
          <CardContent className="p-0">
            <div className="flex items-center justify-between gap-4 border-b border-border px-5 py-5 sm:px-7">
              <div><p className="micro-label">Published formula</p><p className="mt-2 text-xs text-muted-foreground">Unlisted or empty values contribute zero.</p></div>
              <span className="shrink-0 font-mono text-sm tabular-nums">MAX {data.max_score}</span>
            </div>
            <Table>
              <TableHeader><TableRow className="hover:bg-transparent"><TableHead className="h-11 px-5 text-[11px] uppercase tracking-[0.14em] sm:px-7">Dimension</TableHead><TableHead className="h-11 px-5 text-[11px] uppercase tracking-[0.14em] sm:px-7">Observed value → points</TableHead></TableRow></TableHeader>
              <TableBody>
                {data.formula.map((dimension) => (
                  <TableRow key={dimension.dimension} className="align-top hover:bg-background">
                    <TableHead scope="row" className="h-auto whitespace-normal px-5 py-4 text-sm font-medium sm:px-7">{formatLabel(dimension.dimension)}</TableHead>
                    <TableCell className="whitespace-normal px-5 py-4 leading-6 sm:px-7">
                      <div className="flex flex-wrap gap-x-4 gap-y-1">
                        {dimension.values.map((item) => <span key={item.value} className="text-xs text-muted-foreground sm:text-sm">{item.value} <strong className="font-mono font-medium tabular-nums text-foreground">+{item.points}</strong></span>)}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <div className="border-t border-border bg-background px-5 py-4 text-xs leading-5 text-muted-foreground sm:px-7">First tier begins at <strong className="font-mono text-foreground">{data.tier_threshold}</strong>. Scores change as the underlying verification state changes.</div>
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
