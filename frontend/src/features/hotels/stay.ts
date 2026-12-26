import { addDaysISO, todayISO } from '../../lib/format';
import { clamp } from '../../lib/utils';

export const MAX_GUESTS = 10;

export interface StayQueryValues {
  check_in: string;
  check_out: string;
  guests: number;
}

/** Даты по умолчанию: заезд завтра, выезд через 3 дня, 2 гостя. */
export function getDefaultStay(): StayQueryValues {
  const today = todayISO();
  return {
    check_in: addDaysISO(today, 1),
    check_out: addDaysISO(today, 3),
    guests: 2,
  };
}

export function isValidISODate(value: string | null | undefined): value is string {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return false;
  }
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

export interface PartialStayInput {
  check_in?: string | null;
  check_out?: string | null;
  guests?: number | string | null;
}

export function parseGuests(raw: number | string | null | undefined, fallback = 2): number {
  if (raw === null || raw === undefined || raw === '') {
    return fallback;
  }
  const value = Number(raw);
  if (!Number.isFinite(value)) {
    return fallback;
  }
  return clamp(Math.trunc(value), 1, MAX_GUESTS);
}

/** Приводит даты/гостей к валидным значениям (подставляет значения по умолчанию). */
export function normalizeStay(input: PartialStayInput = {}): StayQueryValues {
  const defaults = getDefaultStay();
  const checkIn = isValidISODate(input.check_in) ? input.check_in : defaults.check_in;
  let checkOut = isValidISODate(input.check_out) ? input.check_out : defaults.check_out;
  if (checkOut <= checkIn) {
    checkOut = addDaysISO(checkIn, 1);
  }
  const guests = parseGuests(input.guests, defaults.guests);
  return { check_in: checkIn, check_out: checkOut, guests };
}

/** Минимальная допустимая дата выезда для выбранного заезда. */
export function minCheckoutFor(checkIn: string): string {
  if (!isValidISODate(checkIn)) {
    return addDaysISO(todayISO(), 1);
  }
  return addDaysISO(checkIn, 1);
}

/** Собирает query-строку для карточки отеля с датами и гостями. */
export function buildStayQueryString(stay: PartialStayInput): string {
  const params = new URLSearchParams();
  if (isValidISODate(stay.check_in)) {
    params.set('check_in', stay.check_in);
  }
  if (isValidISODate(stay.check_out)) {
    params.set('check_out', stay.check_out);
  }
  if (stay.guests !== undefined && stay.guests !== null && stay.guests !== '') {
    params.set('guests', String(parseGuests(stay.guests)));
  }
  return params.toString();
}
