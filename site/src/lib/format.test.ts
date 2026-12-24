import { describe, expect, it } from 'vitest';
import { formatDate, formatLabel, formatPercent, safeHttpUrl } from './format';

describe('public display helpers', () => {
  it('keeps missing dates explicit instead of inventing today', () => {
    expect(formatDate(null)).toBe('Not measured');
    expect(formatDate('')).toBe('Not measured');
    expect(formatDate('2026-12-24')).toBe('24 Dec 2026');
  });

  it('uses zero for an empty denominator', () => {
    expect(formatPercent(0, 0)).toBe(0);
    expect(formatPercent(1, 4)).toBe(25);
  });

  it('labels empty measurements as unverified', () => {
    expect(formatLabel('')).toBe('Unverified');
    expect(formatLabel('free_upsell')).toBe('Free Upsell');
  });

  it.each([
    'javascript:alert(1)',
    'data:text/html,hello',
    'ftp://example.com/file',
    'not a url',
    '',
  ])('rejects a non-HTTP link: %s', (value) => {
    expect(safeHttpUrl(value)).toBeNull();
  });

  it('accepts only normalized HTTP(S) links', () => {
    expect(safeHttpUrl('https://example.com/path')).toBe('https://example.com/path');
    expect(safeHttpUrl('http://example.com')).toBe('http://example.com/');
  });
});
