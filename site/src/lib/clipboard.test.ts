import { afterEach, describe, expect, it, vi } from 'vitest';
import { copyText } from './clipboard';

afterEach(() => {
  vi.restoreAllMocks();
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined });
});

describe('clipboard helper', () => {
  it('uses the async clipboard API when available', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } });
    expect(await copyText('hello')).toBe('clipboard');
    expect(writeText).toHaveBeenCalledWith('hello');
  });

  it('falls back to selection-based copying after clipboard denial', async () => {
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: vi.fn().mockRejectedValue(new Error('denied')) } });
    document.execCommand = vi.fn().mockReturnValue(true);
    expect(await copyText('fallback value')).toBe('fallback');
    expect(document.execCommand).toHaveBeenCalledWith('copy');
    expect(document.querySelector('textarea')).toBeNull();
  });

  it('honestly reports when neither clipboard path works', async () => {
    document.execCommand = vi.fn().mockReturnValue(false);
    expect(await copyText('manual copy required')).toBe('unavailable');
    expect(document.querySelector('textarea')).toBeNull();
  });
});
