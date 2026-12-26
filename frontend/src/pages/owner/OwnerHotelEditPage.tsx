import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  BedDouble,
  Building2,
  CalendarDays,
  CalendarRange,
  Pencil,
  Plus,
  Save,
  Trash2,
} from 'lucide-react';
import { Alert } from '../../components/ui/Alert';
import { Badge } from '../../components/ui/Badge';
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
import { formatRating } from '../../lib/format';
import type {
  OwnerHotelUpdateRequest,
  RoomType,
  RoomTypeCreateRequest,
  RoomTypeUpdateRequest,
} from '../../types/api';
import { OwnerShell } from '../../features/owner/OwnerShell';
import {
  EMPTY_HOTEL_FORM_VALUES,
  HotelForm,
  hotelToFormValues,
} from '../../features/owner/HotelForm';
import {
  EMPTY_ROOM_FORM_VALUES,
  RoomForm,
  roomToFormValues,
} from '../../features/owner/RoomForm';
import { AvailabilityManager } from '../../features/owner/AvailabilityManager';
import { PromoCodeManager } from '../../features/owner/PromoCodeManager';
import { SeasonalPricesManager } from '../../features/owner/SeasonalPricesManager';
import { useAmenities } from '../../features/owner/useAmenities';
import {
  createOwnerRoom,
  fetchOwnerHotel,
  ownerKeys,
  removeOwnerHotel,
  removeOwnerRoom,
  updateOwnerHotel,
  updateOwnerRoom,
} from '../../features/owner/api';
import '../../features/owner/owner.css';

type RoomModalState = { mode: 'create' } | { mode: 'edit'; room: RoomType } | null;

function resolveConflictMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError && error.status === 409) {
    return typeof error.detail === 'string' && error.detail.trim().length > 0
      ? error.detail
      : fallback;
  }
  return getErrorMessage(error);
}

function EditPageSkeleton() {
  return (
    <div className="stack stack--lg" role="status" aria-label="Загрузка отеля">
      <Skeleton width="30%" height={16} />
      <Skeleton width="55%" height={34} />
      <Card className="owner-skeleton-card">
        <Skeleton width="35%" height={22} />
        <Skeleton height={44} />
        <Skeleton height={44} />
        <Skeleton height={96} />
      </Card>
      <Card className="owner-skeleton-card">
        <Skeleton width="40%" height={22} />
        <Skeleton height={120} />
      </Card>
    </div>
  );
}

