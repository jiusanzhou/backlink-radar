import { CircleCheck, CircleHelp, CircleX, Clock3 } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { useI18n } from '@/i18n/locale';
import { formatLabel } from '@/lib/format';
import { cn } from '@/lib/utils';

const styles: Record<string, string> = {
  live: 'border-success/25 bg-success/[0.07] text-success',
  submitted: 'border-primary/20 bg-primary/[0.07] text-primary',
  dead: 'border-destructive/25 bg-destructive/[0.06] text-destructive',
};

export function StatusBadge({ status }: { status: string }) {
  const { locale } = useI18n();
  const Icon = status === 'live' ? CircleCheck : status === 'submitted' ? Clock3 : status === 'dead' ? CircleX : CircleHelp;
  return (
    <Badge variant="outline" className={cn('px-2.5 py-1 text-[11px] font-semibold tracking-wide', styles[status] ?? 'border-border bg-muted text-muted-foreground')}>
      <Icon aria-hidden="true" />
      {formatLabel(status, locale)}
    </Badge>
  );
}
