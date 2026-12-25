import { useState } from 'react';
import { Check, Clipboard, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { buildAgentPrompt, validatedSubmissionEntry, type AgentTarget } from '@/lib/agent-prompt';
import { copyText } from '@/lib/clipboard';
import type { LedgerKind, LedgerRecord } from '@/lib/ledger';

export type PromptSelection = { kind: LedgerKind; record: LedgerRecord };

function PromptForm({ selection }: { selection: PromptSelection }) {
  const [target, setTarget] = useState<AgentTarget>({ url: '', name: '', description: '' });
  const [prompt, setPrompt] = useState('');
  const [error, setError] = useState('');
  const [copyStatus, setCopyStatus] = useState('');
  const entry = validatedSubmissionEntry(selection.kind, selection.record);

  const update = (field: keyof AgentTarget, value: string) => {
    setTarget((current) => ({ ...current, [field]: value }));
    setPrompt('');
    setCopyStatus('');
  };

  const generate = (event: React.FormEvent) => {
    event.preventDefault();
    setError('');
    setCopyStatus('');
    try {
      setPrompt(buildAgentPrompt({ ...selection, target }));
    } catch (cause) {
      setPrompt('');
      setError(cause instanceof Error ? cause.message : 'Could not prepare the prompt.');
    }
  };

  const copy = async () => {
    const result = await copyText(prompt);
    setCopyStatus(result === 'unavailable'
      ? 'Clipboard unavailable. The prompt is selected; press Ctrl+C or Command+C to copy it manually.'
      : 'Prompt copied to clipboard.');
    if (result === 'unavailable') {
      const textarea = document.getElementById('agent-prompt-output');
      if (textarea instanceof HTMLTextAreaElement) {
        textarea.focus();
        textarea.select();
      }
    }
  };

  return (
    <>
      <div className="rounded-md border border-primary/20 bg-primary/[0.04] p-4 text-sm leading-6">
        <div className="flex items-start gap-3">
          <ShieldCheck aria-hidden="true" className="mt-1 size-4 shrink-0 text-primary" />
          <p><strong className="font-medium">{selection.record.host}</strong> · {selection.kind === 'candidate' ? 'Eligible candidate · Unmeasured · No score' : 'Measured record'}<br /><span className="text-muted-foreground">This prepares instructions only. It does not grant approval or submit anything.</span></p>
        </div>
      </div>
      <form onSubmit={generate} className="grid gap-4" autoComplete="off">
        <div className="grid gap-2">
          <label htmlFor="agent-target-url" className="text-sm font-medium">Target URL</label>
          <Input id="agent-target-url" type="url" inputMode="url" required placeholder="https://your-site.example" value={target.url} onChange={(event) => update('url', event.target.value)} />
        </div>
        <div className="grid gap-2 sm:grid-cols-2 sm:gap-4">
          <div className="grid gap-2">
            <label htmlFor="agent-display-name" className="text-sm font-medium">Display name</label>
            <Input id="agent-display-name" required maxLength={160} value={target.name} onChange={(event) => update('name', event.target.value)} />
          </div>
          <div className="grid gap-2">
            <span className="text-sm font-medium">Validated entry</span>
            <p className="flex min-h-11 items-center break-all rounded-md border bg-background px-3 py-2 font-mono text-xs text-muted-foreground">{entry ?? 'No valid HTTP(S) entry'}</p>
          </div>
        </div>
        <div className="grid gap-2">
          <label htmlFor="agent-description" className="text-sm font-medium">Description</label>
          <Textarea id="agent-description" required maxLength={1000} rows={3} placeholder="A concise, operator-approved description of your site." value={target.description} onChange={(event) => update('description', event.target.value)} />
        </div>
        {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
        <Button type="submit" className="w-full sm:w-fit sm:justify-self-end">Generate one-host prompt</Button>
      </form>
      {prompt ? (
        <div className="grid gap-3 border-t border-border pt-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label htmlFor="agent-prompt-output" className="text-sm font-medium">Prepared prompt</label>
            <Button type="button" variant="outline" size="sm" onClick={copy}><Clipboard aria-hidden="true" />Copy prompt</Button>
          </div>
          <Textarea id="agent-prompt-output" readOnly rows={14} value={prompt} onFocus={(event) => event.currentTarget.select()} className="font-mono text-xs leading-5" />
          <p className="flex min-h-5 items-center gap-1.5 text-xs text-muted-foreground" role="status" aria-live="polite">
            {copyStatus === 'Prompt copied to clipboard.' ? <Check aria-hidden="true" className="size-3.5 text-success" /> : null}{copyStatus}
          </p>
        </div>
      ) : null}
      <p className="text-xs leading-5 text-muted-foreground">Target details stay in this dialog’s memory and are discarded when it closes. Review the generated prompt before sending it to your agent.</p>
    </>
  );
}

export function AgentPromptDialog({ selection, onClose, returnFocus }: { selection: PromptSelection | null; onClose: () => void; returnFocus?: HTMLElement | null }) {
  return (
    <Dialog open={selection !== null} onOpenChange={(open) => { if (!open) onClose(); }}>
      {selection ? (
        <DialogContent onCloseAutoFocus={(event) => {
          event.preventDefault();
          returnFocus?.focus();
        }}>
          <DialogHeader>
            <DialogTitle>Prepare agent prompt</DialogTitle>
            <DialogDescription>Enter your own target details to create a deterministic, single-host prompt with explicit safety limits.</DialogDescription>
          </DialogHeader>
          <PromptForm key={`${selection.kind}-${selection.record.host}`} selection={selection} />
        </DialogContent>
      ) : null}
    </Dialog>
  );
}
