import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Heart, Search } from 'lucide-react';
import { getErrorMessage } from '../api/client';
import { AccountNav } from '../components/layout/AccountNav';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { pluralize } from '../lib/utils';
import {
  getFavorites,
  HotelCard,
  HotelGrid,
  HotelGridSkeleton,
  hotelKeys,
} from '../features/hotels';
import '../features/hotels/hotels.css';

export default function FavoritesPage() {
  const favoritesQuery = useQuery({
    queryKey: hotelKeys.favorites,
    queryFn: getFavorites,
  });

  const favorites = favoritesQuery.data ?? [];

  return (
    <div className="page container favorites-page">
      <AccountNav />

      <header className="favorites-page__header">
        <div>
          <h1 className="favorites-page__title">Избранное</h1>
          {!favoritesQuery.isLoading && !favoritesQuery.isError && (
            <p className="favorites-page__count">
              {favorites.length > 0
                ? `${favorites.length} ${pluralize(favorites.length, ['отель', 'отеля', 'отелей'])}`
                : 'Сохранённые отели появятся здесь'}
            </p>
          )}
        </div>
      </header>

      {favoritesQuery.isLoading && <HotelGridSkeleton count={6} />}

      {favoritesQuery.isError && (
        <ErrorState
          title="Не удалось загрузить избранное"
          message={getErrorMessage(favoritesQuery.error)}
          onRetry={() => favoritesQuery.refetch()}
        />
      )}

      {!favoritesQuery.isLoading && !favoritesQuery.isError && favorites.length === 0 && (
        <EmptyState
          icon={Heart}
          title="В избранном пока пусто"
          description="Добавляйте отели, которые хотите сравнить или забронировать позже."
          action={
            <Link to="/search" className="btn btn--primary">
              <Search className="btn__icon" aria-hidden="true" />
              Найти отель
            </Link>
          }
        />
      )}

      {!favoritesQuery.isLoading && !favoritesQuery.isError && favorites.length > 0 && (
        <HotelGrid>
          {favorites.map((hotel) => (
            <HotelCard key={hotel.id} hotel={{ ...hotel, is_favorite: true }} />
          ))}
        </HotelGrid>
      )}
    </div>
  );
}
