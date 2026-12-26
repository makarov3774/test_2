import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, LogIn, Minus, Plus } from 'lucide-react';
import { ApiError, getErrorMessage } from '../../../api/client';
import { Alert } from '../../../components/ui/Alert';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { Field } from '../../../components/ui/Field';
import { Input } from '../../../components/ui/Input';
import { Modal } from '../../../components/ui/Modal';
import { Skeleton } from '../../../components/ui/Skeleton';
import { Spinner } from '../../../components/ui/Spinner';
import { useAuth } from '../../../context/AuthContext';
import { useToast } from '../../../context/ToastContext';
import { formatCurrency, formatDateRange, nightsBetween } from '../../../lib/format';
import { pluralize } from '../../../lib/utils';
import type { Booking, HotelDetail, RoomType } from '../../../types/api';
import { PriceBreakdown } from '../../pricing';
import { createBooking, getPriceQuote } from '../api';

export interface BookingModalProps {
  open: boolean;
  onClose: () => void;
  hotel: HotelDetail;
  room: RoomType | null;
  checkIn: string;
  checkOut: string;
  guests: number;
}

function normalizePromo(value: string): string {
  return value.trim().toUpperCase();
}

function isPromoQuoteError(error: unknown, message: string): boolean {
  if (message.toLowerCase().includes('промокод')) {
    return true;
  }
  return error instanceof ApiError && [400, 404, 409].includes(error.status);
}

