import { useEffect, useState, type FormEvent } from 'react';
import { ImageOff, Plus, Trash2 } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Field } from '../../components/ui/Field';
import { IconButton } from '../../components/ui/IconButton';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Textarea } from '../../components/ui/Textarea';
import type { AmenityOption } from '../../lib/constants';
import { pluralize } from '../../lib/utils';
import type { HotelDetail, OwnerHotelCreateRequest } from '../../types/api';

export interface HotelFormValues {
  name: string;
  description: string;
  city: string;
  country: string;
  address: string;
  stars: number;
  amenity_codes: string[];
  photos: string[];
}

export const EMPTY_HOTEL_FORM_VALUES: HotelFormValues = {
  name: '',
  description: '',
  city: '',
  country: 'Россия',
  address: '',
  stars: 3,
  amenity_codes: [],
  photos: [''],
};

export function hotelToFormValues(hotel: HotelDetail): HotelFormValues {
  const urls = [...hotel.photos]
    .sort((a, b) => a.position - b.position || a.id - b.id)
    .map((photo) => photo.url);
  return {
    name: hotel.name,
    description: hotel.description,
    city: hotel.city,
    country: hotel.country,
    address: hotel.address,
    stars: hotel.stars,
    amenity_codes: [...hotel.amenity_codes],
    photos: urls.length > 0 ? urls : [''],
  };
}

type FormErrors = Record<string, string>;

function isValidHttpUrl(value: string): boolean {
  try {
    const parsed = new URL(value);
    return parsed.protocol === 'http:' || parsed.protocol === 'https:';
  } catch {
    return false;
  }
}

function validate(values: HotelFormValues): FormErrors {
  const errors: FormErrors = {};
  const name = values.name.trim();
  const city = values.city.trim();
  const country = values.country.trim();
  const address = values.address.trim();

  if (!name) {
    errors.name = 'Укажите название отеля';
  } else if (name.length > 200) {
    errors.name = 'Название не должно превышать 200 символов';
  }

  if (!city) {
    errors.city = 'Укажите город';
  } else if (city.length > 120) {
    errors.city = 'Название города не должно превышать 120 символов';
  }

  if (!country) {
    errors.country = 'Укажите страну';
  } else if (country.length > 100) {
    errors.country = 'Название страны не должно превышать 100 символов';
  }

  if (!address) {
    errors.address = 'Укажите адрес';
  } else if (address.length > 255) {
    errors.address = 'Адрес не должен превышать 255 символов';
  }

  if (!Number.isInteger(values.stars) || values.stars < 1 || values.stars > 5) {
    errors.stars = 'Выберите звёздность от 1 до 5';
  }

  if (values.description.length > 5000) {
    errors.description = 'Описание не должно превышать 5000 символов';
  }

  let validPhotos = 0;
  values.photos.forEach((rawUrl, index) => {
    const url = rawUrl.trim();
    if (!url) {
      return;
    }
    if (url.length > 500 || !isValidHttpUrl(url)) {
      errors[`photo-${index}`] = 'Укажите корректную ссылку http:// или https://';
    } else {
      validPhotos += 1;
    }
  });

  if (validPhotos === 0 && !errors.photos) {
    errors.photos = 'Добавьте хотя бы одно фото';
  }

  return errors;
}

function PhotoPreview({ url }: { url: string }) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [url]);

  const trimmed = url.trim();
  const valid = trimmed.length > 0 && isValidHttpUrl(trimmed);

  if (!valid || failed) {
    return (
      <div className="owner-photo-preview owner-photo-preview--empty" aria-hidden="true">
        <ImageOff size={20} />
      </div>
    );
  }

  return (
    <div className="owner-photo-preview">
      <img src={trimmed} alt="Предпросмотр фотографии" onError={() => setFailed(true)} />
    </div>
  );
}

export interface HotelFormProps {
  initialValues: HotelFormValues;
  onSubmit: (payload: OwnerHotelCreateRequest) => void | Promise<void>;
  amenities: AmenityOption[];
  formId: string;
  submitting?: boolean;
}

