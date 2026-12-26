import { useEffect, useState, type MouseEvent } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Heart, Loader2 } from 'lucide-react';
import { getErrorMessage } from '../../../api/client';
import { useAuth } from '../../../context/AuthContext';
import { useToast } from '../../../context/ToastContext';
import { cn } from '../../../lib/utils';
import type { HotelDetail, HotelSearchResponse, HotelSummary } from '../../../types/api';
import { addFavorite, hotelKeys, removeFavorite } from '../api';

export interface FavoriteButtonProps {
  hotelId: number;
  initialFavorite?: boolean;
  onChange?: (isFavorite: boolean) => void;
  variant?: 'icon' | 'button';
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

export function FavoriteButton({
  hotelId,
  initialFavorite = false,
  onChange,
  variant = 'icon',
  size = 'md',
  className,
}: FavoriteButtonProps) {
  const { isAuthenticated } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const queryClient = useQueryClient();
  const [favorite, setFavorite] = useState(initialFavorite);

  useEffect(() => {
    setFavorite(initialFavorite);
  }, [initialFavorite]);

  const mutation = useMutation<
    unknown,
    Error,
    boolean,
    { previousFavorites?: HotelSummary[] }
  >({
    mutationFn: async (next: boolean) => {
      if (next) {
        await addFavorite(hotelId);
      } else {
        await removeFavorite(hotelId);
      }
    },
    onMutate: async (next) => {
      await queryClient.cancelQueries({ queryKey: hotelKeys.favorites });
      const previousFavorites = queryClient.getQueryData<HotelSummary[]>(
        hotelKeys.favorites,
      );

      if (!next) {
        queryClient.setQueryData<HotelSummary[]>(hotelKeys.favorites, (old) =>
          old ? old.filter((hotel) => hotel.id !== hotelId) : old,
        );
      }

      queryClient.setQueriesData<HotelSearchResponse>(
        { queryKey: ['hotels'] },
        (old) => {
          if (!old || !Array.isArray(old.items)) {
            return old;
          }
          return {
            ...old,
            items: old.items.map((hotel) =>
              hotel.id === hotelId ? { ...hotel, is_favorite: next } : hotel,
            ),
          };
        },
      );

      queryClient.setQueriesData<HotelDetail>(
        { queryKey: ['hotel', hotelId] },
        (old) => (old ? { ...old, is_favorite: next } : old),
      );

      return { previousFavorites };
    },
    onError: (_error, _next, context) => {
      if (context?.previousFavorites !== undefined) {
        queryClient.setQueryData(hotelKeys.favorites, context.previousFavorites);
      }
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ['hotels'] });
      queryClient.invalidateQueries({ queryKey: ['favorites'] });
      queryClient.invalidateQueries({ queryKey: ['favorite-ids'] });
    },
  });

  const handleClick = (event: MouseEvent<HTMLButtonElement>) => {
    event.preventDefault();
    event.stopPropagation();

    if (!isAuthenticated) {
      toast.info('Войдите, чтобы добавить отель в избранное');
      navigate('/login', { state: { from: location } });
      return;
    }

    if (mutation.isPending) {
      return;
    }

    const next = !favorite;
    setFavorite(next);
    onChange?.(next);

    mutation.mutate(next, {
      onError: (error) => {
        setFavorite(!next);
        onChange?.(!next);
        toast.error(getErrorMessage(error));
      },
      onSuccess: () => {
        toast.success(
          next ? 'Отель добавлен в избранное' : 'Отель удалён из избранного',
        );
      },
    });
  };

  const label = favorite ? 'Убрать из избранного' : 'Добавить в избранное';
  const pending = mutation.isPending;

  if (variant === 'button') {
    return (
      <button
        type="button"
        className={cn(
          'btn',
          favorite ? 'btn--primary' : 'btn--secondary',
          size === 'sm' && 'btn--sm',
          size === 'lg' && 'btn--lg',
          'favorite-btn',
          'favorite-btn--text',
          favorite && 'favorite-btn--active',
          className,
        )}
        aria-label={label}
        aria-pressed={favorite}
        aria-busy={pending || undefined}
        disabled={pending}
        onClick={handleClick}
      >
        {pending ? (
          <Loader2 className="btn__icon btn__icon--spin" aria-hidden="true" />
        ) : (
          <Heart
            className="btn__icon"
            aria-hidden="true"
            fill={favorite ? 'currentColor' : 'none'}
          />
        )}
        <span>{favorite ? 'В избранном' : 'В избранное'}</span>
      </button>
    );
  }

  return (
    <button
      type="button"
      className={cn(
        'favorite-btn',
        'favorite-btn--icon',
        `favorite-btn--${size}`,
        favorite && 'favorite-btn--active',
        className,
      )}
      aria-label={label}
      aria-pressed={favorite}
      aria-busy={pending || undefined}
      disabled={pending}
      onClick={handleClick}
    >
      {pending ? (
        <Loader2 size={size === 'sm' ? 16 : size === 'lg' ? 22 : 19} className="btn__icon--spin" aria-hidden="true" />
      ) : (
        <Heart
          size={size === 'sm' ? 16 : size === 'lg' ? 22 : 19}
          aria-hidden="true"
          fill={favorite ? 'currentColor' : 'none'}
        />
      )}
    </button>
  );
}
