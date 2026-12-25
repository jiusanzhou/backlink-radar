import type { Locale } from '@/i18n/messages';

const ZH_LABELS: Record<string, string> = {
  category: '分类', status: '实测状态', rel: '链接属性', submit_entry: '提交入口',
  login: '登录要求', ai_related: 'AI 相关性', fee: '费用', directory: '目录',
  launch: '发布平台', profile: '个人资料', comment: '评论', email: '邮箱',
  public: '公开', free: '免费', free_upsell: '免费增值', paid: '付费',
  account: '需要账号', none: '无需登录', live: '有效', submitted: '已提交',
  dead: '无效', ok: '正常', blocked: '已阻止', error: '错误', yes: '是',
  no: '否', unknown: '未注明', dofollow: 'Dofollow', nofollow: 'Nofollow',
};

export function formatNumber(value: number, locale: Locale = 'en') {
  return new Intl.NumberFormat(locale === 'zh-CN' ? 'zh-CN' : 'en-US').format(value);
}

export function formatDate(value: string | null, locale: Locale = 'en') {
  if (!value) return locale === 'zh-CN' ? '未实测' : 'Not measured';
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return value;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) return value;
  return new Intl.DateTimeFormat(locale === 'zh-CN' ? 'zh-CN' : 'en-GB', {
    day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
  }).format(date);
}

export function formatLabel(value: string, locale: Locale = 'en') {
  if (!value) return locale === 'zh-CN' ? '未验证' : 'Unverified';
  if (locale === 'zh-CN') return ZH_LABELS[value] ?? value;
  return value
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}

export function formatPercent(part: number, total: number) {
  return total > 0 ? Math.round((part / total) * 100) : 0;
}

export function safeHttpUrl(value: string) {
  try {
    const url = new URL(value);
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : null;
  } catch {
    return null;
  }
}
