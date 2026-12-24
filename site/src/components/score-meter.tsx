import { Progress } from '@/components/ui/progress';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';

type ScoreMeterProps = {
  score: number;
  maxScore: number;
  threshold: number;
  host: string;
};

export function ScoreMeter({ score, maxScore, threshold, host }: ScoreMeterProps) {
  const percentage = maxScore > 0 ? (score / maxScore) * 100 : 0;
  const thresholdPosition = maxScore > 0 ? (threshold / maxScore) * 100 : 0;
  const tier = score >= threshold ? 'First-tier submission priority' : 'Below the first-tier threshold';

  return (
    <div className="min-w-44">
      <div className="mb-2 flex items-baseline justify-between gap-4">
        <span className="font-mono text-xl font-medium tabular-nums text-foreground">
          {score}<span className="text-xs font-normal text-muted-foreground">/{maxScore}</span>
        </span>
        <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
          {score >= threshold ? 'First tier' : `Tier ≥ ${threshold}`}
        </span>
      </div>
      <Tooltip>
        <TooltipTrigger asChild>
          <div className="relative -my-5 flex min-h-11 items-center rounded-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring" tabIndex={0}>
            <Progress
              value={percentage}
              className="h-1.5 bg-well"
              aria-label={`${host}: ${score} out of ${maxScore}. ${tier}.`}
            />
            <span
              aria-hidden="true"
              className="absolute top-1/2 h-3.5 w-px -translate-y-1/2 bg-foreground/45"
              style={{ left: `${thresholdPosition}%` }}
            />
          </div>
        </TooltipTrigger>
        <TooltipContent sideOffset={8}>
          {tier}. First-tier threshold: {threshold}.
        </TooltipContent>
      </Tooltip>
    </div>
  );
}
