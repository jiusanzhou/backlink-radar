import { useEffect, useState } from 'react';
import { Check, Clipboard, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { LanguageSelect } from '@/components/language-select';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import {
  AgentPromptError,
  buildAgentPrompt,
  validatedSubmissionEntry,
  type AgentPromptErrorCode,
  type AgentTarget,
} from '@/lib/agent-prompt';
import { copyText, type CopyResult } from '@/lib/clipboard';
import type { LedgerKind, LedgerRecord } from '@/lib/ledger';
import { useI18n } from '@/i18n/locale';
import type { MessageKey } from '@/i18n/messages';

export type PromptSelection = { kind: LedgerKind; record: LedgerRecord };

type PromptFormError = AgentPromptErrorCode | 'generic';

const ERROR_KEYS: Record<PromptFormError, MessageKey> = {
  'invalid-target-url': 'prompt.errorInvalidUrl',
  'missing-name': 'prompt.errorName',
  'missing-description': 'prompt.errorDescription',
  'missing-entry': 'prompt.errorEntry',
  generic: 'prompt.errorGeneric',
};

function PromptForm({ selection }: { selection: PromptSelection }) {
  const { locale, t } = useI18n();
  const [target, setTarget] = useState<AgentTarget>({ url: '', name: '', description: '' });
  const [prompt, setPrompt] = useState('');
  const [error, setError] = useState<PromptFormError | null>(null);
  const [copyResult, setCopyResult] = useState<CopyResult | null>(null);
  const entry = validatedSubmissionEntry(selection.kind, selection.record);

  useEffect(() => {
    setPrompt('');
    setError(null);
    setCopyResult(null);
  }, [locale]);

  const update = (field: keyof AgentTarget, value: string) => {
    setTarget((current) => ({ ...current, [field]: value }));
    setPrompt('');
    setError(null);
    setCopyResult(null);
  };

  const generate = (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setCopyResult(null);
    try {
      setPrompt(buildAgentPrompt({ ...selection, target }, locale));
    } catch (cause) {
      setPrompt('');
      setError(cause instanceof AgentPromptError ? cause.code : 'generic');
    }
  };

  const copy = async () => {
    const result = await copyText(prompt);
    setCopyResult(result);
    if (result === 'unavailable') {
      const textarea = document.getElementById('agent-prompt-output');
      if (textarea instanceof HTMLTextAreaElement) {
        textarea.focus();
        textarea.select();
      }
    }
  };

  const copyMessage = copyResult === null ? '' : t(copyResult === 'unavailable' ? 'prompt.copyFallback' : 'prompt.copySuccess');

  return (
    <>
      <div className="rounded-md border border-primary/20 bg-primary/[0.04] p-4 text-sm leading-6">
        <div className="flex items-start gap-3">
          <ShieldCheck aria-hidden="true" className="mt-1 size-4 shrink-0 text-primary" />
          <p><strong className="font-medium">{selection.record.host}</strong> · {t(selection.kind === 'candidate' ? 'prompt.candidateKind' : 'prompt.measuredKind')}<br /><span className="text-muted-foreground">{t('prompt.notice')}</span></p>
        </div>
      </div>
      <form onSubmit={generate} className="grid gap-4" autoComplete="off">
        <div className="grid gap-2">
          <label htmlFor="agent-target-url" className="text-sm font-medium">{t('prompt.targetUrl')}</label>
          <Input id="agent-target-url" type="url" inputMode="url" required placeholder="https://your-site.example" value={target.url} onChange={(event) => update('url', event.target.value)} />
        </div>
        <div className="grid gap-2 sm:grid-cols-2 sm:gap-4">
          <div className="grid gap-2">
            <label htmlFor="agent-display-name" className="text-sm font-medium">{t('prompt.displayName')}</label>
            <Input id="agent-display-name" required maxLength={160} value={target.name} onChange={(event) => update('name', event.target.value)} />
          </div>
          <div className="grid gap-2">
            <span className="text-sm font-medium">{t('prompt.validatedEntry')}</span>
            <p className="flex min-h-11 items-center break-all rounded-md border bg-background px-3 py-2 font-mono text-xs text-muted-foreground">{entry ?? t('prompt.noEntry')}</p>
          </div>
        </div>
        <div className="grid gap-2">
          <label htmlFor="agent-description" className="text-sm font-medium">{t('prompt.targetDescription')}</label>
          <Textarea id="agent-description" required maxLength={1000} rows={3} placeholder={t('prompt.descriptionPlaceholder')} value={target.description} onChange={(event) => update('description', event.target.value)} />
        </div>
        {error ? <p role="alert" className="text-sm text-destructive">{t(ERROR_KEYS[error])}</p> : null}
        <Button type="submit" className="w-full sm:w-fit sm:justify-self-end">{t('prompt.generate')}</Button>
      </form>
      {prompt ? (
        <div className="grid gap-3 border-t border-border pt-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label htmlFor="agent-prompt-output" className="text-sm font-medium">{t('prompt.prepared')}</label>
            <Button type="button" variant="outline" size="sm" onClick={copy}><Clipboard aria-hidden="true" />{t('prompt.copy')}</Button>
          </div>
          <Textarea id="agent-prompt-output" readOnly rows={14} value={prompt} onFocus={(event) => event.currentTarget.select()} className="font-mono text-xs leading-5" />
          <p className="flex min-h-5 items-center gap-1.5 text-xs text-muted-foreground" role="status" aria-live="polite">
            {copyResult === 'clipboard' || copyResult === 'fallback' ? <Check aria-hidden="true" className="size-3.5 text-success" /> : null}{copyMessage}
          </p>
        </div>
      ) : null}
      <p className="text-xs leading-5 text-muted-foreground">{t('prompt.privacy')}</p>
    </>
  );
}

export function AgentPromptDialog({ selection, onClose, returnFocus }: { selection: PromptSelection | null; onClose: () => void; returnFocus?: HTMLElement | null }) {
  const { t } = useI18n();

  return (
    <Dialog open={selection !== null} onOpenChange={(open) => { if (!open) onClose(); }}>
      {selection ? (
        <DialogContent closeLabel={t('common.closeDialog')} onCloseAutoFocus={(event) => {
          event.preventDefault();
          returnFocus?.focus();
        }}>
          <div className="-mx-1 -mt-2 flex justify-end pr-8"><LanguageSelect /></div>
          <DialogHeader>
            <DialogTitle>{t('prompt.title')}</DialogTitle>
            <DialogDescription>{t('prompt.description')}</DialogDescription>
          </DialogHeader>
          <PromptForm key={`${selection.kind}-${selection.record.host}`} selection={selection} />
        </DialogContent>
      ) : null}
    </Dialog>
  );
}
