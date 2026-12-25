import { Github } from 'lucide-react';
import { AgentTools } from '@/components/agent-tools';
import { ExternalLink } from '@/components/external-link';
import { Hero } from '@/components/hero';
import { Pipeline } from '@/components/pipeline';
import { RecordLedger } from '@/components/record-ledger';
import { Scoring } from '@/components/scoring';
import { TooltipProvider } from '@/components/ui/tooltip';
import rawSnapshot from '../data/radar.json';
import { LanguageSelect } from '@/components/language-select';
import { useI18n } from '@/i18n/locale';
import type { RadarSnapshot } from '@/lib/types';

const data: RadarSnapshot = rawSnapshot;

function RadarMark() {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32" className="size-7 shrink-0" fill="none">
      <rect x="0.5" y="0.5" width="31" height="31" rx="9.5" stroke="currentColor" strokeOpacity="0.2" />
      <circle cx="16" cy="16" r="9" stroke="currentColor" strokeOpacity="0.25" />
      <circle cx="16" cy="16" r="4.5" stroke="currentColor" strokeOpacity="0.45" />
      <path d="m16 16 8-6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      <circle cx="16" cy="16" r="1.75" fill="currentColor" />
    </svg>
  );
}

export default function App() {
  const { t } = useI18n();
  const navItems = [[t('common.directory'), '#records'], [t('common.method'), '#scoring'], [t('common.pipeline'), '#pipeline'], [t('common.agentTools'), '#agent']];
  return (
    <TooltipProvider delayDuration={250}>
      <a href="#main-content" className="skip-link">{t('common.skip')}</a>
      <header className="sticky top-0 z-40 border-b border-border bg-background">
        <div className="workspace flex flex-wrap items-center justify-between gap-x-5">
          <a href="#overview" className="flex min-h-14 items-center gap-2.5 text-primary" aria-label={t('common.home')}>
            <RadarMark /><span className="text-[15px] font-semibold tracking-[-0.025em] text-foreground">backlink-radar<span className="text-primary">.</span></span>
          </a>
          <nav aria-label={t('common.sections')} className="order-3 -mx-3 flex w-[calc(100%+1.5rem)] overflow-x-auto border-t border-border px-3 sm:order-none sm:mx-0 sm:w-auto sm:border-0 sm:px-0">
            {navItems.map(([label, href]) => <a key={href} href={href} className="flex min-h-11 shrink-0 items-center px-3 text-xs font-medium text-muted-foreground transition-colors duration-150 hover:text-foreground sm:min-h-14">{label}</a>)}
          </nav>
          <div className="flex items-center gap-1">
            <ExternalLink url="https://github.com/jiusanzhou/backlink-radar" className="gap-2 px-2 no-underline hover:text-foreground sm:px-3"><Github aria-hidden="true" className="size-4" /><span className="text-xs">{t('common.source')}</span></ExternalLink>
            <LanguageSelect />
          </div>
        </div>
      </header>
      <main id="main-content">
        <Hero data={data} />
        <RecordLedger data={data} />
        <Pipeline data={data} />
        <Scoring data={data} />
        <AgentTools />
      </main>
      <footer className="border-t border-border bg-card">
        <div className="workspace flex flex-col gap-7 py-9 sm:flex-row sm:items-end sm:justify-between">
          <div><div className="flex items-center gap-2.5 text-primary"><RadarMark /><span className="font-semibold text-foreground">backlink-radar.</span></div><p className="mt-3 max-w-md text-xs leading-5 text-muted-foreground">{t('common.footer')}</p></div>
          <div className="flex flex-wrap gap-x-5 gap-y-2 text-xs">
            <a className="flex min-h-11 items-center text-muted-foreground underline-offset-4 hover:text-foreground hover:underline" href="/agent-protocol.md">{t('common.agentProtocol')}</a>
            <a className="flex min-h-11 items-center text-muted-foreground underline-offset-4 hover:text-foreground hover:underline" href="/backlinks.json" download="backlinks.json">{t('common.fullJson')}</a>
            <a className="flex min-h-11 items-center text-muted-foreground underline-offset-4 hover:text-foreground hover:underline" href="/llms.txt">{t('common.textSnapshot')}</a>
          </div>
        </div>
      </footer>
    </TooltipProvider>
  );
}
