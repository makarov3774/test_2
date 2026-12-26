/** Утилиты форматирования дат, денег и рейтинга (детерминированно, без зависимости от ICU). */

export interface CurrencyFormatOptions {
  /** Валюта ISO 4217, по умолчанию RUB. */
  currency?: string;
  minimumFractionDigits?: number;
  maximumFractionDigits?: number;
}

const CURRENCY_SYMBOLS: Record<string, string> = {
  RUB: '₽',
  USD: '$',
  EUR: '€',
};

const MONTHS_SHORT = [
  'янв.',
  'февр.',
  'мар.',
  'апр.',
  'мая',
  'июн.',
  'июл.',
  'авг.',
  'сент.',
  'окт.',
  'нояб.',
  'дек.',
] as const;

function isValidDate(date: Date): boolean {
  return !Number.isNaN(date.getTime());
}

/** Парсит дату API: `YYYY-MM-DD` как локальную дату, datetime — стандартным Date. */
export function parseApiDate(iso: string): Date {
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    const [year, month, day] = iso.split('-').map(Number);
    return new Date(year, month - 1, day);
  }
  return new Date(iso);
}

function parseDateOnlyUTC(iso: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    return null;
  }
  const [year, month, day] = iso.split('-').map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return isValidDate(date) ? date : null;
}

function groupThousands(value: string): string {
  return value.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
}

/**
 * Форматирует сумму в рублях: «12 500 ₽» (для целых — без копеек, для дробных — до 2 знаков).
 */
export function formatCurrency(value: number, opts: CurrencyFormatOptions = {}): string {
  const safeValue = Number.isFinite(value) ? value : 0;
  const currency = opts.currency ?? 'RUB';
  const rounded = Math.round((Math.abs(safeValue) + Number.EPSILON) * 100) / 100;
  const isWhole = Math.abs(rounded - Math.round(rounded)) < 1e-9;

  const minimumFractionDigits = opts.minimumFractionDigits ?? 0;
  const maximumFractionDigits = opts.maximumFractionDigits ?? (isWhole ? 0 : 2);
  const fractionDigits = Math.max(minimumFractionDigits, maximumFractionDigits);

  const fixed = rounded.toFixed(fractionDigits);
  const [intPart, fracPart] = fixed.split('.');
  const fraction = fracPart ? `,${fracPart}` : '';
  const symbol = CURRENCY_SYMBOLS[currency] ?? currency;
  const sign = safeValue < 0 ? '−' : '';

  return `${sign}${groupThousands(intPart)}${fraction} ${symbol}`;
}

/** «12 янв. 2027» */
export function formatDate(iso: string): string {
  if (!iso) {
    return '—';
  }
  const date = parseApiDate(iso);
  if (!isValidDate(date)) {
    return '—';
  }
  return `${date.getDate()} ${MONTHS_SHORT[date.getMonth()]} ${date.getFullYear()}`;
}

/** «28 дек.» или «28 дек. 2026» — дата ночи без сдвига часового пояса. */
export function formatPriceDate(iso: string, includeYear = false): string {
  if (!iso) {
    return '—';
  }
  const date = parseApiDate(iso);
  if (!isValidDate(date)) {
    return '—';
  }
  const day = date.getDate();
  const month = MONTHS_SHORT[date.getMonth()];
  return includeYear ? `${day} ${month} ${date.getFullYear()}` : `${day} ${month}`;
}

/** «12.01.2027» */
export function formatDateShort(iso: string): string {
  if (!iso) {
    return '—';
  }
  const date = parseApiDate(iso);
  if (!isValidDate(date)) {
    return '—';
  }
  const dd = String(date.getDate()).padStart(2, '0');
  const mm = String(date.getMonth() + 1).padStart(2, '0');
  const yyyy = date.getFullYear();
  return `${dd}.${mm}.${yyyy}`;
}

function formatDayMonth(iso: string): string {
  const date = parseApiDate(iso);
  if (!isValidDate(date)) {
    return '';
  }
  const dd = String(date.getDate()).padStart(2, '0');
  const mm = String(date.getMonth() + 1).padStart(2, '0');
  return `${dd}.${mm}`;
}

/**
 * Диапазон дат: «28.12 — 31.12.2026» в одном году,
 * «28.12.2026 — 03.01.2027» в разных годах.
 */
export function formatDateRange(checkIn: string, checkOut: string): string {
  if (!checkIn || !checkOut) {
    return '—';
  }
  const inDate = parseApiDate(checkIn);
  const outDate = parseApiDate(checkOut);
  if (!isValidDate(inDate) || !isValidDate(outDate)) {
    return '—';
  }
  if (inDate.getFullYear() === outDate.getFullYear()) {
    return `${formatDayMonth(checkIn)} — ${formatDateShort(checkOut)}`;
  }
  return `${formatDateShort(checkIn)} — ${formatDateShort(checkOut)}`;
}

/** «28.12.2026, 10:30» в локальном времени. */
export function formatDateTime(iso: string): string {
  if (!iso) {
    return '—';
  }
  const date = parseApiDate(iso);
  if (!isValidDate(date)) {
    return '—';
  }
  const dd = String(date.getDate()).padStart(2, '0');
  const mm = String(date.getMonth() + 1).padStart(2, '0');
  const yyyy = date.getFullYear();
  const hh = String(date.getHours()).padStart(2, '0');
  const min = String(date.getMinutes()).padStart(2, '0');
  return `${dd}.${mm}.${yyyy}, ${hh}:${min}`;
}

/** Локальная дата в формате `YYYY-MM-DD` (для `<input type="date">`). */
export function toISODate(date: Date): string {
  if (!isValidDate(date)) {
    return '';
  }
  const yyyy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, '0');
  const dd = String(date.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
}

/** Сегодняшняя дата UTC `YYYY-MM-DD` (совпадает с «сегодня» backend). */
export function todayISO(): string {
  return new Date().toISOString().slice(0, 10);
}

/** Прибавляет дни к дате `YYYY-MM-DD`. */
export function addDaysISO(iso: string, days: number): string {
  const date = parseDateOnlyUTC(iso);
  if (!date) {
    return '';
  }
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** Число ночей между датами; 0 при некорректных датах или отрицательной разнице. */
export function nightsBetween(checkIn: string, checkOut: string): number {
  const start = parseDateOnlyUTC(checkIn);
  const end = parseDateOnlyUTC(checkOut);
  if (!start || !end) {
    return 0;
  }
  const diff = Math.round((end.getTime() - start.getTime()) / 86_400_000);
  return Math.max(0, diff);
}

/** «9,2» — рейтинг с одним знаком и запятой. */
export function formatRating(rating: number): string {
  const safe = Number.isFinite(rating) ? rating : 0;
  return (Math.round(safe * 10) / 10).toFixed(1).replace('.', ',');
}
