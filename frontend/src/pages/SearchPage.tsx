import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Filter, SearchX } from 'lucide-react';
import { getErrorMessage } from '../api/client';
import { Button } from '../components/ui/Button';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { Field } from '../components/ui/Field';
import { Modal } from '../components/ui/Modal';
import { Pagination } from '../components/ui/Pagination';
import { Select } from '../components/ui/Select';
import { AMENITIES, PAGE_SIZE } from '../lib/constants';
import { pluralize } from '../lib/utils';
import type { Amenity, HotelSort, SearchParams } from '../types/api';
import {
  buildStayQueryString,
  getAmenities,
  hotelKeys,
  HotelCard,
  HotelGridSkeleton,
  SearchBar,
  SearchFilters,
  searchHotels,
} from '../features/hotels';
import { isValidISODate, parseGuests } from '../features/hotels/stay';
import '../features/hotels/hotels.css';

const SORT_VALUES: HotelSort[] = ['popular', 'price_asc', 'price_desc', 'rating_desc'];

const SORT_OPTIONS: Array<{ value: HotelSort; label: string }> = [
  { value: 'popular', label: 'Популярные' },
  { value: 'price_asc', label: 'Сначала дешевле' },
  { value: 'price_desc', label: 'Сначала дороже' },
  { value: 'rating_desc', label: 'С высоким рейтингом' },
];

const FALLBACK_AMENITIES: Amenity[] = AMENITIES.map((item, index) => ({
  id: index + 1,
  code: item.code,
  name: item.name,
  icon: item.icon,
}));

function parseSort(raw: string | null): HotelSort {
  return raw && SORT_VALUES.includes(raw as HotelSort) ? (raw as HotelSort) : 'popular';
}

function parseNonNegativeNumber(raw: string | null): number | undefined {
  if (raw === null || raw.trim() === '') {
    return undefined;
  }
  const value = Number(raw);
  if (!Number.isFinite(value) || value < 0) {
    return undefined;
  }
  return value;
}

function parsePositiveInt(raw: string | null, fallback: number): number {
  if (raw === null || raw.trim() === '') {
    return fallback;
  }
  const value = Number(raw);
  if (!Number.isInteger(value) || value < 1) {
    return fallback;
  }
  return value;
}

