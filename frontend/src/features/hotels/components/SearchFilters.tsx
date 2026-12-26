import { useEffect, useState, type FormEvent } from 'react';
import { RotateCcw } from 'lucide-react';
import { Button } from '../../../components/ui/Button';
import { Field } from '../../../components/ui/Field';
import { Input } from '../../../components/ui/Input';
import { Skeleton } from '../../../components/ui/Skeleton';
import { AmenityIcon } from '../../../lib/amenityIcons';
import { cn } from '../../../lib/utils';
import type { Amenity } from '../../../types/api';

export const RATING_RADIOS = [
  { value: 0, label: 'Любой' },
  { value: 8, label: '8+' },
  { value: 9, label: '9+' },
  { value: 7, label: '7+' },
] as const;

export interface SearchFiltersProps {
  minPrice?: number;
  maxPrice?: number;
  minRating?: number;
  selectedAmenities: string[];
  amenities: Amenity[];
  amenitiesLoading?: boolean;
  onPriceChange: (next: { minPrice?: number; maxPrice?: number }) => void;
  onRatingChange: (rating?: number) => void;
  onAmenitiesChange: (codes: string[]) => void;
  onReset: () => void;
  idPrefix?: string;
  className?: string;
  onApplied?: () => void;
}

function parsePrice(raw: string): number | undefined | null {
  const trimmed = raw.trim();
  if (!trimmed) {
    return undefined;
  }
  const value = Number(trimmed);
  if (!Number.isFinite(value) || value < 0) {
    return null;
  }
  return value;
}

export function SearchFilters({
  minPrice,
  maxPrice,
  minRating,
  selectedAmenities,
  amenities,
  amenitiesLoading = false,
  onPriceChange,
  onRatingChange,
  onAmenitiesChange,
  onReset,
  idPrefix = 'search',
  className,
  onApplied,
}: SearchFiltersProps) {
  const [minPriceInput, setMinPriceInput] = useState(minPrice !== undefined ? String(minPrice) : '');
  const [maxPriceInput, setMaxPriceInput] = useState(maxPrice !== undefined ? String(maxPrice) : '');
  const [priceError, setPriceError] = useState<string | null>(null);

  useEffect(() => {
    setMinPriceInput(minPrice !== undefined ? String(minPrice) : '');
    setMaxPriceInput(maxPrice !== undefined ? String(maxPrice) : '');
  }, [minPrice, maxPrice]);

  const handlePriceSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const parsedMin = parsePrice(minPriceInput);
    const parsedMax = parsePrice(maxPriceInput);

    if (parsedMin === null || parsedMax === null) {
      setPriceError('Введите корректную цену (неотрицательное число)');
      return;
    }
    if (
      parsedMin !== undefined &&
      parsedMax !== undefined &&
      parsedMin > parsedMax
    ) {
      setPriceError('Минимальная цена не может быть больше максимальной');
      return;
    }

    setPriceError(null);
    onPriceChange({ minPrice: parsedMin, maxPrice: parsedMax });
    onApplied?.();
  };

  const handleReset = () => {
    setPriceError(null);
    setMinPriceInput('');
    setMaxPriceInput('');
    onReset();
  };

  const toggleAmenity = (code: string) => {
    const next = selectedAmenities.includes(code)
      ? selectedAmenities.filter((item) => item !== code)
      : [...selectedAmenities, code];
    onAmenitiesChange(next);
  };

  const ratingName = `${idPrefix}-rating`;

  return (
    <div className={cn('search-filters', className)}>
      <div className="search-filters__section">
        <h3 className="search-filters__title">Цена за ночь, ₽</h3>
        <form className="search-filters__price" onSubmit={handlePriceSubmit} noValidate>
          <div className="search-filters__price-row">
            <Field label="От" htmlFor={`${idPrefix}-min-price`}>
              <Input
                id={`${idPrefix}-min-price`}
                type="number"
                inputMode="numeric"
                min={0}
                step={100}
                placeholder="0"
                aria-label="Минимальная цена"
                value={minPriceInput}
                error={Boolean(priceError)}
                onChange={(event) => setMinPriceInput(event.target.value)}
              />
            </Field>
            <Field label="До" htmlFor={`${idPrefix}-max-price`}>
              <Input
                id={`${idPrefix}-max-price`}
                type="number"
                inputMode="numeric"
                min={0}
                step={100}
                placeholder="Любая"
                aria-label="Максимальная цена"
                value={maxPriceInput}
                error={Boolean(priceError)}
                onChange={(event) => setMaxPriceInput(event.target.value)}
              />
            </Field>
          </div>
          {priceError && (
            <p className="search-filters__error" role="alert">
              {priceError}
            </p>
          )}
          <Button type="submit" variant="secondary" size="sm" block>
            Применить
          </Button>
        </form>
      </div>

      <div className="search-filters__section">
        <h3 className="search-filters__title">Рейтинг</h3>
        <div className="search-filters__radios" role="radiogroup" aria-label="Минимальный рейтинг">
          {RATING_RADIOS.map((option) => {
            const checked = (minRating ?? 0) === option.value;
            const inputId = `${ratingName}-${option.value}`;
            return (
              <label key={option.value} htmlFor={inputId} className="filter-check">
                <input
                  id={inputId}
                  type="radio"
                  name={ratingName}
                  value={option.value}
                  checked={checked}
                  onChange={() => onRatingChange(option.value || undefined)}
                />
                <span>{option.label}</span>
              </label>
            );
          })}
        </div>
      </div>

      <div className="search-filters__section">
        <h3 className="search-filters__title">Удобства</h3>
        {amenitiesLoading ? (
          <div className="search-filters__amenity-skeletons" aria-hidden="true">
            {Array.from({ length: 5 }, (_, index) => (
              <Skeleton key={index} height={22} width="70%" />
            ))}
          </div>
        ) : (
          <div className="search-filters__amenities">
            {amenities.map((amenity) => {
              const inputId = `${idPrefix}-amenity-${amenity.code}`;
              return (
                <label key={amenity.code} htmlFor={inputId} className="filter-check">
                  <input
                    id={inputId}
                    type="checkbox"
                    value={amenity.code}
                    checked={selectedAmenities.includes(amenity.code)}
                    onChange={() => toggleAmenity(amenity.code)}
                  />
                  <AmenityIcon code={amenity.code} icon={amenity.icon} size={16} />
                  <span>{amenity.name}</span>
                </label>
              );
            })}
          </div>
        )}
      </div>

      <Button
        type="button"
        variant="ghost"
        icon={RotateCcw}
        className="search-filters__reset"
        onClick={handleReset}
      >
        Сбросить фильтры
      </Button>
    </div>
  );
}
