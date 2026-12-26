import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Building2, MapPin, Pencil, Plus, Trash2 } from 'lucide-react';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { EmptyState } from '../../components/ui/EmptyState';
import { ErrorState } from '../../components/ui/ErrorState';
import { Modal } from '../../components/ui/Modal';
import { Price } from '../../components/ui/Price';
import { RatingBadge } from '../../components/ui/RatingBadge';
import { Skeleton } from '../../components/ui/Skeleton';
import { Stars } from '../../components/ui/Stars';
import { useToast } from '../../context/ToastContext';
import { ApiError, getErrorMessage } from '../../api/client';
import { pluralize } from '../../lib/utils';
import type { OwnerHotelSummary } from '../../types/api';
import { OwnerShell } from '../../features/owner/OwnerShell';
import { HotelForm, EMPTY_HOTEL_FORM_VALUES } from '../../features/owner/HotelForm';
import { useAmenities } from '../../features/owner/useAmenities';
import {
  createOwnerHotel,
  fetchOwnerHotels,
  ownerKeys,
  removeOwnerHotel,
} from '../../features/owner/api';
import '../../features/owner/owner.css';

function HotelCardPhoto({ url, alt }: { url: string | null; alt: string }) {
  const [failed, setFailed] = useState(false);

  if (!url || failed) {
    return (
      <div className="owner-hotel-card__placeholder" aria-hidden="true">
        <Building2 size={36} />
      </div>
    );
  }

  return (
    <img
      src={url}
      alt={alt}
      className="owner-hotel-card__photo"
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}

function HotelsSkeleton() {
  return (
    <div className="owner-hotels-grid" role="status" aria-label="Загрузка отелей">
      {Array.from({ length: 3 }, (_, index) => (
        <Card key={index} flush className="owner-hotel-card owner-skeleton-card">
          <Skeleton height={180} />
          <div className="owner-hotel-card__body">
            <Skeleton width="70%" height={22} />
            <Skeleton width="50%" height={14} />
            <Skeleton width="85%" height={14} />
            <Skeleton height={58} />
          </div>
        </Card>
      ))}
    </div>
  );
}

export default function OwnerHotelsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { amenities } = useAmenities();

  const [createOpen, setCreateOpen] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<OwnerHotelSummary | null>(null);
  const [pageError, setPageError] = useState<string | null>(null);

  const hotelsQuery = useQuery({
    queryKey: ownerKeys.hotels,
    queryFn: fetchOwnerHotels,
  });

  const createMutation = useMutation({
    mutationFn: createOwnerHotel,
    onSuccess: async (created) => {
      toast.success('Отель добавлен');
      setCreateOpen(false);
      setFormError(null);
      await queryClient.invalidateQueries({ queryKey: ownerKeys.hotels });
      navigate(`/owner/hotels/${created.id}`);
    },
    onError: (error) => {
      setFormError(getErrorMessage(error));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: removeOwnerHotel,
    onSuccess: async () => {
      toast.success('Отель удалён');
      setDeleteTarget(null);
      setPageError(null);
      await queryClient.invalidateQueries({ queryKey: ownerKeys.hotels });
    },
    onError: (error) => {
      setDeleteTarget(null);
      const message =
        error instanceof ApiError && error.status === 409
          ? typeof error.detail === 'string' && error.detail.trim().length > 0
            ? error.detail
            : 'Нельзя удалить отель, по которому есть бронирования'
          : getErrorMessage(error);
      setPageError(message);
      toast.error(message);
    },
  });

  const hotels = hotelsQuery.data ?? [];

  const openCreateModal = () => {
    setFormError(null);
    setCreateOpen(true);
  };

  const closeCreateModal = () => {
    if (createMutation.isPending) {
      return;
    }
    setCreateOpen(false);
    setFormError(null);
  };

  const handleCreate = (payload: Parameters<typeof createMutation.mutate>[0]) => {
    setFormError(null);
    createMutation.mutate(payload);
  };

  return (
    <OwnerShell>
      <header className="owner-page-header">
        <div className="owner-page-header__titles">
          <span className="owner-eyebrow">Отели</span>
          <h1 className="owner-page-title">Мои отели</h1>
          <p className="owner-page-subtitle">
            Управляйте карточками отелей, категориями номеров и доступностью.
          </p>
        </div>
        <Button icon={Plus} onClick={openCreateModal}>
          Добавить отель
        </Button>
      </header>

      {pageError && (
        <Alert variant="error" title="Не удалось выполнить действие">
          {pageError}
        </Alert>
      )}

      {hotelsQuery.isLoading ? (
        <HotelsSkeleton />
      ) : hotelsQuery.isError ? (
        <Card>
          <ErrorState
            title="Не удалось загрузить отели"
            message={getErrorMessage(hotelsQuery.error)}
            onRetry={() => void hotelsQuery.refetch()}
          />
        </Card>
      ) : hotels.length === 0 ? (
        <Card>
          <EmptyState
            icon={Building2}
            title="У вас пока нет отелей"
            description="Добавьте первый отель, чтобы принимать бронирования."
            action={
              <Button icon={Plus} onClick={openCreateModal}>
                Добавить отель
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="owner-hotels-grid">
          {hotels.map((hotel) => (
            <Card key={hotel.id} flush className="owner-hotel-card">
              <div className="owner-hotel-card__media">
                <HotelCardPhoto url={hotel.primary_photo} alt={`Фото отеля ${hotel.name}`} />
              </div>
              <div className="owner-hotel-card__body">
                <div className="owner-hotel-card__heading">
                  <div>
                    <h2 className="owner-hotel-card__name">{hotel.name}</h2>
                    <p className="owner-hotel-card__address">
                      <MapPin size={15} aria-hidden="true" />
                      {hotel.city}, {hotel.country} · {hotel.address}
                    </p>
                  </div>
                  <Stars rating={hotel.stars} />
                </div>

                <div className="owner-hotel-card__rating">
                  <RatingBadge rating={hotel.rating} reviewsCount={hotel.reviews_count} size="sm" />
                </div>

                <dl className="owner-hotel-card__stats">
                  <div>
                    <dt>Категорий номеров</dt>
                    <dd>{hotel.room_types_count}</dd>
                  </div>
                  <div>
                    <dt>Всего номеров</dt>
                    <dd>{hotel.total_units}</dd>
                  </div>
                  <div>
                    <dt>Активных броней</dt>
                    <dd>{hotel.active_bookings_count}</dd>
                  </div>
                </dl>

                <div className="owner-hotel-card__footer">
                  {hotel.min_price > 0 ? (
                    <Price value={hotel.min_price} from perNight />
                  ) : (
                    <span className="owner-hotel-card__no-price">Цена не задана</span>
                  )}
                  <div className="owner-hotel-card__actions">
                    <Button
                      variant="secondary"
                      size="sm"
                      icon={Pencil}
                      onClick={() => navigate(`/owner/hotels/${hotel.id}`)}
                    >
                      Управлять
                    </Button>
                    <Button
                      variant="danger-ghost"
                      size="sm"
                      icon={Trash2}
                      onClick={() => setDeleteTarget(hotel)}
                    >
                      Удалить
                    </Button>
                  </div>
                </div>
                <p className="owner-hotel-card__meta">
                  {hotel.room_types_count}{' '}
                  {pluralize(hotel.room_types_count, ['категория', 'категории', 'категорий'])} ·{' '}
                  {hotel.total_units}{' '}
                  {pluralize(hotel.total_units, ['номер', 'номера', 'номеров'])}
                </p>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={closeCreateModal}
        title="Добавить отель"
        description="Заполните основную информацию, удобства и добавьте фотографии."
        size="lg"
        closeOnOverlay={!createMutation.isPending}
        footer={
          <>
            <Button variant="secondary" onClick={closeCreateModal} disabled={createMutation.isPending}>
              Отмена
            </Button>
            <Button
              type="submit"
              form="owner-hotel-create-form"
              loading={createMutation.isPending}
            >
              Создать отель
            </Button>
          </>
        }
      >
        {formError && (
          <Alert variant="error" title="Не удалось создать отель">
            {formError}
          </Alert>
        )}
        <HotelForm
          formId="owner-hotel-create-form"
          initialValues={EMPTY_HOTEL_FORM_VALUES}
          amenities={amenities}
          onSubmit={handleCreate}
          submitting={createMutation.isPending}
        />
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget.id);
          }
        }}
        title="Удалить отель?"
        description={
          deleteTarget
            ? `Отель «${deleteTarget.name}» будет удалён вместе с категориями номеров и фотографиями. Если по нему есть бронирования, удаление невозможно.`
            : undefined
        }
        confirmLabel="Удалить отель"
        cancelLabel="Оставить"
        loading={deleteMutation.isPending}
      />
    </OwnerShell>
  );
}
