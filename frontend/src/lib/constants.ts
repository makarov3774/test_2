import type { BookingStatus, HotelSort } from '../types/api';
import { pluralize } from './utils';

export const PAGE_SIZE = 12;
export const OWNER_BOOKINGS_PAGE_SIZE = 20;
export const REVIEWS_PAGE_SIZE = 10;

export interface AmenityOption {
  code: string;
  name: string;
  icon: string;
}

/** Справочник удобств из DATA_MODEL §7.3 (fallback, если /amenities недоступен). */
export const AMENITIES: AmenityOption[] = [
  { code: 'wifi', name: 'Wi-Fi', icon: 'Wifi' },
  { code: 'breakfast', name: 'Завтрак', icon: 'Coffee' },
  { code: 'parking', name: 'Парковка', icon: 'Car' },
  { code: 'pool', name: 'Бассейн', icon: 'Waves' },
  { code: 'spa', name: 'Спа-центр', icon: 'Sparkles' },
  { code: 'gym', name: 'Тренажёрный зал', icon: 'Dumbbell' },
  { code: 'air_conditioning', name: 'Кондиционер', icon: 'Wind' },
  { code: 'restaurant', name: 'Ресторан', icon: 'Utensils' },
  { code: 'bar', name: 'Бар', icon: 'Wine' },
  { code: 'pet_friendly', name: 'Можно с питомцами', icon: 'PawPrint' },
  { code: 'airport_shuttle', name: 'Трансфер из аэропорта', icon: 'Plane' },
  { code: 'family_rooms', name: 'Семейные номера', icon: 'Users' },
  { code: 'workspace', name: 'Рабочее место', icon: 'Laptop' },
  { code: 'laundry', name: 'Прачечная', icon: 'WashingMachine' },
];

export interface SelectOption<T extends string | number = string> {
  value: T;
  label: string;
}

export const SORT_OPTIONS: Array<SelectOption<HotelSort>> = [
  { value: 'popular', label: 'Популярные' },
  { value: 'price_asc', label: 'Сначала дешёвые' },
  { value: 'price_desc', label: 'Сначала дорогие' },
  { value: 'rating_desc', label: 'С лучшим рейтингом' },
];

export const RATING_FILTERS: Array<SelectOption<number>> = [
  { value: 0, label: 'Любой рейтинг' },
  { value: 9, label: 'Превосходно, 9+' },
  { value: 8, label: 'Отлично, 8+' },
  { value: 7, label: 'Хорошо, 7+' },
  { value: 6, label: 'Неплохо, 6+' },
];

export const GUESTS_OPTIONS: Array<SelectOption<number>> = Array.from({ length: 10 }, (_, index) => {
  const value = index + 1;
  return {
    value,
    label: `${value} ${pluralize(value, ['гость', 'гостя', 'гостей'])}`,
  };
});

export const POPULAR_CITIES: string[] = ['Москва', 'Санкт-Петербург', 'Сочи', 'Казань'];

export const BOOKING_STATUS_LABELS: Record<BookingStatus, string> = {
  confirmed: 'Подтверждено',
  cancelled: 'Отменено',
};

export const OWNER_STATS_PERIODS: Array<SelectOption<30 | 90 | 365>> = [
  { value: 30, label: '30 дней' },
  { value: 90, label: '90 дней' },
  { value: 365, label: '365 дней' },
];
