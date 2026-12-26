import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Pencil, Plus, TicketPercent, Trash2 } from 'lucide-react';
import { getErrorMessage } from '../../api/client';
import { Alert } from '../../components/ui/Alert';
import { Badge, type BadgeVariant } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { EmptyState } from '../../components/ui/EmptyState';
import { ErrorState } from '../../components/ui/ErrorState';
import { Field } from '../../components/ui/Field';
import { IconButton } from '../../components/ui/IconButton';
import { Input } from '../../components/ui/Input';
import { Modal } from '../../components/ui/Modal';
import { Select } from '../../components/ui/Select';
import { Skeleton } from '../../components/ui/Skeleton';
import { Toggle } from '../../components/ui/Toggle';
import { useToast } from '../../context/ToastContext';
import { formatCurrency, formatDateShort, todayISO } from '../../lib/format';
import type { DiscountType, PromoCode, PromoCodeCreateRequest } from '../../types/api';
import {
  createPromoCode,
  fetchPromoCodes,
  ownerKeys,
  removePromoCode,
  updatePromoCode,
} from './api';

export interface PromoCodeManagerProps {
  hotelId: number;
  hotelName?: string;
}

type FormErrors = Record<string, string>;

interface PromoStatus {
  label: string;
  variant: BadgeVariant;
}

function resolvePromoStatus(promo: PromoCode, today: string): PromoStatus {
  if (!promo.is_active) {
    return { label: 'Выключен', variant: 'neutral' };
  }
  if (promo.valid_until < today) {
    return { label: 'Истёк', variant: 'danger' };
  }
  if (promo.valid_from > today) {
    return { label: 'Ещё не действует', variant: 'warning' };
  }
  if (promo.max_uses !== null && promo.used_count >= promo.max_uses) {
    return { label: 'Лимит исчерпан', variant: 'danger' };
  }
  return { label: 'Активен', variant: 'success' };
}

function formatDiscount(type: DiscountType, value: number): string {
  if (type === 'fixed') {
    return formatCurrency(value);
  }
  if (Number.isInteger(value)) {
    return `${value}%`;
  }
  return `${String(Math.round(value * 100) / 100).replace('.', ',')}%`;
}

