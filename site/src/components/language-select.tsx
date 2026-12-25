import { Languages } from 'lucide-react';
import { useI18n } from '@/i18n/locale';
import type { Locale } from '@/i18n/messages';

export function LanguageSelect() {
  const { locale, setLocale, t } = useI18n();
  return (
    <label className="flex min-h-11 items-center gap-1.5 rounded-md px-1 text-muted-foreground focus-within:ring-2 focus-within:ring-ring">
      <Languages aria-hidden="true" className="size-4" />
      <select aria-label={t('common.language')} className="h-10 cursor-pointer rounded-md bg-background px-1 text-xs font-medium text-foreground outline-none" value={locale} onChange={(event) => setLocale(event.target.value as Locale)}>
        <option value="zh-CN">简体中文</option>
        <option value="en">English</option>
      </select>
    </label>
  );
}
