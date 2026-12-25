import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';

type ScoreMeterProps = {
  score: number;
  maxScore: number;
  threshold: number;
  host: string;
};

export function ScoreMeter({ score, maxScore, threshold, host }: ScoreMeterProps) {
  const percentage = maxScore > 0 ? Math.min(100, Math.max(0, (score / maxScore) * 100)) : 0;
  const tier = score >= threshold ? 'First-tier submission priority' : 'Below the first-tier threshold';
  const color = score >= threshold ? '#4f7a3d' : '#8a6247';

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <div
          role="progressbar"
          aria-label={`${host}: ${score} out of ${maxScore}. ${tier}.`}
          aria-valuemin={0}
          aria-valuemax={maxScore}
          aria-valuenow={score}
          tabIndex={0}
          className="relative flex size-16 shrink-0 items-center justify-center rounded-full bg-soft outline-none transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
        >
          <svg aria-hidden="true" viewBox="0 0 48 48" className="absolute inset-0 size-full -rotate-90">
            <circle cx="24" cy="24" r="20" fill="none" stroke="#dde4d8" strokeWidth="4" />
            <circle cx="24" cy="24" r="20" fill="none" stroke={color} strokeWidth="4" strokeLinecap="round" pathLength="100" strokeDasharray={`${percentage} 100`} className="transition-[stroke-dasharray] duration-150" />
          </svg>
          <span className="relative text-center font-mono text-sm font-semibold leading-none tabular-nums">{score}<span className="mt-0.5 block text-[9px] font-normal text-muted-foreground">/{maxScore}</span></span>
        </div>
      </TooltipTrigger>
      <TooltipContent sideOffset={8}>{tier}. First-tier threshold: {threshold}. Submission priority, not search-engine strength.</TooltipContent>
    </Tooltip>
  );
}