export function HotelForm({
  initialValues,
  onSubmit,
  amenities,
  formId,
  submitting = false,
}: HotelFormProps) {
  const [values, setValues] = useState<HotelFormValues>(initialValues);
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

    const photos = values.photos
      .map((url) => url.trim())
      .filter((url) => url.length > 0)
      .map((url, position) => ({ url, alt: '', position }));

    const payload: OwnerHotelCreateRequest = {
      name: values.name.trim(),
      description: values.description.trim(),
      city: values.city.trim(),
      country: values.country.trim(),
      address: values.address.trim(),
      stars: values.stars,
      amenity_codes: values.amenity_codes,
      photos,
    };

    void onSubmit(payload);
  };

  const toggleAmenity = (code: string) => {
    setValues((prev) => ({
      ...prev,
      amenity_codes: prev.amenity_codes.includes(code)
        ? prev.amenity_codes.filter((item) => item !== code)
        : [...prev.amenity_codes, code],
    }));
  };

  const updatePhoto = (index: number, url: string) => {
    clearError(`photo-${index}`);
    clearError('photos');
    setValues((prev) => ({
      ...prev,
      photos: prev.photos.map((item, i) => (i === index ? url : item)),
    }));
  };

  const addPhoto = () => {
    clearError('photos');
    setValues((prev) => ({ ...prev, photos: [...prev.photos, ''] }));
  };

  const removePhoto = (index: number) => {
    clearError('photos');
    setErrors((prev) => {
      if (!Object.keys(prev).some((key) => key.startsWith('photo-'))) {
        return prev;
      }
      return {};
    });
    setValues((prev) => ({
      ...prev,
      photos: prev.photos.length > 1 ? prev.photos.filter((_, i) => i !== index) : [''],
    }));
  };

  return (
    <form id={formId} className="owner-form" onSubmit={handleSubmit} noValidate>
      <div className="owner-form__grid">
        <Field label="Название отеля" required error={errors.name}>
          <Input
            name="name"
            value={values.name}
            maxLength={200}
            placeholder="Например, Гранд Аврора"
            onChange={(event) => {
              clearError('name');
              setValues((prev) => ({ ...prev, name: event.target.value }));
            }}
          />
        </Field>

        <Field label="Звёздность" required error={errors.stars}>
          <Select
            name="stars"
            value={String(values.stars)}
            onChange={(event) => {
              clearError('stars');
              setValues((prev) => ({ ...prev, stars: Number(event.target.value) }));
            }}
          >
            {[1, 2, 3, 4, 5].map((star) => (
              <option key={star} value={star}>
                {star} {pluralize(star, ['звезда', 'звезды', 'звёзд'])}
              </option>
            ))}
          </Select>
        </Field>

        <Field label="Город" required error={errors.city}>
          <Input
            name="city"
            value={values.city}
            maxLength={120}
            placeholder="Москва"
            onChange={(event) => {
              clearError('city');
              setValues((prev) => ({ ...prev, city: event.target.value }));
            }}
          />
        </Field>

        <Field label="Страна" required error={errors.country}>
          <Input
            name="country"
            value={values.country}
            maxLength={100}
            onChange={(event) => {
              clearError('country');
              setValues((prev) => ({ ...prev, country: event.target.value }));
            }}
          />
        </Field>

        <Field label="Адрес" required error={errors.address} className="owner-form__full">
          <Input
            name="address"
            value={values.address}
            maxLength={255}
            placeholder="ул. Тверская, 12"
            onChange={(event) => {
              clearError('address');
              setValues((prev) => ({ ...prev, address: event.target.value }));
            }}
          />
        </Field>

        <Field label="Описание" error={errors.description} className="owner-form__full">
          <Textarea
            name="description"
            rows={4}
            maxLength={5000}
            value={values.description}
            placeholder="Расскажите гостям об отеле, расположении и особенностях"
            onChange={(event) => {
              clearError('description');
              setValues((prev) => ({ ...prev, description: event.target.value }));
            }}
          />
        </Field>
      </div>

      <fieldset className="owner-fieldset">
        <legend className="owner-fieldset__legend">Удобства отеля</legend>
        <div className="owner-checkbox-grid">
          {amenities.map((amenity) => (
            <label key={amenity.code} className="owner-checkbox">
              <input
                type="checkbox"
                checked={values.amenity_codes.includes(amenity.code)}
                onChange={() => toggleAmenity(amenity.code)}
              />
              <span>{amenity.name}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="owner-fieldset">
        <legend className="owner-fieldset__legend">Фотографии</legend>
        <p className="owner-hint">
          Добавьте минимум одну ссылку на изображение (http:// или https://). Первое фото станет
          главным.
        </p>
        <div className="owner-photo-list">
          {values.photos.map((url, index) => (
            <div className="owner-photo-row" key={index}>
              <PhotoPreview url={url} />
              <div className="owner-photo-row__field">
                <Field label={`Ссылка на фото ${index + 1}`} error={errors[`photo-${index}`]}>
                  <Input
                    type="url"
                    inputMode="url"
                    value={url}
                    placeholder="https://images.example.com/hotel.jpg"
                    onChange={(event) => updatePhoto(index, event.target.value)}
                  />
                </Field>
              </div>
              <IconButton
                icon={Trash2}
                label={`Удалить фото ${index + 1}`}
                variant="danger"
                size="sm"
                disabled={values.photos.length <= 1 || submitting}
                onClick={() => removePhoto(index)}
              />
            </div>
          ))}
        </div>
        {errors.photos && (
          <p className="field__error" role="alert">
            {errors.photos}
          </p>
        )}
        <Button
          variant="secondary"
          size="sm"
          icon={Plus}
          onClick={addPhoto}
          disabled={values.photos.length >= 20}
        >
          Добавить фото
        </Button>
      </fieldset>
    </form>
  );
}
