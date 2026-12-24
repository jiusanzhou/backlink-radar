import { ArrowUpRight } from 'lucide-react';
import { safeHttpUrl } from '@/lib/format';
import { cn } from '@/lib/utils';

type ExternalLinkProps = {
  url: string;
  children: React.ReactNode;
  className?: string;
};

export function ExternalLink({ url, children, className }: ExternalLinkProps) {
  const href = safeHttpUrl(url);
  if (!href) return <span className={className}>{children}</span>;

  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className={cn(
        'inline-flex min-h-11 items-center gap-1.5 rounded-md font-medium text-primary underline decoration-primary/30 underline-offset-4 transition-colors hover:decoration-primary',
        className,
      )}
    >
      {children}
      <ArrowUpRight aria-hidden="true" className="size-3.5" />
    </a>
  );
}
