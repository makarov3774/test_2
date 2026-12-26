import type { Booking } from '../../types/api';
import type { BadgeVariant } from '../../components/ui/Badge';
import { todayISO } from '../../lib/format';

export type BookingFilter = 'all' | 'upcoming' | 'completed' | 'cancelled';

export function getBookingBucket(
  booking: Booking,
  today: string = todayISO(),
): Exclude<BookingFilter, 'all'> {
  if (booking.status === 'cancelled') {
    return 'cancelled';
  }
  if (booking.check_out <= today) {
    return 'completed';
  }
  return 'upcoming';
}

export interface BookingStatusMeta {
  label: string;
  variant: BadgeVariant;
}

export function getBookingStatusMeta(
  booking: Booking,
  today: string = todayISO(),
): BookingStatusMeta {
  if (booking.status === 'cancelled') {
    return { label: 'Отменено', variant: 'danger' };
  }
  if (booking.check_out <= today) {
    return { label: 'Проживание завершено', variant: 'neutral' };
  }
  return { label: 'Подтверждено', variant: 'success' };
}
