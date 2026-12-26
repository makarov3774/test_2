import { useEffect, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarOff, Trash2 } from 'lucide-react';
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
import { addDaysISO, formatDateShort, todayISO } from '../../lib/format';
import { pluralize } from '../../lib/utils';
import type { RoomBlock, RoomType } from '../../types/api';
import { createRoomBlock, fetchRoomBlocks, ownerKeys, removeRoomBlock } from './api';

export interface AvailabilityManagerProps {
  room: RoomType | null;
  onClose: () => void;
}

type FormErrors = Record<string, string>;

function resolveBlockError(error: unknown): string {
  if (error instanceof ApiError && error.status === 409) {
    return 'Недостаточно доступных номеров для блокировки';
  }
  return getErrorMessage(error);
}

export function AvailabilityManager({ room, onClose }: AvailabilityManagerProps) {
  const open = Boolean(room);
  const roomId = room?.id ?? 0;
  const toast = useToast();
  const queryClient = useQueryClient();

  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [quantity, setQuantity] = useState('1');
  const [note, setNote] = useState('');
  const [errors, setErrors] = useState<FormErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<RoomBlock | null>(null);

  useEffect(() => {
    if (room) {
      setStartDate('');
      setEndDate('');
      setQuantity('1');
      setNote('');
      setErrors({});
      setFormError(null);
      setDeleteTarget(null);
    }
  }, [room]);

  const blocksQuery = useQuery({
    queryKey: ownerKeys.roomBlocks(roomId),
    queryFn: () => fetchRoomBlocks(roomId),
    enabled: open && roomId > 0,
  });

  const createMutation = useMutation({
    mutationFn: (payload: {
      start_date: string;
      end_date: string;
      quantity: number;
      note: string | null;
    }) => createRoomBlock(roomId, payload),
    onSuccess: async () => {
      toast.success('Блокировка добавлена');
      setStartDate('');
      setEndDate('');
      setQuantity('1');
      setNote('');
      setErrors({});
      setFormError(null);
      await queryClient.invalidateQueries({ queryKey: ownerKeys.roomBlocks(roomId) });
    },
    onError: (error) => {
      setFormError(resolveBlockError(error));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (blockId: number) => removeRoomBlock(blockId),
    onSuccess: async () => {
      toast.success('Блокировка удалена');
      setDeleteTarget(null);
      setFormError(null);
      await queryClient.invalidateQueries({ queryKey: ownerKeys.roomBlocks(roomId) });
    },
    onError: (error) => {
      setDeleteTarget(null);
      setFormError(getErrorMessage(error));
      toast.error(getErrorMessage(error));
    },
  });

  if (!room) {
    return null;
  }

  const today = todayISO();

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (createMutation.isPending) {
      return;
    }
    const nextErrors: FormErrors = {};
    const trimmedStart = startDate.trim();
    const trimmedEnd = endDate.trim();
    const parsedQuantity = /^\d+$/.test(quantity.trim()) ? Number(quantity.trim()) : NaN;

    if (!trimmedStart) {
      nextErrors.start_date = 'Укажите дату начала';
    } else if (trimmedStart < today) {
      nextErrors.start_date = 'Дата начала не может быть в прошлом';
    }

    if (!trimmedEnd) {
      nextErrors.end_date = 'Укажите дату окончания';
    } else if (trimmedStart && trimmedEnd <= trimmedStart) {
      nextErrors.end_date = 'Дата окончания должна быть позже даты начала';
    }

    if (!Number.isInteger(parsedQuantity) || parsedQuantity < 1) {
      nextErrors.quantity = 'Укажите количество от 1';
    } else if (parsedQuantity > room.total_units) {
      nextErrors.quantity = `Не больше ${room.total_units} ${pluralize(room.total_units, ['номера', 'номеров', 'номеров'])}`;
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    setFormError(null);
    createMutation.mutate({
      start_date: trimmedStart,
      end_date: trimmedEnd,
      quantity: parsedQuantity,
      note: note.trim() ? note.trim() : null,
    });
  };

  const blocks = blocksQuery.data ?? [];

  return (
    <>
      <Modal
        open={open}
        onClose={onClose}
        title={`Блокировки дат — ${room.name}`}
        description={`Всего номеров в категории: ${room.total_units}. Максимум для блокировки: ${room.total_units}.`}
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={onClose} disabled={createMutation.isPending}>
              Закрыть
            </Button>
            <Button
              type="submit"
              form="owner-availability-form"
              icon={CalendarOff}
              loading={createMutation.isPending}
            >
              Заблокировать даты
            </Button>
          </>
        }
      >
        <div className="owner-availability">
          <Alert variant="info">
            Блокировка уменьшает количество доступных номеров на выбранные даты: номера с блокировкой
            нельзя забронировать.
          </Alert>

          {formError && (
            <Alert variant="error" title="Не удалось выполнить действие">
              {formError}
            </Alert>
          )}

          <form id="owner-availability-form" className="owner-form" onSubmit={handleSubmit} noValidate>
            <div className="owner-form__grid">
              <Field label="Дата начала" required error={errors.start_date} hint="Включительно">
                <Input
                  name="start_date"
                  type="date"
                  min={today}
                  value={startDate}
                  onChange={(event) => {
                    setErrors((prev) => {
                      const next = { ...prev };
                      delete next.start_date;
                      return next;
                    });
                    setStartDate(event.target.value);
                  }}
                />
              </Field>

              <Field label="Дата окончания" required error={errors.end_date} hint="Не включается">
                <Input
                  name="end_date"
                  type="date"
                  min={startDate || today}
                  value={endDate}
                  onChange={(event) => {
                    setErrors((prev) => {
                      const next = { ...prev };
                      delete next.end_date;
                      return next;
                    });
                    setEndDate(event.target.value);
                  }}
                />
              </Field>

              <Field label="Количество номеров" required error={errors.quantity}>
                <Input
                  name="quantity"
                  type="number"
                  min={1}
                  max={room.total_units}
                  step={1}
                  value={quantity}
                  onChange={(event) => {
                    setErrors((prev) => {
                      const next = { ...prev };
                      delete next.quantity;
                      return next;
                    });
                    setQuantity(event.target.value);
                  }}
                />
              </Field>

              <Field label="Заметка" error={errors.note}>
                <Input
                  name="note"
                  maxLength={255}
                  value={note}
                  placeholder="Например, ремонт на этаже"
                  onChange={(event) => setNote(event.target.value)}
                />
              </Field>
            </div>
          </form>

          <section className="owner-blocks-section" aria-labelledby="owner-blocks-title">
            <h3 id="owner-blocks-title" className="owner-section-heading">
              Текущие блокировки
            </h3>

            {blocksQuery.isLoading ? (
              <div className="stack">
                <Skeleton height={56} />
                <Skeleton height={56} />
              </div>
            ) : blocksQuery.isError ? (
              <ErrorState
                title="Не удалось загрузить блокировки"
                message={getErrorMessage(blocksQuery.error)}
                onRetry={() => void blocksQuery.refetch()}
              />
            ) : blocks.length === 0 ? (
              <EmptyState
                icon={CalendarOff}
                title="Блокировок пока нет"
                description="Добавьте блокировку, если на выбранные даты номера недоступны для бронирования."
              />
            ) : (
              <ul className="owner-blocks-list">
                {blocks.map((block) => (
                  <li key={block.id} className="owner-block-item">
                    <div className="owner-block-item__info">
                      <strong>
                        {formatDateShort(block.start_date)} — {formatDateShort(block.end_date)}
                      </strong>
                      <span>
                        {block.quantity}{' '}
                        {pluralize(block.quantity, ['номер', 'номера', 'номеров'])}
                      </span>
                      {block.note && <span className="owner-block-item__note">{block.note}</span>}
                    </div>
                    <IconButton
                      icon={Trash2}
                      label={`Удалить блокировку ${formatDateShort(block.start_date)} — ${formatDateShort(block.end_date)}`}
                      variant="danger"
                      size="sm"
                      onClick={() => setDeleteTarget(block)}
                    />
                  </li>
                ))}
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
        title="Удалить блокировку?"
        description={
          deleteTarget
            ? `Номера снова станут доступны для бронирования на даты ${formatDateShort(deleteTarget.start_date)} — ${formatDateShort(addDaysISO(deleteTarget.end_date, -1))}.`
            : undefined
        }
        confirmLabel="Удалить"
        cancelLabel="Оставить"
        loading={deleteMutation.isPending}
      />
    </>
  );
}
