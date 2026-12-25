export type CopyResult = 'clipboard' | 'fallback' | 'unavailable';

export async function copyText(value: string): Promise<CopyResult> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(value);
      return 'clipboard';
    } catch {
      // Continue to the selection-based fallback below.
    }
  }

  const activeElement = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  const textarea = document.createElement('textarea');
  textarea.value = value;
  textarea.setAttribute('readonly', '');
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  textarea.style.pointerEvents = 'none';
  document.body.appendChild(textarea);
  textarea.focus();
  textarea.select();

  try {
    return document.execCommand?.('copy') ? 'fallback' : 'unavailable';
  } catch {
    return 'unavailable';
  } finally {
    textarea.remove();
    activeElement?.focus();
  }
}
