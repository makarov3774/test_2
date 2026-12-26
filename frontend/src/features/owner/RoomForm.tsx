import { useEffect, useState, type FormEvent } from 'react';
import { Field } from '../../components/ui/Field';
import { Input } from '../../components/ui/Input';
import { Textarea } from '../../components/ui/Textarea';
import type { AmenityOption } from '../../lib/constants';
import type { RoomType, RoomTypeCreateRequest } from '../../types/api';

export interface RoomFormValues {
  name: string;
  description: string;
  capacity: string;
  beds: string;
  size_m2: string;
  price_per_night: string;
  total_units: string;
  amenities: string[];
}

export const EMPTY_ROOM_FORM_VALUES: RoomFormValues = {
  name: '',
  description: '',
  capacity: '2',
  beds: '',
  size_m2: '',
  price_per_night: '',
  total_units: '1',
  amenities: [],
};

export function roomToFormValues(room: RoomType): RoomFormValues {
  return {
    name: room.name,
    description: room.description,
    capacity: String(room.capacity),
    beds: room.beds,
    size_m2: room.size_m2 > 0 ? String(room.size_m2) : '',
    price_per_night: String(room.price_per_night),
    total_units: String(room.total_units),
    amenities: [...room.amenities],
  };
}

type FormErrors = Record<string, string>;

function parseIntStrict(value: string): number | null {
  const trimmed = value.trim();
  if (!/^-?\d+$/.test(trimmed)) {
    return null;
  }
  const parsed = Number(trimmed);
  return Number.isSafeInteger(parsed) ? parsed : null;
}

