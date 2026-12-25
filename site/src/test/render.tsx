import { render, type RenderOptions } from '@testing-library/react';
import { LocaleProvider } from '@/i18n/locale';
import type { Locale } from '@/i18n/messages';

export function renderWithLocale(ui: React.ReactElement, locale: Locale = 'en', options?: RenderOptions) {
  return render(<LocaleProvider initialLocale={locale}>{ui}</LocaleProvider>, options);
}
