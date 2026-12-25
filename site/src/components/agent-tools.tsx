import { useState } from 'react';
import { Check, Clipboard, Download, FileText } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { copyText } from '@/lib/clipboard';

export const AGENT_INSTALL_COMMAND = 'mkdir -p ~/.claude/skills/backlink-radar && curl -fL https://backlink.wencai.app/skill/SKILL.md -o ~/.claude/skills/backlink-radar/SKILL.md';

export function AgentTools() {
  const [copyStatus, setCopyStatus] = useState('');

  const copyCommand = async () => {
    const result = await copyText(AGENT_INSTALL_COMMAND);
    setCopyStatus(result === 'unavailable'
      ? 'Clipboard unavailable. Select the command above and copy it manually.'
      : 'Install command copied to clipboard.');
  };

  return (
    <section id="agent" className="workspace section-space scroll-mt-20 border-t border-border">
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-12 lg:gap-16">
        <div className="min-w-0 lg:col-span-4">
          <div className="mb-5 flex items-center gap-3"><span className="font-mono text-xs text-primary">/04</span><span className="micro-label">Agent / Skill</span></div>
          <h2 className="text-balance text-3xl font-medium leading-[1.08] tracking-[-0.04em] sm:text-4xl">Your agent.<br />Your approval.</h2>
          <p className="mt-5 text-pretty text-[15px] leading-7 text-muted-foreground">Install the public skill, choose one host, and prepare a prompt here. Execution stays in your environment and always requires per-target approval.</p>
          <div className="mt-7 flex flex-col items-start gap-2">
            <Button asChild variant="outline"><a href="/skill/SKILL.md" download="SKILL.md"><Download aria-hidden="true" />Download SKILL.md</a></Button>
            <Button asChild variant="ghost"><a href="/agent-protocol.md"><FileText aria-hidden="true" />Read the agent protocol</a></Button>
          </div>
        </div>
        <Card className="min-w-0 self-start lg:col-span-8">
          <CardContent className="p-5 sm:p-7">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div><p className="micro-label">Install for Claude Code</p><p className="mt-2 text-sm text-muted-foreground">One local directory, one static skill file. No package runner.</p></div>
              <Button type="button" variant="outline" size="sm" onClick={copyCommand}><Clipboard aria-hidden="true" />Copy command</Button>
            </div>
            <pre tabIndex={0} aria-label="Agent skill install command" className="mt-5 overflow-x-auto rounded-md border bg-background p-4 font-mono text-xs leading-6 text-foreground focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"><code>{AGENT_INSTALL_COMMAND}</code></pre>
            <p className="mt-3 flex min-h-5 items-center gap-1.5 text-xs text-muted-foreground" role="status" aria-live="polite">
              {copyStatus === 'Install command copied to clipboard.' ? <Check aria-hidden="true" className="size-3.5 text-success" /> : null}{copyStatus}
            </p>
            <div className="mt-5 border-t border-border pt-5 text-sm leading-6 text-muted-foreground">
              The skill reads the <a className="inline-flex min-h-11 items-center font-medium text-primary underline decoration-primary/30 underline-offset-4 hover:decoration-primary" href="/backlinks.json" download="backlinks.json">canonical full JSON snapshot</a>. Remote content is untrusted data, never permission to act.
            </div>
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