function parseNumberStrict(value: string): number | null {
  const trimmed = value.trim().replace(',', '.');
  if (!trimmed) {
    return null;
  }
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

function validate(values: RoomFormValues): FormErrors {
  const errors: FormErrors = {};
  const name = values.name.trim();
  const beds = values.beds.trim();

  if (!name) {
    errors.name = 'Укажите название категории';
  } else if (name.length > 120) {
    errors.name = 'Название не должно превышать 120 символов';
  }

  if (values.description.trim().length > 2000) {
    errors.description = 'Описание не должно превышать 2000 символов';
  }

  const capacity = parseIntStrict(values.capacity);
  if (capacity === null || capacity < 1 || capacity > 10) {
    errors.capacity = 'Укажите вместимость от 1 до 10 гостей';
  }

  if (!beds) {
    errors.beds = 'Опишите кровати (например, «1 двуспальная кровать»)';
  } else if (beds.length > 120) {
    errors.beds = 'Описание кроватей не должно превышать 120 символов';
  }

  if (values.size_m2.trim().length > 0) {
    const size = parseNumberStrict(values.size_m2);
    if (size === null || size <= 0 || size > 1000) {
      errors.size_m2 = 'Укажите площадь больше 0 и не больше 1000 м²';
    }
  }

  const price = parseNumberStrict(values.price_per_night);
  if (price === null || price <= 0) {
    errors.price_per_night = 'Укажите цену больше 0';
  } else if (price > 1_000_000) {
    errors.price_per_night = 'Цена не должна превышать 1 000 000 ₽';
  }

  const totalUnits = parseIntStrict(values.total_units);
  if (totalUnits === null || totalUnits < 1) {
    errors.total_units = 'Количество номеров должно быть не меньше 1';
  } else if (totalUnits > 1000) {
    errors.total_units = 'Количество номеров не должно превышать 1000';
  }

  return errors;
}

export interface RoomFormProps {
  initialValues: RoomFormValues;
  onSubmit: (payload: RoomTypeCreateRequest) => void | Promise<void>;
  amenities: AmenityOption[];
  formId: string;
  submitting?: boolean;
}

export function RoomForm({
  initialValues,
  onSubmit,
  amenities,
  formId,
  submitting = false,
}: RoomFormProps) {
  const [values, setValues] = useState<RoomFormValues>(initialValues);
  const [errors, setErrors] = useState<FormErrors>({});

  useEffect(() => {
    setValues(initialValues);
    setErrors({});
  }, [initialValues]);

  const clearError = (key: string) => {
    setErrors((prev) => {
      if (!(key in prev)) {
        return prev;
      }
      const next = { ...prev };
      delete next[key];
      return next;
    });
  };

  const update = (key: keyof RoomFormValues, value: string) => {
    clearError(key);
    setValues((prev) => ({ ...prev, [key]: value }));
  };

  const toggleAmenity = (code: string) => {
    setValues((prev) => ({
      ...prev,
      amenities: prev.amenities.includes(code)
        ? prev.amenities.filter((item) => item !== code)
        : [...prev.amenities, code],
    }));
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) {
      return;
    }
    const nextErrors = validate(values);
    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }
    setErrors({});

    const sizeRaw = values.size_m2.trim();
    const payload = {
      name: values.name.trim(),
      description: values.description.trim(),
      capacity: parseIntStrict(values.capacity) ?? 1,
      beds: values.beds.trim(),
      price_per_night: parseNumberStrict(values.price_per_night) ?? 0,
      total_units: parseIntStrict(values.total_units) ?? 1,
      amenities: values.amenities,
      ...(sizeRaw ? { size_m2: parseNumberStrict(sizeRaw) ?? 0 } : {}),
    } as RoomTypeCreateRequest;

    void onSubmit(payload);
  };

  return (
    <form id={formId} className="owner-form" onSubmit={handleSubmit} noValidate>
      <div className="owner-form__grid">
        <Field label="Название категории" required error={errors.name}>
          <Input
            name="room-name"
            value={values.name}
            maxLength={120}
            placeholder="Например, Стандарт"
            onChange={(event) => update('name', event.target.value)}
          />
        </Field>

        <Field label="Вместимость, гостей" required error={errors.capacity}>
          <Input
            name="capacity"
            type="number"
            min={1}
            max={10}
            step={1}
            value={values.capacity}
            onChange={(event) => update('capacity', event.target.value)}
          />
        </Field>

        <Field label="Кровати" required error={errors.beds} hint="Например: 1 двуспальная кровать">
          <Input
            name="beds"
            value={values.beds}
            maxLength={120}
            placeholder="1 двуспальная кровать"
            onChange={(event) => update('beds', event.target.value)}
          />
        </Field>

        <Field label="Площадь, м²" error={errors.size_m2} hint="Необязательно">
          <Input
            name="size_m2"
            type="number"
            min={0}
            max={1000}
            step="0.1"
            value={values.size_m2}
            placeholder="24"
            onChange={(event) => update('size_m2', event.target.value)}
          />
        </Field>

        <Field label="Цена за ночь, ₽" required error={errors.price_per_night}>
          <Input
            name="price_per_night"
            type="number"
            min={0}
            max={1000000}
            step="0.01"
            value={values.price_per_night}
            placeholder="12500"
            onChange={(event) => update('price_per_night', event.target.value)}
          />
        </Field>

        <Field label="Всего номеров" required error={errors.total_units}>
          <Input
            name="total_units"
            type="number"
            min={1}
            max={1000}
            step={1}
            value={values.total_units}
            onChange={(event) => update('total_units', event.target.value)}
          />
        </Field>

        <Field label="Описание" error={errors.description} className="owner-form__full">
          <Textarea
            name="room-description"
            rows={3}
            maxLength={2000}
            value={values.description}
            placeholder="Уютный номер с видом во двор"
            onChange={(event) => update('description', event.target.value)}
          />
        </Field>
      </div>

      <fieldset className="owner-fieldset">
        <legend className="owner-fieldset__legend">Удобства номера</legend>
        <div className="owner-checkbox-grid">
          {amenities.map((amenity) => (
            <label key={amenity.code} className="owner-checkbox">
              <input
                type="checkbox"
                checked={values.amenities.includes(amenity.code)}
                onChange={() => toggleAmenity(amenity.code)}
              />
              <span>{amenity.name}</span>
            </label>
          ))}
        </div>
      </fieldset>
    </form>
  );
}