export function BookingModal({
  open,
  onClose,
  hotel,
  room,
  checkIn,
  checkOut,
  guests,
}: BookingModalProps) {
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated } = useAuth();
  const toast = useToast();
  const queryClient = useQueryClient();

  const nights = nightsBetween(checkIn, checkOut);
  const hasValidDates = nights > 0;

  const capacity = room ? Math.max(1, room.capacity) : 1;
  const requiredRooms = Math.max(1, Math.ceil(guests / capacity));
  const availableUnits = room?.available_units ?? 0;
  const maxRooms = Math.max(requiredRooms, availableUnits);
  const canFit = Boolean(room && availableUnits >= requiredRooms);

  const [roomsCount, setRoomsCount] = useState(requiredRooms);
  const [booking, setBooking] = useState<Booking | null>(null);
  const [promoInput, setPromoInput] = useState('');
  const [appliedPromo, setAppliedPromo] = useState('');

  const roomId = room?.id ?? 0;

  const quoteQuery = useQuery({
    queryKey: ['price-quote', roomId, checkIn, checkOut, roomsCount, appliedPromo || null],
    queryFn: () => {
      if (!room) {
        throw new Error('Категория номера не выбрана');
      }
      return getPriceQuote(room.id, {
        check_in: checkIn,
        check_out: checkOut,
        rooms_count: roomsCount,
        promo_code: appliedPromo || undefined,
      });
    },
    enabled: open && Boolean(room) && hasValidDates && !booking,
    staleTime: 0,
    refetchOnWindowFocus: false,
    retry: false,
  });

  const mutation = useMutation({
    mutationFn: () => {
      if (!room) {
        throw new Error('Категория номера не выбрана');
      }
      return createBooking({
        room_type_id: room.id,
        check_in: checkIn,
        check_out: checkOut,
        guests,
        rooms_count: roomsCount,
        promo_code: appliedPromo || undefined,
      });
    },
    onSuccess: (created) => {
      setBooking(created);
      queryClient.invalidateQueries({ queryKey: ['bookings'] });
      queryClient.invalidateQueries({ queryKey: ['hotel', hotel.id] });
      queryClient.invalidateQueries({ queryKey: ['hotels'] });
      toast.success('Бронирование подтверждено');
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        queryClient.invalidateQueries({ queryKey: ['hotel', hotel.id] });
        queryClient.invalidateQueries({ queryKey: ['hotels'] });
      }
    },
  });

  useEffect(() => {
    if (!open) {
      return;
    }
    setRoomsCount(requiredRooms);
    setBooking(null);
    setPromoInput('');
    setAppliedPromo('');
    mutation.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, room?.id, requiredRooms]);

  if (!room) {
    return null;
  }

  const pending = mutation.isPending;
  const quote = quoteQuery.data;
  const quoteError = quoteQuery.isError ? quoteQuery.error : null;
  const quoteErrorMessage = quoteError ? getErrorMessage(quoteError) : null;
  const promoError = Boolean(
    appliedPromo && quoteError && isPromoQuoteError(quoteError, quoteErrorMessage ?? ''),
  );
  const quoteReady = Boolean(
    quote && quoteQuery.isSuccess && !quoteQuery.isFetching && !quoteQuery.isError,
  );
  const quoteLoading = !booking && hasValidDates && !quoteQuery.isError && !quoteReady;
  const canConfirm = canFit && quoteReady && !pending && !booking;

  const handleLogin = () => {
    onClose();
    navigate('/login', { state: { from: location } });
  };

  const handlePromoInputChange = (value: string) => {
    setPromoInput(value);
    if (appliedPromo && normalizePromo(value) !== appliedPromo) {
      setAppliedPromo('');
    }
  };

  const handleApplyPromo = () => {
    const normalized = normalizePromo(promoInput);
    if (!normalized) {
      return;
    }
    setPromoInput(normalized);
    setAppliedPromo(normalized);
  };

  const handleClearPromo = () => {
    setPromoInput('');
    setAppliedPromo('');
  };

  const handleConfirm = () => {
    if (!canConfirm) {
      return;
    }
    mutation.mutate();
  };

  const bookingDailyPrices = booking?.daily_prices ?? [];
  const bookingDiscount = booking?.discount_amount ?? 0;
  const bookingPromo = booking?.promo_code ?? null;
  const bookingHasPromoInfo = bookingDiscount > 0 || Boolean(bookingPromo);

  const footer = booking ? (
    <>
      <Button
        variant="secondary"
        onClick={() => {
          onClose();
          navigate('/account/bookings');
        }}
      >
        Мои бронирования
      </Button>
      <Button variant="primary" onClick={onClose}>
        Отлично
      </Button>
    </>
  ) : !isAuthenticated ? (
    <Button variant="primary" icon={LogIn} block onClick={handleLogin}>
      Войти и забронировать
    </Button>
  ) : (
    <>
      <Button variant="secondary" onClick={onClose} disabled={pending}>
        Отмена
      </Button>
      <Button
        variant="primary"
        onClick={handleConfirm}
        loading={pending}
        disabled={!canConfirm}
      >
        Забронировать
      </Button>
    </>
  );

  const hasSeasonalPrices = Boolean(
    quote &&
      (quote.seasonal_adjustment !== 0 ||
        quote.daily_prices.some((day) => day.seasonal_price_id != null)),
  );

  return (
    <Modal
      open={open}
      onClose={pending ? () => undefined : onClose}
      title="Бронирование"
      size="md"
      closeOnOverlay={!pending}
      footer={footer}
    >
      {booking ? (
        <div className="booking-success">
          <div className="booking-success__icon" aria-hidden="true">
            <CheckCircle2 size={40} />
          </div>
          <h3 className="booking-success__title">Бронирование подтверждено</h3>
          <p className="booking-success__code">
            Код бронирования: <strong>{booking.code}</strong>
          </p>
          <div className="booking-summary__card">
            <strong>{hotel.name}</strong>
            <span>{room.name}</span>
            <span>{formatDateRange(checkIn, checkOut)}</span>
            <span>
              {guests} {pluralize(guests, ['гость', 'гостя', 'гостей'])} · {booking.rooms_count}{' '}
              {pluralize(booking.rooms_count, ['номер', 'номера', 'номеров'])}
            </span>
            {bookingHasPromoInfo && (
              <div className="booking-summary__promo">
                {bookingPromo && <span>Промокод: {bookingPromo}</span>}
                {bookingDiscount > 0 && (
                  <span>Скидка: {formatCurrency(bookingDiscount)}</span>
                )}
              </div>
            )}
            <div className="booking-summary__row booking-summary__row--total">
              <span>
                Итого за {booking.nights}{' '}
                {pluralize(booking.nights, ['ночь', 'ночи', 'ночей'])}
              </span>
              <strong>{formatCurrency(booking.total_price)}</strong>
            </div>
          </div>
          {bookingDailyPrices.length > 0 && (
            <div className="booking-success__breakdown">
              <PriceBreakdown
                compact
                dailyPrices={bookingDailyPrices}
                roomsCount={booking.rooms_count}
                subtotal={booking.subtotal ?? booking.total_price + bookingDiscount}
                totalPrice={booking.total_price}
                discountAmount={bookingDiscount}
                promoCode={bookingPromo}
                baseSubtotal={booking.base_subtotal}
                seasonalAdjustment={
                  booking.subtotal !== undefined && booking.base_subtotal !== undefined
                    ? booking.subtotal - booking.base_subtotal
                    : undefined
                }
              />
            </div>
          )}
        </div>
      ) : (
        <div className="booking-modal">
          <div className="booking-summary__card">
            <strong>{hotel.name}</strong>
            <span className="booking-modal__room">{room.name}</span>
            <span>{formatDateRange(checkIn, checkOut)}</span>
            <span>
              {guests} {pluralize(guests, ['гость', 'гостя', 'гостей'])}
            </span>
          </div>

          <div className="booking-modal__row">
            <div>
              <div className="booking-modal__label">Количество номеров</div>
              <div className="booking-modal__sublabel">
                Минимум {requiredRooms} {pluralize(requiredRooms, ['номер', 'номера', 'номеров'])} для
                размещения гостей
              </div>
            </div>
            <div className="stepper" aria-label="Количество номеров">
              <button
                type="button"
                className="stepper__btn"
                aria-label="Уменьшить количество номеров"
                disabled={pending || !canFit || roomsCount <= requiredRooms}
                onClick={() => setRoomsCount((value) => Math.max(requiredRooms, value - 1))}
              >
                <Minus size={16} aria-hidden="true" />
              </button>
              <span className="stepper__value" aria-live="polite">
                {roomsCount}
              </span>
              <button
                type="button"
                className="stepper__btn"
                aria-label="Увеличить количество номеров"
                disabled={pending || !canFit || roomsCount >= maxRooms}
                onClick={() => setRoomsCount((value) => Math.min(maxRooms, value + 1))}
              >
                <Plus size={16} aria-hidden="true" />
              </button>
            </div>
          </div>

          {!canFit && (
            <Alert variant="error">
              На выбранные даты не хватает номеров этой категории для размещения гостей.
              Выберите другую категорию или измените даты.
            </Alert>
          )}

          {!hasValidDates && (
            <Alert variant="error">
              Выберите корректные даты заезда и выезда, чтобы рассчитать стоимость.
            </Alert>
          )}

          <div className="booking-modal__promo">
            <Field
              label="Промокод"
              error={promoError ? quoteErrorMessage : undefined}
            >
              <div className="booking-modal__promo-controls">
                <Input
                  value={promoInput}
                  onChange={(event) => handlePromoInputChange(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') {
                      event.preventDefault();
                      handleApplyPromo();
                    }
                  }}
                  placeholder="Например, NEWYEAR10"
                  autoComplete="off"
                  spellCheck={false}
                  maxLength={32}
                  disabled={pending}
                  className="booking-modal__promo-input"
                />
                <Button
                  variant="secondary"
                  onClick={handleApplyPromo}
                  disabled={
                    pending ||
                    !promoInput.trim() ||
                    normalizePromo(promoInput) === appliedPromo
                  }
                >
                  Применить
                </Button>
                {appliedPromo && (
                  <Button
                    variant="ghost"
                    onClick={handleClearPromo}
                    disabled={pending}
                    aria-label="Убрать промокод"
                  >
                    Убрать
                  </Button>
                )}
              </div>
            </Field>
            {appliedPromo && (
              <p className="booking-modal__promo-applied" role="status">
                <Badge variant="success">Промокод применён</Badge>
                <strong>{appliedPromo}</strong>
              </p>
            )}
          </div>

          {quoteLoading && (
            <div
              className="booking-modal__quote-loading"
              role="status"
              aria-busy="true"
              aria-label="Расчёт стоимости"
            >
              <div className="booking-modal__loading-row">
                <Spinner size="sm" label="Расчёт стоимости" />
                <span>Рассчитываем стоимость…</span>
              </div>
              <Skeleton width="55%" height={16} />
              <Skeleton width="40%" height={16} />
              <Skeleton height={96} />
            </div>
          )}

          {quoteError && !promoError && (
            <Alert variant="error">{quoteErrorMessage}</Alert>
          )}

          {quoteReady && quote && (
            <div className="booking-modal__quote">
              <div className="booking-modal__quote-meta">
                <Badge variant={hasSeasonalPrices ? 'accent' : 'neutral'}>
                  {hasSeasonalPrices
                    ? 'Сезонные цены учтены'
                    : 'Цена с учётом сезонных цен'}
                </Badge>
              </div>
              <PriceBreakdown
                dailyPrices={quote.daily_prices}
                roomsCount={roomsCount}
                subtotal={quote.subtotal}
                totalPrice={quote.total_price}
                discountAmount={quote.discount_amount}
                promoCode={quote.promo?.code ?? null}
                baseSubtotal={quote.base_subtotal}
                seasonalAdjustment={quote.seasonal_adjustment}
              />
            </div>
          )}

          <p className="booking-modal__note">Бесплатная отмена бронирования</p>

          {!isAuthenticated && (
            <Alert variant="info">
              Войдите в аккаунт, чтобы завершить бронирование. Мы вернём вас на эту страницу.
            </Alert>
          )}

          {mutation.isError && (
            <Alert variant="error">{getErrorMessage(mutation.error)}</Alert>
          )}
        </div>
      )}
    </Modal>
  );
}
