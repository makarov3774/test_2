/** Общие утилиты StayHub. */

/** Склеивает классы, пропуская falsy-значения. */
export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(' ');
}

/** Инициалы для аватара: «Иван Петров» → «ИП». */
export function getInitials(name: string): string {
  const parts = name
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length === 0) {
    return '';
  }
  const first = parts[0][0] ?? '';
  const second = parts.length > 1 ? (parts[parts.length - 1][0] ?? '') : '';
  return `${first}${second}`.toUpperCase();
}

export type PluralForms = readonly [string, string, string];

/** Русское склонение: pluralize(2, ['ночь', 'ночи', 'ночей']) → «ночи». */
export function pluralize(n: number, forms: PluralForms): string {
  const abs = Math.abs(Math.trunc(n)) % 100;
  const last = abs % 10;
  if (abs > 10 && abs < 20) {
    return forms[2];
  }
  if (last > 1 && last < 5) {
    return forms[1];
  }
  if (last === 1) {
    return forms[0];
  }
  return forms[2];
}

/** Текстовая оценка 10-балльного рейтинга. */
export function ratingLabel(score: number): string {
  if (score >= 9) {
    return 'Превосходно';
  }
  if (score >= 8) {
    return 'Отлично';
  }
  if (score >= 7) {
    return 'Хорошо';
  }
  if (score >= 6) {
    return 'Неплохо';
  }
  return 'Удовлетворительно';
}

/** Ограничивает число диапазоном [min, max]. */
export function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

/** Безопасный внутренний путь для редиректа после входа (не `//` и не внешний URL). */
export function getSafeRedirectPath(next: string | null | undefined, fallback = '/'): string {
  if (!next) {
    return fallback;
  }
  const trimmed = next.trim();
  if (!trimmed.startsWith('/') || trimmed.startsWith('//')) {
    return fallback;
  }
  return trimmed;
}
