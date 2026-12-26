import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarRange, Pencil, Trash2 } from 'lucide-react';
import { Alert } from '../../components/ui/Alert';
import { Button } from '../../components/ui/Button';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { EmptyState } from '../../components/ui/EmptyState';
import { ErrorState } from '../../components/ui/ErrorState';
import { Field } from '../../components/ui/Field';
import { IconButton } from '../../components/ui/IconButton';
import { Input } from '../../components/ui/Input';
import { Modal } from '../../components/ui/Modal';
import { Skeleton } from '../../components/ui/Skeleton';
import { useToast } from '../../context/ToastContext';
import { ApiError, getErrorMessage } from '../../api/client';
import { formatCurrency, formatDate } from '../../lib/format';
import type {
  RoomType,
  SeasonalPrice,
  SeasonalPriceCreateRequest,
} from '../../types/api';
import {
  createSeasonalPrice,
  fetchSeasonalPrices,
  ownerKeys,
  removeSeasonalPrice,
  updateSeasonalPrice,
} from './api';

export interface SeasonalPricesManagerProps {
  open: boolean;
  onClose: () => void;
  room: RoomType | null;
  hotelId?: number;
}

type FormErrors = Record<string, string>;

interface UpdateSeasonalPriceVariables {
  id: number;
  payload: SeasonalPriceCreateRequest;
}

function formatPeriod(price: Pick<SeasonalPrice, 'start_date' | 'end_date'>): string {
  return `${formatDate(price.start_date)} — ${formatDate(price.end_date)}`;
}

function resolveSeasonalPriceError(error: unknown): string {
  if (error instanceof ApiError && error.status === 409) {
    return typeof error.detail === 'string' && error.detail.trim().length > 0
      ? error.detail
      : 'Период пересекается с существующей сезонной ценой';
  }
  return getErrorMessage(error);
}

