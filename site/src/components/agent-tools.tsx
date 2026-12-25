import { useState } from 'react';
import { Check, Clipboard, Download, FileText } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { copyText, type CopyResult } from '@/lib/clipboard';
import { useI18n } from '@/i18n/locale';

export const AGENT_INSTALL_COMMAND = 'mkdir -p ~/.claude/skills/backlink-radar && curl -fL https://backlink.wencai.app/skill/SKILL.md -o ~/.claude/skills/backlink-radar/SKILL.md';

export function AgentTools() {
  const { t } = useI18n();
  const [copyResult, setCopyResult] = useState<CopyResult | null>(null);

  const copyCommand = async () => {
    const result = await copyText(AGENT_INSTALL_COMMAND);
    setCopyResult(result);
  };

  const copyMessage = copyResult === null ? '' : t(copyResult === 'unavailable' ? 'agent.copyFallback' : 'agent.copySuccess');

  return (
    <section id="agent" className="workspace section-space scroll-mt-20 border-t border-border">
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-12 lg:gap-16">
        <div className="min-w-0 lg:col-span-4">
          <div className="mb-5 flex items-center gap-3"><span className="font-mono text-xs text-primary">/04</span><span className="micro-label">{t('agent.eyebrow')}</span></div>
          <h2 className="whitespace-pre-line text-balance text-3xl font-medium leading-[1.08] tracking-[-0.04em] sm:text-4xl">{t('agent.title')}</h2>
          <p className="mt-5 text-pretty text-[15px] leading-7 text-muted-foreground">{t('agent.intro')}</p>
          <div className="mt-7 flex flex-col items-start gap-2">
            <Button asChild variant="outline"><a href="/skill/SKILL.md" download="SKILL.md"><Download aria-hidden="true" />{t('agent.download')}</a></Button>
            <Button asChild variant="ghost"><a href="/agent-protocol.md"><FileText aria-hidden="true" />{t('agent.protocol')}</a></Button>
          </div>
        </div>
        <Card className="min-w-0 self-start lg:col-span-8">
          <CardContent className="p-5 sm:p-7">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div><p className="micro-label">{t('agent.installTitle')}</p><p className="mt-2 text-sm text-muted-foreground">{t('agent.installNote')}</p></div>
              <Button type="button" variant="outline" size="sm" onClick={copyCommand}><Clipboard aria-hidden="true" />{t('agent.copyCommand')}</Button>
            </div>
            <pre tabIndex={0} aria-label={t('agent.installCommand')} className="mt-5 overflow-x-auto rounded-md border bg-background p-4 font-mono text-xs leading-6 text-foreground focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"><code>{AGENT_INSTALL_COMMAND}</code></pre>
            <p className="mt-3 flex min-h-5 items-center gap-1.5 text-xs text-muted-foreground" role="status" aria-live="polite">
              {copyResult === 'clipboard' || copyResult === 'fallback' ? <Check aria-hidden="true" className="size-3.5 text-success" /> : null}{copyMessage}
            </p>
            <div className="mt-5 border-t border-border pt-5 text-sm leading-6 text-muted-foreground">
              {t('agent.snapshotPrefix')} <a className="inline-flex min-h-11 items-center font-medium text-primary underline decoration-primary/30 underline-offset-4 hover:decoration-primary" href="/backlinks.json" download="backlinks.json">{t('agent.snapshotLink')}</a>{t('agent.snapshotSuffix')}
            </div>
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
