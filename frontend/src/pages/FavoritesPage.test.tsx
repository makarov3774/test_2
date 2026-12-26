import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import FavoritesPage from './FavoritesPage';
import { ApiError, apiClient } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { guestUser, renderWithProviders } from '../test/render';
import { hotel1, hotel2 } from '../features/hotels/__tests__/fixtures';
import type { HotelSummary } from '../types/api';

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/client')>();
  const get = vi.fn();
  const post = vi.fn();
  const patch = vi.fn();
  const del = vi.fn();
  return {
    ...actual,
    get,
    post,
    patch,
    deleteRequest: del,
    del,
    delete: del,
    apiClient: { request: vi.fn(), get, post, patch, delete: del },
  };
});

function LocationProbe() {
  const location = useLocation();
  return <span data-testid="location-path">{location.pathname}</span>;
}

function AuthProbe() {
  const { isAuthenticated } = useAuth();
  return <span data-testid="auth-status">{String(isAuthenticated)}</span>;
}

const getMock = vi.mocked(apiClient.get);
const deleteMock = vi.mocked(apiClient.delete);

let favoritesData: HotelSummary[] = [];
let favoritesError: Error | null = null;

function favoriteHotel(hotel: HotelSummary): HotelSummary {
  return { ...hotel, is_favorite: true };
}

const favoriteHotel1 = favoriteHotel(hotel1);
const favoriteHotel2 = favoriteHotel(hotel2);

function renderFavorites() {
  return renderWithProviders(
    <Routes>
      <Route
        path="/favorites"
        element={
          <>
            <FavoritesPage />
            <AuthProbe />
            <LocationProbe />
          </>
        }
      />
      <Route path="/search" element={<div>Страница поиска</div>} />
    </Routes>,
    { route: '/favorites' },
  );
}

describe('FavoritesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    favoritesData = [favoriteHotel1, favoriteHotel2];
    favoritesError = null;

    getMock.mockImplementation(async (path) => {
      if (path === '/auth/me') {
        return guestUser as never;
      }
      if (path === '/favorites') {
        if (favoritesError) {
          throw favoritesError;
        }
        return [...favoritesData] as never;
      }
      if (path === '/favorites/ids') {
        return favoritesData.map((hotel) => hotel.id) as never;
      }
      throw new Error(`Неожиданный GET ${path}`);
    });

    deleteMock.mockImplementation(async (path) => {
      const match = /^\/hotels\/(\d+)\/favorite$/.exec(path);
      if (match) {
        const hotelId = Number(match[1]);
        favoritesData = favoritesData.filter((hotel) => hotel.id !== hotelId);
      }
      return undefined as never;
    });
  });

  it('показывает список избранного с количеством и убирает отель через API', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    const user = userEvent.setup();
    renderFavorites();

    expect(await screen.findByRole('heading', { name: 'Избранное' })).toBeInTheDocument();
    expect(await screen.findByText('Гранд Отель')).toBeInTheDocument();
    expect(screen.getByText('Уютный Дом')).toBeInTheDocument();
    expect(screen.getByText('2 отеля')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByTestId('auth-status')).toHaveTextContent('true');
    });

    const firstCard = screen.getByTestId('hotel-card-1');
    await user.click(
      within(firstCard).getByRole('button', { name: 'Убрать из избранного' }),
    );

    await waitFor(() => {
      expect(deleteMock).toHaveBeenCalledWith('/hotels/1/favorite');
    });
    await waitFor(() => {
      expect(screen.queryByTestId('hotel-card-1')).not.toBeInTheDocument();
    });
    expect(screen.getByTestId('hotel-card-2')).toBeInTheDocument();
    expect(screen.getByText('1 отель')).toBeInTheDocument();
  });

  it('после удаления последнего отеля показывает EmptyState с иконкой сердца и ссылкой «Найти отель»', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    favoritesData = [favoriteHotel1];
    const user = userEvent.setup();
    renderFavorites();

    expect(await screen.findByText('Гранд Отель')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByTestId('auth-status')).toHaveTextContent('true');
    });

    const card = screen.getByTestId('hotel-card-1');
    await user.click(within(card).getByRole('button', { name: 'Убрать из избранного' }));

    expect(await screen.findByText('В избранном пока пусто')).toBeInTheDocument();
    const emptyIcon = document.querySelector('.favorites-page .empty-state__icon');
    expect(emptyIcon?.querySelector('.lucide-heart')).toBeInTheDocument();

    const searchLink = screen.getByRole('link', { name: 'Найти отель' });
    expect(searchLink).toHaveAttribute('href', '/search');
  });

  it('показывает ErrorState при ошибке загрузки и повторяет запрос', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    favoritesError = new ApiError(500, 'Ошибка сервера');
    const user = userEvent.setup();
    renderFavorites();

    expect(await screen.findByText('Не удалось загрузить избранное')).toBeInTheDocument();
    expect(screen.getByText('Ошибка сервера')).toBeInTheDocument();

    favoritesError = null;
    favoritesData = [favoriteHotel1];
    await user.click(screen.getByRole('button', { name: 'Повторить' }));

    expect(await screen.findByText('Гранд Отель')).toBeInTheDocument();
  });
});