export function SeasonalPricesManager({
  open,
  onClose,
  room,
  hotelId,
}: SeasonalPricesManagerProps) {
  const roomId = room?.id ?? 0;
  const toast = useToast();
  const queryClient = useQueryClient();

  const [editing, setEditing] = useState<SeasonalPrice | null>(null);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [price, setPrice] = useState('');
  const [label, setLabel] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<SeasonalPrice | null>(null);

  const resetForm = useCallback(() => {
    setEditing(null);
    setStartDate('');
    setEndDate('');
    setPrice('');
    setLabel('');
    setErrors({});
    setFormError(null);
  }, []);

  useEffect(() => {
    resetForm();
    setDeleteTarget(null);
  }, [open, roomId, resetForm]);

  const pricesQuery = useQuery({
    queryKey: ownerKeys.seasonalPrices(room?.id ?? 0),
    queryFn: () => fetchSeasonalPrices(roomId),
    enabled: open && Boolean(room),
  });

  const invalidatePrices = useCallback(async () => {
    await queryClient.invalidateQueries({ queryKey: ownerKeys.seasonalPrices(roomId) });
    if (hotelId !== undefined) {
      await queryClient.invalidateQueries({ queryKey: ownerKeys.hotel(hotelId) });
    }
    await queryClient.invalidateQueries({ queryKey: ownerKeys.hotels });
  }, [hotelId, queryClient, roomId]);

  const createMutation = useMutation({
    mutationFn: (payload: SeasonalPriceCreateRequest) => createSeasonalPrice(roomId, payload),
    onSuccess: async () => {
      toast.success('Сезонная цена добавлена');
      resetForm();
      await invalidatePrices();
    },
    onError: (error) => {
      setFormError(resolveSeasonalPriceError(error));
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: UpdateSeasonalPriceVariables) =>
      updateSeasonalPrice(id, payload),
    onSuccess: async () => {
      toast.success('Сезонная цена обновлена');
      resetForm();
      await invalidatePrices();
    },
    onError: (error) => {
      setFormError(resolveSeasonalPriceError(error));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => removeSeasonalPrice(id),
    onSuccess: async () => {
      toast.success('Сезонная цена удалена');
      setDeleteTarget(null);
      resetForm();
      await invalidatePrices();
    },
    onError: (error) => {
      const message = getErrorMessage(error);
      setDeleteTarget(null);
      setFormError(message);
      toast.error(message);
    },
  });

  if (!room) {
    return null;
  }

  const clearFieldError = (field: string) => {
    setErrors((prev) => {
      if (!(field in prev)) {
        return prev;
      }
      const next = { ...prev };
      delete next[field];
      return next;
    });
  };

  const handleEdit = (item: SeasonalPrice) => {
    setEditing(item);
    setStartDate(item.start_date);
    setEndDate(item.end_date);
    setPrice(String(item.price_per_night));
    setLabel(item.label ?? '');
    setErrors({});
    setFormError(null);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (createMutation.isPending || updateMutation.isPending) {
      return;
    }

    const nextErrors: FormErrors = {};
    const trimmedStart = startDate.trim();
    const trimmedEnd = endDate.trim();
    const trimmedPrice = price.trim();
    const parsedPrice = Number(trimmedPrice);

    if (!trimmedStart) {
      nextErrors.start_date = 'Укажите дату начала';
    }

    if (!trimmedEnd) {
      nextErrors.end_date = 'Укажите дату окончания';
    } else if (trimmedStart && trimmedEnd <= trimmedStart) {
      nextErrors.end_date = 'Дата окончания должна быть позже даты начала';
    }

    if (!trimmedPrice || !Number.isFinite(parsedPrice) || parsedPrice < 0) {
      nextErrors.price_per_night = 'Укажите цену не меньше 0';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    setFormError(null);

    const payload: SeasonalPriceCreateRequest = {
      start_date: trimmedStart,
      end_date: trimmedEnd,
      price_per_night: parsedPrice,
      label: label.trim() ? label.trim() : null,
    };

    if (editing) {
      updateMutation.mutate({ id: editing.id, payload });
    } else {
      createMutation.mutate(payload);
    }
  };

  const prices = pricesQuery.data ?? [];
  const isEditing = Boolean(editing);

  return (
    <>
      <Modal
        open={open}
        onClose={onClose}
        title={`Сезонные цены — ${room.name}`}
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={onClose}>
              Закрыть
            </Button>
            <Button
              type="submit"
              form="owner-seasonal-price-form"
              loading={isEditing ? updateMutation.isPending : createMutation.isPending}
            >
              {isEditing ? 'Сохранить изменения' : 'Добавить период'}
            </Button>
          </>
        }
      >
        <div className="owner-manager">
          <Alert variant="info" className="owner-manager__hint">
            Цена действует на ночи с start_date по end_date − 1
          </Alert>

          {formError && <Alert variant="error">{formError}</Alert>}

          <section className="owner-manager__form" aria-labelledby="owner-seasonal-form-title">
            <div className="owner-manager__toolbar">
              <h3 id="owner-seasonal-form-title" className="owner-manager__heading">
                {isEditing ? 'Редактировать период' : 'Новый период'}
              </h3>
            </div>

            <form
              id="owner-seasonal-price-form"
              className="owner-form"
              onSubmit={handleSubmit}
              noValidate
            >
              <div className="owner-form__grid">
                <Field label="Дата начала" required error={errors.start_date}>
                  <Input
                    name="start_date"
                    type="date"
                    value={startDate}
                    onChange={(event) => {
                      clearFieldError('start_date');
                      setStartDate(event.target.value);
                    }}
                  />
                </Field>

                <Field label="Дата окончания" required error={errors.end_date}>
                  <Input
                    name="end_date"
                    type="date"
                    min={startDate || undefined}
                    value={endDate}
                    onChange={(event) => {
                      clearFieldError('end_date');
                      setEndDate(event.target.value);
                    }}
                  />
                </Field>

                <Field label="Цена за ночь" required error={errors.price_per_night}>
                  <Input
                    name="price_per_night"
                    type="number"
                    min={0}
                    step={0.01}
                    value={price}
                    onChange={(event) => {
                      clearFieldError('price_per_night');
                      setPrice(event.target.value);
                    }}
                  />
                </Field>

                <Field
                  label="Название периода"
                  hint="Необязательно"
                  className="owner-form__full"
                >
                  <Input
                    name="label"
                    type="text"
                    maxLength={100}
                    value={label}
                    placeholder="Например, Новогодние праздники"
                    onChange={(event) => setLabel(event.target.value)}
                  />
                </Field>
              </div>

              {isEditing && (
                <div className="owner-manager__toolbar">
                  <Button variant="secondary" type="button" onClick={resetForm}>
                    Отмена
                  </Button>
                </div>
              )}
            </form>
          </section>

          <section aria-labelledby="owner-seasonal-list-title">
            <div className="owner-manager__toolbar">
              <h3 id="owner-seasonal-list-title" className="owner-manager__heading">
                Текущие сезонные цены
              </h3>
            </div>

            {pricesQuery.isLoading ? (
              <div className="stack">
                <Skeleton height={56} />
                <Skeleton height={56} />
              </div>
            ) : pricesQuery.isError ? (
              <ErrorState
                title="Не удалось загрузить сезонные цены"
                message={getErrorMessage(pricesQuery.error)}
                onRetry={() => void pricesQuery.refetch()}
              />
            ) : prices.length === 0 ? (
              <EmptyState
                icon={CalendarRange}
                title="Сезонные цены не заданы"
                description="Вне сезонных периодов действует базовая цена категории."
              />
            ) : (
              <ul className="owner-manager__list">
                {prices.map((item) => {
                  const period = formatPeriod(item);
                  return (
                    <li key={item.id} className="owner-manager__item">
                      <div className="owner-manager__item-info">
                        <strong>{period}</strong>
                        <span>{formatCurrency(item.price_per_night)}</span>
                        {item.label && <span>{item.label}</span>}
                      </div>
                      <div className="owner-manager__item-actions">
                        <IconButton
                          icon={Pencil}
                          label={`Редактировать сезонную цену ${period}`}
                          size="sm"
                          onClick={() => handleEdit(item)}
                        />
                        <IconButton
                          icon={Trash2}
                          variant="danger"
                          label={`Удалить сезонную цену ${period}`}
                          size="sm"
                          onClick={() => setDeleteTarget(item)}
                        />
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </div>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget.id);
          }
        }}
        title="Удалить сезонную цену?"
        description={
          deleteTarget
            ? `Период ${formatPeriod(deleteTarget)}. После удаления на ночи с ${formatDate(deleteTarget.start_date)} по ${formatDate(deleteTarget.end_date)} − 1 будет действовать базовая цена категории.`
            : undefined
        }
        confirmLabel="Удалить"
        cancelLabel="Оставить"
        loading={deleteMutation.isPending}
      />
    </>
  );
}
