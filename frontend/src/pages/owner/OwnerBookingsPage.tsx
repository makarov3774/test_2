import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarCheck } from 'lucide-react';
import { Alert } from '../../components/ui/Alert';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { EmptyState } from '../../components/ui/EmptyState';
import { ErrorState } from '../../components/ui/ErrorState';
import { Field } from '../../components/ui/Field';
import { Pagination } from '../../components/ui/Pagination';
import { Select } from '../../components/ui/Select';
import { Skeleton } from '../../components/ui/Skeleton';
import { useToast } from '../../context/ToastContext';
import { getErrorMessage } from '../../api/client';
import { BOOKING_STATUS_LABELS, OWNER_BOOKINGS_PAGE_SIZE } from '../../lib/constants';
import { formatCurrency, formatDateRange, formatDateTime } from '../../lib/format';
import { pluralize } from '../../lib/utils';
import type { BookingStatus, OwnerBooking } from '../../types/api';
import { OwnerShell } from '../../features/owner/OwnerShell';
import {
  cancelOwnerBooking,
  fetchOwnerBookings,
  fetchOwnerHotels,
  ownerKeys,
} from '../../features/owner/api';
import '../../features/owner/owner.css';

type StatusFilter = '' | BookingStatus;

function BookingsSkeleton() {
  return (
    <Card className="owner-bookings-skeleton" role="status" aria-label="Загрузка бронирований">
      {Array.from({ length: 5 }, (_, index) => (
        <div key={index} className="owner-bookings-skeleton__row">
          <Skeleton width={160} height={18} />
          <Skeleton width={180} height={18} />
          <Skeleton width={130} height={18} />
          <Skeleton width={100} height={18} />
          <Skeleton width={90} height={24} />
        </div>
      ))}
    </Card>
  );
}