export function PromoCodeManager({ hotelId, hotelName }: PromoCodeManagerProps) {
  const toast = useToast();
  const queryClient = useQueryClient();

  const [formOpen, setFormOpen] = useState(false);
  const [editingPromo, setEditingPromo] = useState<PromoCode | null>(null);
  const [code, setCode] = useState('');
  const [discountType, setDiscountType] = useState<DiscountType>('percent');
  const [discountValue, setDiscountValue] = useState('');
  const [validFrom, setValidFrom] = useState('');
  const [validUntil, setValidUntil] = useState('');
  const [maxUses, setMaxUses] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [errors, setErrors] = useState<FormErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<PromoCode | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const promosQuery = useQuery({
    queryKey: ownerKeys.promos(hotelId),
    queryFn: () => fetchPromoCodes(hotelId),
  });

  const resetFields = () => {
    setCode('');
    setDiscountType('percent');
    setDiscountValue('');
    setValidFrom('');
    setValidUntil('');
    setMaxUses('');
    setIsActive(true);
    setErrors({});
    setFormError(null);
  };

  const closeForm = () => {
    setFormOpen(false);
    setEditingPromo(null);
    resetFields();
  };

  const openCreateForm = () => {
    setEditingPromo(null);
    resetFields();
    setFormOpen(true);
  };

  const openEditForm = (promo: PromoCode) => {
    setEditingPromo(promo);
    setCode(promo.code);
    setDiscountType(promo.discount_type);
    setDiscountValue(String(promo.discount_value));
    setValidFrom(promo.valid_from);
    setValidUntil(promo.valid_until);
    setMaxUses(promo.max_uses === null ? '' : String(promo.max_uses));
    setIsActive(promo.is_active);
    setErrors({});
    setFormError(null);
    setFormOpen(true);
  };

  const clearError = (field: string) => {
    setErrors((prev) => {
      if (!(field in prev)) {
        return prev;
      }
      const next = { ...prev };
      delete next[field];
      return next;
    });
  };

  const createMutation = useMutation({
    mutationFn: (payload: PromoCodeCreateRequest) => createPromoCode(hotelId, payload),
    onSuccess: async () => {
      toast.success('Промокод создан');
      closeForm();
      await queryClient.invalidateQueries({ queryKey: ownerKeys.promos(hotelId) });
    },
    onError: (error) => {
      setFormError(getErrorMessage(error));
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: PromoCodeCreateRequest }) =>
      updatePromoCode(id, payload),
    onSuccess: async () => {
      toast.success('Промокод обновлён');
      closeForm();
      await queryClient.invalidateQueries({ queryKey: ownerKeys.promos(hotelId) });
    },
    onError: (error) => {
      setFormError(getErrorMessage(error));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => removePromoCode(id),
    onSuccess: async () => {
      toast.success('Промокод удалён');
      setDeleteTarget(null);
      setDeleteError(null);
      await queryClient.invalidateQueries({ queryKey: ownerKeys.promos(hotelId) });
    },
    onError: (error) => {
      const message = getErrorMessage(error);
      setDeleteTarget(null);
      setDeleteError(message);
      toast.error(message);
    },
  });

  const formPending = createMutation.isPending || updateMutation.isPending;

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (formPending) {
      return;
    }

    const nextErrors: FormErrors = {};
    const normalizedCode = code.trim().toUpperCase();
    if (!/^[A-Z0-9_-]{3,32}$/.test(normalizedCode)) {
      nextErrors.code =
        'Код должен содержать 3–32 символа: латиница A-Z, цифры, дефис или подчёркивание';
    }

    const rawDiscount = discountValue.trim().replace(',', '.');
    const parsedDiscount = rawDiscount === '' ? NaN : Number(rawDiscount);
    if (!Number.isFinite(parsedDiscount) || parsedDiscount <= 0) {
      nextErrors.discount_value = 'Укажите размер скидки больше 0';
    } else if (discountType === 'percent' && parsedDiscount > 100) {
      nextErrors.discount_value = 'Скидка в процентах должна быть больше 0 и не превышать 100';
    } else if (discountType === 'fixed' && parsedDiscount > 1_000_000) {
      nextErrors.discount_value = 'Фиксированная скидка должна быть больше 0 и не превышать 1 000 000';
    }

    const from = validFrom.trim();
    const until = validUntil.trim();
    if (!from) {
      nextErrors.valid_from = 'Укажите дату начала действия';
    }
    if (!until) {
      nextErrors.valid_until = 'Укажите дату окончания действия';
    }
    if (from && until && from > until) {
      nextErrors.valid_until = 'Дата начала действия не может быть позже даты окончания';
    }

    const rawMaxUses = maxUses.trim();
    let parsedMaxUses: number | null = null;
    if (rawMaxUses !== '') {
      const numericMaxUses = Number(rawMaxUses);
      if (!Number.isInteger(numericMaxUses) || numericMaxUses < 1) {
        nextErrors.max_uses = 'Максимум использований — целое число от 1';
      } else if (editingPromo && numericMaxUses < editingPromo.used_count) {
        nextErrors.max_uses = 'Лимит использований не может быть меньше уже использованного количества';
      } else {
        parsedMaxUses = numericMaxUses;
      }
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    setFormError(null);

    const payload: PromoCodeCreateRequest = {
      code: normalizedCode,
      discount_type: discountType,
      discount_value: parsedDiscount,
      valid_from: from,
      valid_until: until,
      max_uses: parsedMaxUses,
      is_active: isActive,
    };

    if (editingPromo) {
      updateMutation.mutate({ id: editingPromo.id, payload });
    } else {
      createMutation.mutate(payload);
    }
  };

  const promos = promosQuery.data ?? [];
  const today = todayISO();

  return (
    <section
      className="owner-manager"
      aria-label={hotelName ? `Промокоды отеля ${hotelName}` : 'Промокоды'}
    >
      <div className="owner-manager__toolbar">
        <Button icon={Plus} onClick={openCreateForm}>
          Добавить промокод
        </Button>
      </div>

      {deleteError && (
        <Alert variant="error" title="Не удалось удалить промокод">
          {deleteError}
        </Alert>
      )}

      {promosQuery.isLoading ? (
        <div className="owner-manager__list">
          <Skeleton height={72} />
          <Skeleton height={72} />
        </div>
      ) : promosQuery.isError ? (
        <ErrorState
          title="Не удалось загрузить промокоды"
          message={getErrorMessage(promosQuery.error)}
          onRetry={() => void promosQuery.refetch()}
        />
      ) : promos.length === 0 ? (
        <EmptyState
          icon={TicketPercent}
          title="Промокодов пока нет"
          description="Создайте промокод со скидкой для гостей — он поможет привлечь новые бронирования."
        />
      ) : (
        <ul className="owner-manager__list">
          {promos.map((promo) => {
            const status = resolvePromoStatus(promo, today);
            return (
              <li key={promo.id} className="owner-manager__item">
                <div className="owner-manager__item-info">
                  <div className="owner-manager__item-title">
                    <Badge variant="primary" className="owner-promo-code">
                      {promo.code}
                    </Badge>
                    <strong>{formatDiscount(promo.discount_type, promo.discount_value)}</strong>
                    <span>
                      {formatDateShort(promo.valid_from)} — {formatDateShort(promo.valid_until)}
                    </span>
                  </div>
                  <div className="owner-manager__item-meta">
                    <span>
                      {promo.used_count} /{' '}
                      {promo.max_uses === null ? 'без ограничения' : promo.max_uses}
                    </span>
                    <Badge variant={status.variant}>{status.label}</Badge>
                  </div>
                </div>
                <div className="owner-manager__item-actions">
                  <IconButton
                    icon={Pencil}
                    label={`Редактировать промокод ${promo.code}`}
                    size="sm"
                    onClick={() => openEditForm(promo)}
                  />
                  <IconButton
                    icon={Trash2}
                    label={`Удалить промокод ${promo.code}`}
                    variant="danger"
                    size="sm"
                    onClick={() => {
                      setDeleteError(null);
                      setDeleteTarget(promo);
                    }}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <Modal
        open={formOpen}
        onClose={() => {
          if (!formPending) {
            closeForm();
          }
        }}
        title={editingPromo ? 'Редактировать промокод' : 'Добавить промокод'}
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={closeForm} disabled={formPending}>
              Отмена
            </Button>
            <Button type="submit" form="owner-promo-form" loading={formPending}>
              {editingPromo ? 'Сохранить' : 'Создать промокод'}
            </Button>
          </>
        }
      >
        <form id="owner-promo-form" className="owner-form" onSubmit={handleSubmit} noValidate>
          {formError && (
            <Alert variant="error" title="Не удалось выполнить действие">
              {formError}
            </Alert>
          )}

          <div className="owner-form__grid">
            <Field
              label="Код промокода"
              required
              error={errors.code}
              className="owner-form__full"
            >
              <Input
                name="code"
                maxLength={32}
                value={code}
                placeholder="Например, SUMMER10"
                autoComplete="off"
                onChange={(event) => {
                  clearError('code');
                  setCode(event.target.value);
                }}
              />
            </Field>

            <Field label="Тип скидки" required>
              <Select
                name="discount_type"
                value={discountType}
                onChange={(event) => {
                  clearError('discount_value');
                  setDiscountType(event.target.value as DiscountType);
                }}
              >
                <option value="percent">Процент</option>
                <option value="fixed">Фиксированная сумма, ₽</option>
              </Select>
            </Field>

            <Field
              label="Размер скидки"
              required
              error={errors.discount_value}
              hint={discountType === 'percent' ? 'От 1 до 100%' : 'До 1 000 000 ₽'}
            >
              <Input
                name="discount_value"
                type="number"
                min={0.01}
                step={0.01}
                value={discountValue}
                onChange={(event) => {
                  clearError('discount_value');
                  setDiscountValue(event.target.value);
                }}
              />
            </Field>

            <Field label="Дата начала действия" required error={errors.valid_from}>
              <Input
                name="valid_from"
                type="date"
                value={validFrom}
                onChange={(event) => {
                  clearError('valid_from');
                  clearError('valid_until');
                  setValidFrom(event.target.value);
                }}
              />
            </Field>

            <Field label="Дата окончания действия" required error={errors.valid_until}>
              <Input
                name="valid_until"
                type="date"
                value={validUntil}
                onChange={(event) => {
                  clearError('valid_until');
                  setValidUntil(event.target.value);
                }}
              />
            </Field>

            <Field
              label="Максимум использований"
              error={errors.max_uses}
              hint={
                editingPromo
                  ? `Не меньше уже использованного количества: ${editingPromo.used_count}`
                  : 'Оставьте пустым, чтобы не ограничивать количество использований'
              }
            >
              <Input
                name="max_uses"
                type="number"
                min={1}
                step={1}
                value={maxUses}
                onChange={(event) => {
                  clearError('max_uses');
                  setMaxUses(event.target.value);
                }}
              />
            </Field>

            <div className="owner-form__full">
              <Toggle
                checked={isActive}
                onChange={setIsActive}
                label="Промокод активен"
              />
            </div>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => {
          if (!deleteMutation.isPending) {
            setDeleteTarget(null);
          }
        }}
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget.id);
          }
        }}
        title="Удалить промокод?"
        description={
          deleteTarget
            ? `Промокод ${deleteTarget.code} будет удалён. Уже оформленные брони с этим промокодом не изменятся.`
            : undefined
        }
        confirmLabel="Удалить"
        cancelLabel="Оставить"
        loading={deleteMutation.isPending}
      />
    </section>
  );
}