export default function SearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const city = searchParams.get('city')?.trim() ?? '';
  const rawCheckIn = searchParams.get('check_in') ?? '';
  const rawCheckOut = searchParams.get('check_out') ?? '';
  const hasValidDates =
    isValidISODate(rawCheckIn) && isValidISODate(rawCheckOut) && rawCheckOut > rawCheckIn;
  const checkIn = hasValidDates ? rawCheckIn : '';
  const checkOut = hasValidDates ? rawCheckOut : '';
  const rawGuests = searchParams.get('guests');
  const guests = rawGuests ? parseGuests(rawGuests, 2) : undefined;

  const minPrice = parseNonNegativeNumber(searchParams.get('min_price'));
  const maxPrice = parseNonNegativeNumber(searchParams.get('max_price'));
  const minRating = parseNonNegativeNumber(searchParams.get('min_rating'));
  const amenities = useMemo(() => {
    const values = searchParams.getAll('amenities').filter(Boolean);
    return Array.from(new Set(values));
  }, [searchParams]);
  const sort = parseSort(searchParams.get('sort'));
  const page = parsePositiveInt(searchParams.get('page'), 1);

  const amenitiesQuery = useQuery({
    queryKey: hotelKeys.amenities,
    queryFn: getAmenities,
  });
  const amenitiesList =
    amenitiesQuery.data && amenitiesQuery.data.length > 0
      ? amenitiesQuery.data
      : FALLBACK_AMENITIES;

  const apiParams: SearchParams = {
    city: city || undefined,
    check_in: checkIn || undefined,
    check_out: checkOut || undefined,
    guests,
    min_price: minPrice,
    max_price: maxPrice,
    min_rating: minRating,
    amenities: amenities.length > 0 ? amenities : undefined,
    sort,
    page,
    page_size: PAGE_SIZE,
  };

  const hotelsQuery = useQuery({
    queryKey: hotelKeys.hotels(apiParams),
    queryFn: () => searchHotels(apiParams),
  });

  const hotelSearchQuery = buildStayQueryString({
    check_in: checkIn,
    check_out: checkOut,
    guests,
  });

  const updateParams = (mutator: (next: URLSearchParams) => void) => {
    setSearchParams((previous) => {
      const next = new URLSearchParams(previous);
      mutator(next);
      return next;
    });
  };

  const handleSearch = (values: {
    city: string;
    check_in: string;
    check_out: string;
    guests: number;
  }) => {
    updateParams((next) => {
      next.delete('city');
      next.delete('check_in');
      next.delete('check_out');
      next.delete('guests');
      next.delete('page');
      if (values.city) {
        next.set('city', values.city);
      }
      next.set('check_in', values.check_in);
      next.set('check_out', values.check_out);
      next.set('guests', String(values.guests));
    });
  };

  const handlePriceChange = (next: { minPrice?: number; maxPrice?: number }) => {
    updateParams((params) => {
      params.delete('page');
      if (next.minPrice !== undefined) {
        params.set('min_price', String(next.minPrice));
      } else {
        params.delete('min_price');
      }
      if (next.maxPrice !== undefined) {
        params.set('max_price', String(next.maxPrice));
      } else {
        params.delete('max_price');
      }
    });
  };

  const handleRatingChange = (rating?: number) => {
    updateParams((params) => {
      params.delete('page');
      if (rating) {
        params.set('min_rating', String(rating));
      } else {
        params.delete('min_rating');
      }
    });
  };

  const handleAmenitiesChange = (nextAmenities: string[]) => {
    updateParams((params) => {
      params.delete('page');
      params.delete('amenities');
      nextAmenities.forEach((code) => params.append('amenities', code));
    });
  };

  const handleSortChange = (nextSort: HotelSort) => {
    updateParams((params) => {
      params.delete('page');
      if (nextSort === 'popular') {
        params.delete('sort');
      } else {
        params.set('sort', nextSort);
      }
    });
  };

  const handlePageChange = (nextPage: number) => {
    updateParams((params) => {
      if (nextPage <= 1) {
        params.delete('page');
      } else {
        params.set('page', String(nextPage));
      }
    });
  };

  const handleResetFilters = () => {
    updateParams((params) => {
      params.delete('min_price');
      params.delete('max_price');
      params.delete('min_rating');
      params.delete('amenities');
      params.delete('page');
    });
  };

  const activeFiltersCount =
    (minPrice !== undefined || maxPrice !== undefined ? 1 : 0) +
    (minRating ? 1 : 0) +
    amenities.length;

  const filtersPanelProps = {
    minPrice,
    maxPrice,
    minRating,
    selectedAmenities: amenities,
    amenities: amenitiesList,
    amenitiesLoading: amenitiesQuery.isLoading,
    onPriceChange: handlePriceChange,
    onRatingChange: handleRatingChange,
    onAmenitiesChange: handleAmenitiesChange,
    onReset: handleResetFilters,
  };

  const total = hotelsQuery.data?.total ?? 0;

  return (
    <div className="page container search-page">
      <header className="search-page__header">
        <h1 className="search-page__title">Поиск отелей</h1>
      </header>

      <div className="search-page__top">
        <SearchBar
          variant="compact"
          initialCity={city}
          initialCheckIn={checkIn || undefined}
          initialCheckOut={checkOut || undefined}
          initialGuests={guests ?? 2}
          onSearch={handleSearch}
        />
      </div>

      <div className="search-layout">
        <aside className="search-sidebar" aria-label="Фильтры поиска">
          <div className="search-sidebar__card">
            <h2 className="search-sidebar__title">Фильтры</h2>
            <SearchFilters {...filtersPanelProps} idPrefix="desktop" />
          </div>
        </aside>

        <div className="search-results">
          <div className="search-toolbar">
            <div className="search-toolbar__left">
              <Button
                variant="secondary"
                icon={Filter}
                className="search-toolbar__filters-btn"
                onClick={() => setMobileFiltersOpen(true)}
              >
                Фильтры{activeFiltersCount > 0 ? ` (${activeFiltersCount})` : ''}
              </Button>
              <h2 className="search-results__count" aria-live="polite">
                {hotelsQuery.isLoading
                  ? 'Загружаем отели…'
                  : `Найдено ${total} ${pluralize(total, ['отель', 'отеля', 'отелей'])}`}
              </h2>
            </div>

            <Field label="Сортировка" className="search-toolbar__sort">
              <Select
                value={sort}
                onChange={(event) => handleSortChange(event.target.value as HotelSort)}
              >
                {SORT_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </Field>
          </div>

          {hotelsQuery.isLoading && <HotelGridSkeleton count={4} variant="row" />}

          {hotelsQuery.isError && (
            <ErrorState
              title="Не удалось загрузить отели"
              message={getErrorMessage(hotelsQuery.error)}
              onRetry={() => hotelsQuery.refetch()}
            />
          )}

          {!hotelsQuery.isLoading && !hotelsQuery.isError && hotelsQuery.data && (
            <>
              {hotelsQuery.data.items.length === 0 ? (
                <EmptyState
                  icon={SearchX}
                  title="Ничего не найдено"
                  description="Попробуйте изменить даты, город или снять часть фильтров."
                  action={
                    <Button variant="primary" onClick={handleResetFilters}>
                      Сбросить фильтры
                    </Button>
                  }
                />
              ) : (
                <div className="hotel-list">
                  {hotelsQuery.data.items.map((hotel) => (
                    <HotelCard
                      key={hotel.id}
                      hotel={hotel}
                      variant="row"
                      searchQuery={hotelSearchQuery}
                    />
                  ))}
                </div>
              )}

              <Pagination
                page={hotelsQuery.data.page}
                pages={hotelsQuery.data.pages}
                onChange={handlePageChange}
              />
            </>
          )}
        </div>
      </div>

      <Modal
        open={mobileFiltersOpen}
        onClose={() => setMobileFiltersOpen(false)}
        title="Фильтры"
        size="md"
        className="search-filters-modal"
        footer={
          <Button variant="primary" block onClick={() => setMobileFiltersOpen(false)}>
            Показать результаты
          </Button>
        }
      >
        <SearchFilters {...filtersPanelProps} idPrefix="mobile" />
      </Modal>
    </div>
  );
}
