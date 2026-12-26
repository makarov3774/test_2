import { useEffect, useId, useMemo, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Search } from 'lucide-react';
import { Button } from '../../../components/ui/Button';
import { Field } from '../../../components/ui/Field';
import { Input } from '../../../components/ui/Input';
import { Select } from '../../../components/ui/Select';
import { GUESTS_OPTIONS } from '../../../lib/constants';
import { addDaysISO, todayISO } from '../../../lib/format';
import { cn } from '../../../lib/utils';
import type { City } from '../../../types/api';
import { getCities, hotelKeys } from '../api';
import { getDefaultStay, isValidISODate, minCheckoutFor } from '../stay';

export interface SearchBarSubmitValues {
  city: string;
  check_in: string;
  check_out: string;
  guests: number;
}

export interface SearchBarProps {
  variant?: 'hero' | 'compact';
  initialCity?: string;
  initialCheckIn?: string;
  initialCheckOut?: string;
  initialGuests?: number;
  cities?: City[];
  onSearch?: (values: SearchBarSubmitValues) => void;
  className?: string;
}

interface SearchErrors {
  check_in?: string;
  check_out?: string;
  guests?: string;
}

export function SearchBar({
  variant = 'compact',
  initialCity = '',
  initialCheckIn,
  initialCheckOut,
  initialGuests,
  cities,
  onSearch,
  className,
}: SearchBarProps) {
  const navigate = useNavigate();
  const listId = useId();
  const defaults = useMemo(() => getDefaultStay(), []);

  const citiesQuery = useQuery({
    queryKey: hotelKeys.cities,
    queryFn: getCities,
    enabled: cities === undefined,
  });
  const cityOptions = cities ?? citiesQuery.data ?? [];

  const [city, setCity] = useState(initialCity);
  const [checkIn, setCheckIn] = useState(() =>
    isValidISODate(initialCheckIn) ? initialCheckIn : defaults.check_in,
  );
  const [checkOut, setCheckOut] = useState(() => {
    const validIn = isValidISODate(initialCheckIn) ? initialCheckIn : undefined;
    if (isValidISODate(initialCheckOut) && (!validIn || initialCheckOut > validIn)) {
      return initialCheckOut;
    }
    return validIn ? addDaysISO(validIn, 1) : defaults.check_out;
  });
  const [guests, setGuests] = useState(initialGuests ?? defaults.guests);
  const [errors, setErrors] = useState<SearchErrors>({});

  useEffect(() => {
    setCity(initialCity);
  }, [initialCity]);

  useEffect(() => {
    if (initialCheckIn !== undefined) {
      const validIn = isValidISODate(initialCheckIn) ? initialCheckIn : undefined;
      const nextCheckIn = validIn ?? defaults.check_in;
      setCheckIn(nextCheckIn);
      setCheckOut(() => {
        if (
          isValidISODate(initialCheckOut) &&
          (!validIn || initialCheckOut > validIn) &&
          initialCheckOut > nextCheckIn
        ) {
          return initialCheckOut;
        }
        if (!validIn && isValidISODate(initialCheckOut) && initialCheckOut > nextCheckIn) {
          return initialCheckOut;
        }
        return validIn ? addDaysISO(validIn, 1) : defaults.check_out;
      });
    }
  }, [initialCheckIn, initialCheckOut, defaults.check_in, defaults.check_out]);

  useEffect(() => {
    if (initialGuests !== undefined) {
      setGuests(initialGuests);
    }
  }, [initialGuests]);

  const handleCheckInChange = (value: string) => {
    setCheckIn(value);
    setErrors((current) => ({ ...current, check_in: undefined, check_out: undefined }));
    if (isValidISODate(value) && checkOut && checkOut <= value) {
      setCheckOut(addDaysISO(value, 1));
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors: SearchErrors = {};
    const today = todayISO();

    if (!checkIn) {
      nextErrors.check_in = 'Выберите дату заезда';
    } else if (checkIn < today) {
      nextErrors.check_in = 'Дата заезда не может быть в прошлом';
    }

    if (!checkOut) {
      nextErrors.check_out = 'Выберите дату выезда';
    } else if (checkIn && checkOut <= checkIn) {
      nextErrors.check_out = 'Дата выезда должна быть позже даты заезда';
    }

    if (!Number.isInteger(guests) || guests < 1 || guests > 10) {
      nextErrors.guests = 'Выберите количество гостей от 1 до 10';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    const values: SearchBarSubmitValues = {
      city: city.trim(),
      check_in: checkIn,
      check_out: checkOut,
      guests,
    };

    if (onSearch) {
      onSearch(values);
      return;
    }

    const params = new URLSearchParams();
    if (values.city) {
      params.set('city', values.city);
    }
    params.set('check_in', values.check_in);
    params.set('check_out', values.check_out);
    params.set('guests', String(values.guests));
    navigate(`/search?${params.toString()}`);
  };

  return (
    <form
      className={cn('search-bar', `search-bar--${variant}`, className)}
      onSubmit={handleSubmit}
      noValidate
      role="search"
      aria-label="Поиск отелей"
    >
      <div className="search-bar__fields">
        <Field label="Город или направление" className="search-bar__field search-bar__field--city">
          <Input
            type="text"
            value={city}
            onChange={(event) => setCity(event.target.value)}
            placeholder="Куда едем?"
            list={listId}
            autoComplete="off"
          />
          <datalist id={listId}>
            {cityOptions.map((cityItem) => (
              <option key={`${cityItem.name}-${cityItem.country}`} value={cityItem.name} />
            ))}
          </datalist>
        </Field>

        <Field
          label="Заезд"
          error={errors.check_in}
          className="search-bar__field search-bar__field--date"
        >
          <Input
            type="date"
            value={checkIn}
            min={todayISO()}
            onChange={(event) => handleCheckInChange(event.target.value)}
          />
        </Field>

        <Field
          label="Выезд"
          error={errors.check_out}
          className="search-bar__field search-bar__field--date"
        >
          <Input
            type="date"
            value={checkOut}
            min={minCheckoutFor(checkIn)}
            onChange={(event) => {
              setCheckOut(event.target.value);
              setErrors((current) => ({ ...current, check_out: undefined }));
            }}
          />
        </Field>

        <Field label="Гости" error={errors.guests} className="search-bar__field search-bar__field--guests">
          <Select
            value={guests}
            onChange={(event) => setGuests(Number(event.target.value))}
          >
            {GUESTS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <Button
        type="submit"
        variant="primary"
        size={variant === 'hero' ? 'lg' : 'md'}
        icon={Search}
        className="search-bar__submit"
      >
        Найти
      </Button>
    </form>
  );
}

export const HotelSearchBar = SearchBar;
