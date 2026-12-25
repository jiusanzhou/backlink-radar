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

  it('localizes known labels and preserves unknown source tokens', () => {
    expect(formatDate(null, 'zh-CN')).toBe('未实测');
    expect(formatDate('2026-12-24', 'zh-CN')).toBe('2026年12月24日');
    expect(formatDate('2026-02-31', 'zh-CN')).toBe('2026-02-31');
    expect(formatLabel('free_upsell', 'zh-CN')).toBe('免费增值');
    expect(formatLabel('live', 'zh-CN')).toBe('有效');
    expect(formatLabel('', 'zh-CN')).toBe('未验证');
    expect(formatLabel('upstream_custom_token', 'zh-CN')).toBe('upstream_custom_token');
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