export default function OwnerHotelEditPage() {
  const { id } = useParams<{ id: string }>();
  const hotelId = Number(id);
  const validId = Number.isInteger(hotelId) && hotelId > 0;

  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { amenities, namesByCode } = useAmenities();

  const [hotelError, setHotelError] = useState<string | null>(null);
  const [deleteHotelError, setDeleteHotelError] = useState<string | null>(null);
  const [deleteHotelOpen, setDeleteHotelOpen] = useState(false);
  const [roomsError, setRoomsError] = useState<string | null>(null);
  const [roomModal, setRoomModal] = useState<RoomModalState>(null);
  const [roomModalError, setRoomModalError] = useState<string | null>(null);
  const [deleteRoomTarget, setDeleteRoomTarget] = useState<RoomType | null>(null);
  const [availabilityRoom, setAvailabilityRoom] = useState<RoomType | null>(null);
  const [seasonalRoom, setSeasonalRoom] = useState<RoomType | null>(null);

  const hotelQuery = useQuery({
    queryKey: ownerKeys.hotel(hotelId),
    queryFn: () => fetchOwnerHotel(hotelId),
    enabled: validId,
  });

  const hotel = hotelQuery.data;
  const initialHotelValues = useMemo(
    () => (hotel ? hotelToFormValues(hotel) : EMPTY_HOTEL_FORM_VALUES),
    [hotel],
  );
  const initialRoomValues = useMemo(
    () => (roomModal?.mode === 'edit' ? roomToFormValues(roomModal.room) : EMPTY_ROOM_FORM_VALUES),
    [roomModal],
  );

  const invalidateHotelData = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ownerKeys.hotel(hotelId) }),
      queryClient.invalidateQueries({ queryKey: ownerKeys.hotels }),
    ]);
  };

  const saveHotelMutation = useMutation({
    mutationFn: (payload: OwnerHotelUpdateRequest) => updateOwnerHotel(hotelId, payload),
    onSuccess: async (updated) => {
      toast.success('Изменения сохранены');
      setHotelError(null);
      queryClient.setQueryData(ownerKeys.hotel(hotelId), updated);
      await invalidateHotelData();
    },
    onError: (error) => {
      const message = getErrorMessage(error);
      setHotelError(message);
      toast.error(message);
    },
  });

  const deleteHotelMutation = useMutation({
    mutationFn: () => removeOwnerHotel(hotelId),
    onSuccess: async () => {
      toast.success('Отель удалён');
      setDeleteHotelOpen(false);
      await queryClient.invalidateQueries({ queryKey: ownerKeys.hotels });
      navigate('/owner/hotels');
    },
    onError: (error) => {
      setDeleteHotelOpen(false);
      const message = resolveConflictMessage(
        error,
        'Нельзя удалить отель, по которому есть бронирования',
      );
      setDeleteHotelError(message);
      toast.error(message);
    },
  });

  const createRoomMutation = useMutation({
    mutationFn: (payload: RoomTypeCreateRequest) => createOwnerRoom(hotelId, payload),
    onSuccess: async () => {
      toast.success('Категория номера добавлена');
      setRoomModal(null);
      setRoomModalError(null);
      await invalidateHotelData();
    },
  });

  const updateRoomMutation = useMutation({
    mutationFn: ({ roomId, payload }: { roomId: number; payload: RoomTypeUpdateRequest }) =>
      updateOwnerRoom(roomId, payload),
    onSuccess: async () => {
      toast.success('Категория номера обновлена');
      setRoomModal(null);
      setRoomModalError(null);
      await invalidateHotelData();
    },
  });

  const deleteRoomMutation = useMutation({
    mutationFn: (roomId: number) => removeOwnerRoom(roomId),
    onSuccess: async () => {
      toast.success('Категория номера удалена');
      setDeleteRoomTarget(null);
      setRoomsError(null);
      await invalidateHotelData();
    },
    onError: (error) => {
      setDeleteRoomTarget(null);
      const message = resolveConflictMessage(
        error,
        'Нельзя удалить категорию номера с активными бронированиями',
      );
      setRoomsError(message);
      toast.error(message);
    },
  });

  const openCreateRoom = () => {
    setRoomModalError(null);
    setRoomModal({ mode: 'create' });
  };

  const closeRoomModal = () => {
    if (createRoomMutation.isPending || updateRoomMutation.isPending) {
      return;
    }
    setRoomModal(null);
    setRoomModalError(null);
  };

  const handleSaveHotel = (payload: OwnerHotelUpdateRequest) => {
    setHotelError(null);
    saveHotelMutation.mutate(payload);
  };

  const handleRoomSubmit = async (payload: RoomTypeCreateRequest) => {
    if (!roomModal) {
      return;
    }
    setRoomModalError(null);
    try {
      if (roomModal.mode === 'edit') {
        await updateRoomMutation.mutateAsync({ roomId: roomModal.room.id, payload });
      } else {
        await createRoomMutation.mutateAsync(payload);
      }
    } catch (error) {
      setRoomModalError(getErrorMessage(error));
    }
  };

  if (!validId) {
    return (
      <OwnerShell>
        <Card>
          <EmptyState
            icon={Building2}
            title="Отель не найден"
            description="Проверьте адрес или вернитесь к списку ваших отелей."
            action={
              <Link to="/owner/hotels" className="btn btn--secondary">
                Назад к отелям
              </Link>
            }
          />
        </Card>
      </OwnerShell>
    );
  }

  if (hotelQuery.isLoading) {
    return (
      <OwnerShell>
        <EditPageSkeleton />
      </OwnerShell>
    );
  }

  if (hotelQuery.isError) {
    const notFound = hotelQuery.error instanceof ApiError && hotelQuery.error.status === 404;
    return (
      <OwnerShell>
        <Card>
          {notFound ? (
            <EmptyState
              icon={Building2}
              title="Отель не найден"
              description="Отель был удалён или недоступен для вашего аккаунта."
              action={
                <Link to="/owner/hotels" className="btn btn--secondary">
                  Назад к отелям
                </Link>
              }
            />
          ) : (
            <ErrorState
              title="Не удалось загрузить отель"
              message={getErrorMessage(hotelQuery.error)}
              onRetry={() => void hotelQuery.refetch()}
            />
          )}
        </Card>
      </OwnerShell>
    );
  }

  if (!hotel) {
    return null;
  }

  const roomModalSubmitting = createRoomMutation.isPending || updateRoomMutation.isPending;

  return (
    <OwnerShell>
      <Link to="/owner/hotels" className="owner-back-link">
        <ArrowLeft size={16} aria-hidden="true" />
        Назад к отелям
      </Link>

      <header className="owner-page-header owner-hotel-edit__header">
        <div className="owner-page-header__titles">
          <span className="owner-eyebrow">Редактировать отель</span>
          <h1 className="owner-page-title">{hotel.name}</h1>
          <div className="owner-hotel-edit__meta">
            <Stars rating={hotel.stars} />
            <RatingBadge rating={hotel.rating} reviewsCount={hotel.reviews_count} size="sm" />
            <span className="text-muted">
              {hotel.city}, {hotel.address}
            </span>
          </div>
        </div>
        <div className="owner-hotel-edit__actions">
          <Button
            variant="danger-ghost"
            icon={Trash2}
            onClick={() => setDeleteHotelOpen(true)}
          >
            Удалить отель
          </Button>
          <Button
            type="submit"
            form="owner-hotel-edit-form"
            icon={Save}
            loading={saveHotelMutation.isPending}
          >
            Сохранить изменения
          </Button>
        </div>
      </header>

      {deleteHotelError && (
        <Alert variant="error" title="Не удалось удалить отель">
          {deleteHotelError}
        </Alert>
      )}
      {hotelError && (
        <Alert variant="error" title="Не удалось сохранить изменения">
          {hotelError}
        </Alert>
      )}

      <Card className="owner-chart-card">
        <div className="owner-card-heading">
          <div>
            <h2 className="owner-card-title">Основная информация</h2>
            <p className="owner-card-subtitle">
              Название, адрес, описание, удобства и фотографии отеля
            </p>
          </div>
        </div>
        <HotelForm
          formId="owner-hotel-edit-form"
          initialValues={initialHotelValues}
          amenities={amenities}
          onSubmit={handleSaveHotel}
          submitting={saveHotelMutation.isPending}
        />
      </Card>

      <section className="owner-rooms-section" aria-labelledby="owner-rooms-title">
        <div className="owner-section-header">
          <div>
            <h2 id="owner-rooms-title" className="owner-section-title">
              Категории номеров
            </h2>
            <p className="owner-card-subtitle">
              Настройте характеристики, цены и доступность номеров
            </p>
          </div>
          <Button icon={Plus} onClick={openCreateRoom}>
            Добавить категорию
          </Button>
        </div>

        {roomsError && (
          <Alert variant="error" title="Не удалось удалить категорию">
            {roomsError}
          </Alert>
        )}

        {hotel.room_types.length === 0 ? (
          <Card>
            <EmptyState
              icon={BedDouble}
              title="Категорий номеров пока нет"
              description="Добавьте первую категорию номеров, чтобы гости могли бронировать отель."
              action={
                <Button icon={Plus} onClick={openCreateRoom}>
                  Добавить категорию
                </Button>
              }
            />
          </Card>
        ) : (
          <div className="owner-rooms-grid">
            {hotel.room_types.map((room) => (
              <Card key={room.id} className="owner-room-card">
                <div className="owner-room-card__header">
                  <div>
                    <h3 className="owner-room-card__title">{room.name}</h3>
                    {room.description && (
                      <p className="owner-room-card__description">{room.description}</p>
                    )}
                    {room.has_seasonal_prices && (
                      <div className="owner-room-card__badges">
                        <Badge variant="accent" size="sm" icon={CalendarDays}>
                          Есть сезонные цены
                        </Badge>
                      </div>
                    )}
                  </div>
                  <Price value={room.price_per_night} perNight />
                </div>

                <dl className="owner-room-card__specs">
                  <div>
                    <dt>Гостей</dt>
                    <dd>{room.capacity}</dd>
                  </div>
                  <div>
                    <dt>Кровати</dt>
                    <dd>{room.beds}</dd>
                  </div>
                  {room.size_m2 > 0 && (
                    <div>
                      <dt>Площадь</dt>
                      <dd>{formatRating(room.size_m2)} м²</dd>
                    </div>
                  )}
                  <div>
                    <dt>Всего номеров</dt>
                    <dd>{room.total_units}</dd>
                  </div>
                </dl>

                {room.amenities.length > 0 && (
                  <div className="owner-room-card__amenities">
                    {room.amenities.map((code) => (
                      <span key={code} className="owner-chip">
                        {namesByCode[code] ?? code}
                      </span>
                    ))}
                  </div>
                )}

                <div className="owner-room-card__actions">
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={Pencil}
                    onClick={() => {
                      setRoomModalError(null);
                      setRoomModal({ mode: 'edit', room });
                    }}
                  >
                    Изменить
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={CalendarRange}
                    onClick={() => setAvailabilityRoom(room)}
                  >
                    Доступность
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={CalendarDays}
                    onClick={() => setSeasonalRoom(room)}
                  >
                    Сезонные цены
                  </Button>
                  <Button
                    variant="danger-ghost"
                    size="sm"
                    icon={Trash2}
                    onClick={() => setDeleteRoomTarget(room)}
                  >
                    Удалить
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </section>

      <section className="owner-promos-section" aria-labelledby="owner-promos-title">
        <Card className="owner-promos-card">
          <div className="owner-card-heading">
            <div>
              <h2 id="owner-promos-title" className="owner-card-title">
                Промокоды
              </h2>
              <p className="owner-card-subtitle">
                Скидки по промокодам для гостей. Удаление промокода не изменяет уже оформленные
                брони.
              </p>
            </div>
          </div>
          <PromoCodeManager hotelId={hotelId} hotelName={hotel.name} />
        </Card>
      </section>

      <Modal
        open={Boolean(roomModal)}
        onClose={closeRoomModal}
        title={roomModal?.mode === 'edit' ? 'Изменить категорию номера' : 'Добавить категорию номера'}
        description={
          roomModal?.mode === 'edit'
            ? 'Обновите характеристики и стоимость категории.'
            : 'Опишите номер, его вместимость и стоимость за ночь.'
        }
        size="lg"
        closeOnOverlay={!roomModalSubmitting}
        footer={
          <>
            <Button variant="secondary" onClick={closeRoomModal} disabled={roomModalSubmitting}>
              Отмена
            </Button>
            <Button type="submit" form="owner-room-form" loading={roomModalSubmitting}>
              {roomModal?.mode === 'edit' ? 'Сохранить' : 'Создать категорию'}
            </Button>
          </>
        }
      >
        {roomModalError && (
          <Alert variant="error" title="Не удалось сохранить категорию">
            {roomModalError}
          </Alert>
        )}
        {roomModal && (
          <RoomForm
            formId="owner-room-form"
            initialValues={initialRoomValues}
            amenities={amenities}
            onSubmit={handleRoomSubmit}
            submitting={roomModalSubmitting}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={deleteHotelOpen}
        onClose={() => setDeleteHotelOpen(false)}
        onConfirm={() => deleteHotelMutation.mutate()}
        title="Удалить отель?"
        description={`Отель «${hotel.name}» и все его категории номеров будут удалены. Если по отелю есть бронирования, удаление невозможно.`}
        confirmLabel="Удалить отель"
        cancelLabel="Оставить"
        loading={deleteHotelMutation.isPending}
      />

      <ConfirmDialog
        open={Boolean(deleteRoomTarget)}
        onClose={() => setDeleteRoomTarget(null)}
        onConfirm={() => {
          if (deleteRoomTarget) {
            deleteRoomMutation.mutate(deleteRoomTarget.id);
          }
        }}
        title="Удалить категорию номера?"
        description={
          deleteRoomTarget
            ? `Категория «${deleteRoomTarget.name}» будет удалена. Если по ней есть активные бронирования, удаление невозможно.`
            : undefined
        }
        confirmLabel="Удалить категорию"
        cancelLabel="Оставить"
        loading={deleteRoomMutation.isPending}
      />

      <AvailabilityManager room={availabilityRoom} onClose={() => setAvailabilityRoom(null)} />
      <SeasonalPricesManager
        open={Boolean(seasonalRoom)}
        room={seasonalRoom}
        hotelId={hotelId}
        onClose={() => setSeasonalRoom(null)}
      />
    </OwnerShell>
  );
}
