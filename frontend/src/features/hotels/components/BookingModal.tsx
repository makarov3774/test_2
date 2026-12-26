import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, LogIn, Minus, Plus } from 'lucide-react';
import { ApiError, getErrorMessage } from '../../../api/client';
import { Alert } from '../../../components/ui/Alert';
import { Button } from '../../../components/ui/Button';
import { Modal } from '../../../components/ui/Modal';
import { Price } from '../../../components/ui/Price';
import { useAuth } from '../../../context/AuthContext';
import { useToast } from '../../../context/ToastContext';
import { formatCurrency, formatDateRange, nightsBetween } from '../../../lib/format';
import { pluralize } from '../../../lib/utils';
import type { Booking, HotelDetail, RoomType } from '../../../types/api';
import { createBooking } from '../api';

export interface BookingModalProps {
  open: boolean;
  onClose: () => void;
  hotel: HotelDetail;
  room: RoomType | null;
  checkIn: string;
  checkOut: string;
  guests: number;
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

  const capacity = room ? Math.max(1, room.capacity) : 1;
  const requiredRooms = Math.max(1, Math.ceil(guests / capacity));
  const availableUnits = room?.available_units ?? 0;
  const maxRooms = Math.max(requiredRooms, availableUnits);
  const canFit = Boolean(room && availableUnits >= requiredRooms);

  const [roomsCount, setRoomsCount] = useState(requiredRooms);
  const [booking, setBooking] = useState<Booking | null>(null);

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
    mutation.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, room?.id, requiredRooms]);

  if (!room) {
    return null;
  }

  const nights = nightsBetween(checkIn, checkOut);
  const effectiveNights = Math.max(nights, 1);
  const totalPrice = room.price_per_night * effectiveNights * roomsCount;
  const pending = mutation.isPending;

  const handleLogin = () => {
    onClose();
    navigate('/login', { state: { from: location } });
  };

  const handleConfirm = () => {
    if (!canFit) {
      return;
    }
    mutation.mutate();
  };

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
        disabled={!canFit}
      >
        Забронировать
      </Button>
    </>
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
            <div className="booking-summary__row booking-summary__row--total">
              <span>
                Итого за {booking.nights}{' '}
                {pluralize(booking.nights, ['ночь', 'ночи', 'ночей'])}
              </span>
              <strong>{formatCurrency(booking.total_price)}</strong>
            </div>
          </div>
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

          <div className="booking-modal__price-list">
            <div className="booking-modal__price-row">
              <span>
                {formatCurrency(room.price_per_night)} × {effectiveNights}{' '}
                {pluralize(effectiveNights, ['ночь', 'ночи', 'ночей'])} × {roomsCount}{' '}
                {pluralize(roomsCount, ['номер', 'номера', 'номеров'])}
              </span>
              <span>{formatCurrency(totalPrice)}</span>
            </div>
            <div className="booking-modal__price-row booking-modal__price-row--total">
              <span>
                Итого за {effectiveNights}{' '}
                {pluralize(effectiveNights, ['ночь', 'ночи', 'ночей'])}
              </span>
              <Price value={totalPrice} size="lg" />
            </div>
          </div>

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