export default function OwnerBookingsPage() {
  const queryClient = useQueryClient();
  const toast = useToast();

  const [hotelId, setHotelId] = useState('');
  const [status, setStatus] = useState<StatusFilter>('');
  const [page, setPage] = useState(1);
  const [cancelTarget, setCancelTarget] = useState<OwnerBooking | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const hotelsQuery = useQuery({
    queryKey: ownerKeys.hotels,
    queryFn: fetchOwnerHotels,
  });

  const numericHotelId = hotelId ? Number(hotelId) : undefined;
  const statusFilter = status || undefined;

  const bookingsQuery = useQuery({
    queryKey: ownerKeys.bookings({
      page,
      status: statusFilter,
      hotelId: numericHotelId,
      pageSize: OWNER_BOOKINGS_PAGE_SIZE,
    }),
    queryFn: () =>
      fetchOwnerBookings({
        page,
        page_size: OWNER_BOOKINGS_PAGE_SIZE,
        status: statusFilter,
        hotel_id: numericHotelId,
      }),
  });

  const cancelMutation = useMutation({
    mutationFn: (id: number) => cancelOwnerBooking(id, { status: 'cancelled' }),
    onSuccess: async () => {
      toast.success('Бронирование отменено');
      setCancelTarget(null);
      setActionError(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ownerKeys.bookingsAll }),
        queryClient.invalidateQueries({ queryKey: ownerKeys.statsAll }),
      ]);
    },
    onError: (error) => {
      setCancelTarget(null);
      const message = getErrorMessage(error);
      setActionError(message);
      toast.error(message);
    },
  });

  const handleHotelChange = (value: string) => {
    setHotelId(value);
    setPage(1);
  };

  const handleStatusChange = (value: string) => {
    setStatus(value as StatusFilter);
    setPage(1);
  };

  const resetFilters = () => {
    setHotelId('');
    setStatus('');
    setPage(1);
  };

  const hotels = hotelsQuery.data ?? [];
  const data = bookingsQuery.data;
  const bookings = data?.items ?? [];
  const hasFilters = Boolean(hotelId || status);

  return (
    <OwnerShell>
      <header className="owner-page-header">
        <div className="owner-page-header__titles">
          <span className="owner-eyebrow">Бронирования</span>
          <h1 className="owner-page-title">Бронирования</h1>
          <p className="owner-page-subtitle">
            Следите за бронированиями ваших отелей и отменяйте их при необходимости.
          </p>
        </div>
      </header>

      <Card className="owner-filters">
        <Field label="Отель" className="owner-filters__field">
          <Select value={hotelId} onChange={(event) => handleHotelChange(event.target.value)}>
            <option value="">Все отели</option>
            {hotels.map((hotel) => (
              <option key={hotel.id} value={String(hotel.id)}>
                {hotel.name}
              </option>
            ))}
          </Select>
        </Field>

        <Field label="Статус" className="owner-filters__field">
          <Select value={status} onChange={(event) => handleStatusChange(event.target.value)}>
            <option value="">Все</option>
            <option value="confirmed">Подтверждённые</option>
            <option value="cancelled">Отменённые</option>
          </Select>
        </Field>

        <div className="owner-filters__summary">
          {data ? (
            <span className="owner-bookings__total">
              Всего бронирований: <strong>{data.total}</strong>
            </span>
          ) : null}
          {hasFilters && (
            <Button variant="ghost" size="sm" onClick={resetFilters}>
              Сбросить фильтры
            </Button>
          )}
        </div>
      </Card>

      {actionError && (
        <Alert variant="error" title="Не удалось выполнить действие">
          {actionError}
        </Alert>
      )}

      {bookingsQuery.isLoading ? (
        <BookingsSkeleton />
      ) : bookingsQuery.isError ? (
        <Card>
          <ErrorState
            title="Не удалось загрузить бронирования"
            message={getErrorMessage(bookingsQuery.error)}
            onRetry={() => void bookingsQuery.refetch()}
          />
        </Card>
      ) : bookings.length === 0 ? (
        <Card>
          <EmptyState
            icon={CalendarCheck}
            title={hasFilters ? 'Бронирования не найдены' : 'Бронирований пока нет'}
            description={
              hasFilters
                ? 'Попробуйте выбрать другой отель или статус.'
                : 'Когда гости забронируют ваши отели, бронирования появятся здесь.'
            }
            action={
              hasFilters ? (
                <Button variant="secondary" onClick={resetFilters}>
                  Сбросить фильтры
                </Button>
              ) : undefined
            }
          />
        </Card>
      ) : (
        <>
          <Card flush className="owner-table-card">
            <div className="owner-table-wrap">
              <table className="owner-table owner-bookings__table">
                <thead>
                  <tr>
                    <th>Гость</th>
                    <th>Отель и категория</th>
                    <th>Даты и ночи</th>
                    <th>Гости / номера</th>
                    <th>Сумма</th>
                    <th>Статус</th>
                    <th>Создано</th>
                    <th>Действие</th>
                  </tr>
                </thead>
                <tbody>
                  {bookings.map((booking) => {
                    const nightsLabel = pluralize(booking.nights, ['ночь', 'ночи', 'ночей']);
                    return (
                      <tr key={booking.id}>
                        <td data-label="Гость">
                          <div className="owner-table__stack">
                            <strong>{booking.guest.full_name}</strong>
                            <span className="owner-table__muted">{booking.guest.email}</span>
                            {booking.guest.phone && (
                              <span className="owner-table__muted">{booking.guest.phone}</span>
                            )}
                          </div>
                        </td>
                        <td data-label="Отель и категория">
                          <div className="owner-table__stack">
                            <strong>{booking.hotel.name}</strong>
                            <span className="owner-table__muted">{booking.room_type.name}</span>
                            <span className="owner-table__code">Код: {booking.code}</span>
                          </div>
                        </td>
                        <td data-label="Даты и ночи">
                          <div className="owner-table__stack">
                            <span>{formatDateRange(booking.check_in, booking.check_out)}</span>
                            <span className="owner-table__muted">
                              {booking.nights} {nightsLabel}
                            </span>
                          </div>
                        </td>
                        <td data-label="Гости / номера">
                          <div className="owner-table__stack">
                            <span>
                              {booking.guests}{' '}
                              {pluralize(booking.guests, ['гость', 'гостя', 'гостей'])}
                            </span>
                            <span className="owner-table__muted">
                              {booking.rooms_count}{' '}
                              {pluralize(booking.rooms_count, ['номер', 'номера', 'номеров'])}
                            </span>
                          </div>
                        </td>
                        <td data-label="Сумма">
                          <span className="owner-table__price">
                            {formatCurrency(booking.total_price)}
                          </span>
                        </td>
                        <td data-label="Статус">
                          <Badge variant={booking.status === 'confirmed' ? 'success' : 'danger'}>
                            {BOOKING_STATUS_LABELS[booking.status]}
                          </Badge>
                        </td>
                        <td data-label="Создано">
                          <span className="owner-table__muted">
                            {formatDateTime(booking.created_at)}
                          </span>
                        </td>
                        <td data-label="Действие">
                          {booking.status === 'confirmed' ? (
                            <Button
                              variant="danger-ghost"
                              size="sm"
                              onClick={() => setCancelTarget(booking)}
                            >
                              Отменить
                            </Button>
                          ) : (
                            <span className="owner-table__muted">—</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>

          <div className="owner-bookings__footer">
            <span className="owner-bookings__total">
              Всего бронирований: <strong>{data?.total ?? bookings.length}</strong>
            </span>
            {data && (
              <Pagination page={data.page} pages={data.pages} onChange={setPage} />
            )}
          </div>
        </>
      )}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onClose={() => setCancelTarget(null)}
        onConfirm={() => {
          if (cancelTarget) {
            cancelMutation.mutate(cancelTarget.id);
          }
        }}
        title="Отменить бронирование?"
        description={
          cancelTarget
            ? `Бронирование ${cancelTarget.code} гостя ${cancelTarget.guest.full_name} будет отменено. Номера освободятся для других гостей.`
            : undefined
        }
        confirmLabel="Да, отменить"
        cancelLabel="Оставить"
        loading={cancelMutation.isPending}
      />
    </OwnerShell>
  );
}
