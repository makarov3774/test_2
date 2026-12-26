import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarX2, Hotel, RotateCcw } from 'lucide-react';
import { apiClient, getErrorMessage } from '../api/client';
import { AccountNav } from '../components/layout/AccountNav';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { ConfirmDialog } from '../components/ui/ConfirmDialog';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { Skeleton } from '../components/ui/Skeleton';
import { Tabs, type TabItem } from '../components/ui/Tabs';
import { useToast } from '../context/ToastContext';
import type { Booking } from '../types/api';
import { todayISO } from '../lib/format';
import { BookingCard } from '../features/bookings/BookingCard';
import { getBookingBucket, type BookingFilter } from '../features/bookings/status';
import { ReviewModal } from '../features/reviews/ReviewModal';
import '../features/bookings/bookings.css';

function BookingsSkeleton() {
  return (
    <div className="bookings-list" aria-busy="true" aria-label="Загрузка бронирований">
      {[0, 1, 2].map((index) => (
        <Card flush key={index} className="booking-skeleton">
          <Skeleton className="booking-skeleton__media" height="100%" />
          <div className="booking-skeleton__body">
            <Skeleton width="55%" height={22} />
            <Skeleton width="40%" height={14} />
            <Skeleton height={64} />
            <div className="booking-skeleton__row">
              <Skeleton width={120} height={36} />
              <Skeleton width={150} height={36} />
            </div>
          </div>
        </Card>
      ))}
    </div>
  );
}

export default function BookingsPage() {
  const toast = useToast();
  const queryClient = useQueryClient();

  const [filter, setFilter] = useState<BookingFilter>('all');
  const [cancelTarget, setCancelTarget] = useState<Booking | null>(null);
  const [reviewTarget, setReviewTarget] = useState<Booking | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const bookingsQuery = useQuery({
    queryKey: ['bookings'],
    queryFn: () => apiClient.get<Booking[]>('/bookings'),
  });

  const cancelMutation = useMutation({
    mutationFn: (bookingId: number) => apiClient.post<Booking>(`/bookings/${bookingId}/cancel`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['bookings'] });
      queryClient.invalidateQueries({ queryKey: ['owner-stats'] });
      toast.success('Бронирование отменено');
      setCancelTarget(null);
      setActionError(null);
    },
    onError: (error) => {
      const message = getErrorMessage(error);
      setActionError(message);
      toast.error(message);
      setCancelTarget(null);
    },
  });

  const bookings = bookingsQuery.data ?? [];
  const today = todayISO();

  const counts: Record<BookingFilter, number> = {
    all: bookings.length,
    upcoming: 0,
    completed: 0,
    cancelled: 0,
  };
  for (const booking of bookings) {
    counts[getBookingBucket(booking, today)] += 1;
  }

  const tabs: TabItem[] = [
    { id: 'all', label: 'Все', count: counts.all },
    { id: 'upcoming', label: 'Предстоящие', count: counts.upcoming },
    { id: 'completed', label: 'Завершённые', count: counts.completed },
    { id: 'cancelled', label: 'Отменённые', count: counts.cancelled },
  ];

  const visibleBookings =
    filter === 'all'
      ? bookings
      : bookings.filter((booking) => getBookingBucket(booking, today) === filter);

  const handleConfirmCancel = () => {
    if (!cancelTarget) {
      return;
    }
    cancelMutation.mutate(cancelTarget.id);
  };

  return (
    <div className="page container account-page">
      <div className="account-page__head">
        <span className="account-page__eyebrow">Личный кабинет</span>
        <h1 className="account-page__title">Мои бронирования</h1>
        <p className="account-page__subtitle">
          Следите за предстоящими поездками, отменяйте брони и делитесь впечатлениями об отелях.
        </p>
      </div>

      <AccountNav />

      {actionError && (
        <Alert variant="error" role="alert" className="bookings-action-error">
          {actionError}
        </Alert>
      )}

      <div className="bookings-toolbar">
        <Tabs
          tabs={tabs}
          value={filter}
          onChange={(next) => setFilter(next as BookingFilter)}
          ariaLabel="Фильтр бронирований по статусу"
          variant="pill"
        />
      </div>

      {bookingsQuery.isLoading ? (
        <BookingsSkeleton />
      ) : bookingsQuery.isError ? (
        <div className="bookings-error">
          <ErrorState
            title="Не удалось загрузить бронирования"
            message={getErrorMessage(bookingsQuery.error)}
            onRetry={() => {
              void bookingsQuery.refetch();
            }}
          />
        </div>
      ) : bookings.length === 0 ? (
        <div className="bookings-empty">
          <EmptyState
            icon={Hotel}
            title="У вас пока нет бронирований"
            description="Найдите отель и забронируйте номер за пару минут."
            action={
              <Link to="/search" className="btn btn--primary">
                Найти отель
              </Link>
            }
          />
        </div>
      ) : visibleBookings.length === 0 ? (
        <div className="bookings-empty">
          <EmptyState
            icon={CalendarX2}
            title="В этом разделе бронирований нет"
            description="Выберите другой фильтр, чтобы увидеть остальные поездки."
            action={
              <Button
                variant="secondary"
                icon={RotateCcw}
                onClick={() => setFilter('all')}
              >
                Показать все
              </Button>
            }
          />
        </div>
      ) : (
        <div className="bookings-list">
          {visibleBookings.map((booking) => (
            <BookingCard
              key={booking.id}
              booking={booking}
              today={today}
              onCancel={(target) => {
                setActionError(null);
                setCancelTarget(target);
              }}
              onReview={setReviewTarget}
            />
          ))}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        onClose={() => {
          if (!cancelMutation.isPending) {
            setCancelTarget(null);
          }
        }}
        onConfirm={handleConfirmCancel}
        title="Отменить бронирование?"
        description="Отмена бесплатна. Номер освободится для других гостей."
        confirmLabel="Да, отменить"
        cancelLabel="Оставить"
        variant="danger"
        loading={cancelMutation.isPending}
      />

      <ReviewModal
        open={Boolean(reviewTarget)}
        booking={reviewTarget}
        onClose={() => setReviewTarget(null)}
      />
    </div>
  );
}
