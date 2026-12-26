import { useId, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Building2,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  MapPin,
  MessageSquarePlus,
  Tag,
  XCircle,
} from 'lucide-react';
import type { Booking } from '../../types/api';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Price } from '../../components/ui/Price';
import { PriceBreakdown } from '../pricing';
import { formatCurrency, formatDate, formatDateShort } from '../../lib/format';
import { pluralize } from '../../lib/utils';
import { getBookingStatusMeta } from './status';

export interface BookingCardProps {
  booking: Booking;
  today?: string;
  onCancel: (booking: Booking) => void;
  onReview: (booking: Booking) => void;
}

export function BookingCard({ booking, today, onCancel, onReview }: BookingCardProps) {
  const { hotel, room_type: roomType } = booking;
  const status = getBookingStatusMeta(booking, today);
  const canShowReviewButton = booking.status === 'confirmed' && booking.can_review;

  const breakdownId = useId();
  const [detailsOpen, setDetailsOpen] = useState(false);

  const subtotal = booking.subtotal ?? booking.total_price;
  const discountAmount = booking.discount_amount ?? 0;
  const dailyPrices = booking.daily_prices ?? [];
  const promoCode = booking.promo_code ?? null;
  const trimmedPromoCode = promoCode?.trim() ?? '';
  const hasDiscount = discountAmount > 0;
  const hasPromo = trimmedPromoCode.length > 0;
  const hasBreakdown = dailyPrices.length > 0 || hasDiscount || hasPromo;
  const promoLabel = hasPromo
    ? hasDiscount
      ? `Промокод: ${trimmedPromoCode} · скидка ${formatCurrency(discountAmount)}`
      : `Промокод: ${trimmedPromoCode}`
    : hasDiscount
      ? `Скидка ${formatCurrency(discountAmount)}`
      : null;

  return (
    <Card flush className="booking-card">
      <div className="booking-card__media">
        {hotel.primary_photo ? (
          <img
            src={hotel.primary_photo}
            alt={`Отель «${hotel.name}»`}
            className="booking-card__photo"
            loading="lazy"
          />
        ) : (
          <div
            className="booking-card__photo-placeholder"
            role="img"
            aria-label={`Фото отеля «${hotel.name}» недоступно`}
          >
            <Building2 size={34} aria-hidden="true" />
          </div>
        )}
      </div>

      <div className="booking-card__body">
        <div className="booking-card__head">
          <div className="booking-card__heading">
            <h2 className="booking-card__title">
              <Link to={`/hotels/${hotel.id}`}>{hotel.name}</Link>
            </h2>
            <p className="booking-card__location">
              <MapPin size={15} aria-hidden="true" />
              <span>
                {hotel.city}, {hotel.address}
              </span>
            </p>
            <p className="booking-card__room">
              Категория «{roomType.name}» · {roomType.beds}
            </p>
          </div>
          <div className="booking-card__badges">
            <Badge variant={status.variant}>{status.label}</Badge>
            <span className="booking-card__code">Код брони: {booking.code}</span>
          </div>
        </div>

        <dl className="booking-card__facts">
          <div className="booking-card__fact">
            <dt>Заезд</dt>
            <dd>{formatDateShort(booking.check_in)}</dd>
          </div>
          <div className="booking-card__fact">
            <dt>Выезд</dt>
            <dd>{formatDateShort(booking.check_out)}</dd>
          </div>
          <div className="booking-card__fact">
            <dt>Ночи</dt>
            <dd>
              {booking.nights} {pluralize(booking.nights, ['ночь', 'ночи', 'ночей'])}
            </dd>
          </div>
          <div className="booking-card__fact">
            <dt>Гости</dt>
            <dd>
              {booking.guests} {pluralize(booking.guests, ['гость', 'гостя', 'гостей'])}
            </dd>
          </div>
          <div className="booking-card__fact">
            <dt>Номеров</dt>
            <dd>
              {booking.rooms_count}{' '}
              {pluralize(booking.rooms_count, ['номер', 'номера', 'номеров'])}
            </dd>
          </div>
        </dl>

        <div className="booking-card__footer">
          <div className="booking-card__price">
            <span className="booking-card__price-label">
              Итого за {booking.nights} {pluralize(booking.nights, ['ночь', 'ночи', 'ночей'])}
            </span>
            <Price value={booking.total_price} />
          </div>

          <div className="booking-card__actions">
            {booking.status === 'confirmed' && (
              <Button
                variant="danger-ghost"
                size="sm"
                icon={XCircle}
                onClick={() => onCancel(booking)}
              >
                Отменить бронирование
              </Button>
            )}

            {canShowReviewButton && (
              <Button
                variant="primary"
                size="sm"
                icon={MessageSquarePlus}
                onClick={() => onReview(booking)}
              >
                Оставить отзыв
              </Button>
            )}

            {booking.review_id !== null && (
              <div className="booking-card__reviewed">
                <Badge variant="success" icon={CheckCircle2}>
                  Отзыв оставлен
                </Badge>
                <Link to={`/hotels/${hotel.id}`} className="booking-card__hotel-link">
                  Перейти к отелю
                </Link>
              </div>
            )}
          </div>
        </div>

        {(promoLabel || hasBreakdown) && (
          <div className="booking-card__pricing">
            {promoLabel && (
              <p className="booking-card__promo">
                <Tag size={14} aria-hidden="true" />
                <span>{promoLabel}</span>
              </p>
            )}

            {hasBreakdown && (
              <Button
                variant="ghost"
                size="sm"
                className="booking-card__details-toggle"
                iconRight={detailsOpen ? ChevronUp : ChevronDown}
                aria-expanded={detailsOpen}
                aria-controls={breakdownId}
                onClick={() => setDetailsOpen((open) => !open)}
              >
                Детализация стоимости
              </Button>
            )}

            {hasBreakdown && detailsOpen && (
              <div id={breakdownId} className="booking-card__breakdown">
                <PriceBreakdown
                  compact
                  dailyPrices={dailyPrices}
                  roomsCount={booking.rooms_count}
                  subtotal={subtotal}
                  totalPrice={booking.total_price}
                  discountAmount={discountAmount}
                  promoCode={promoCode}
                  baseSubtotal={booking.base_subtotal}
                />
              </div>
            )}
          </div>
        )}

        <p className="booking-card__created">
          <CalendarDays size={14} aria-hidden="true" />
          Создано: {formatDate(booking.created_at)}
        </p>
      </div>
    </Card>
  );
}
