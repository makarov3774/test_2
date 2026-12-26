import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import { ApiError, apiClient } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { guestUser, renderWithProviders } from '../../test/render';
import { HotelCard } from './components/HotelCard';
import { hotel1, normalizeText, unavailableHotel } from './__tests__/fixtures';

vi.mock('../../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/client')>();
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
  return (
    <div>
      <span data-testid="location-path">{location.pathname}</span>
      <span data-testid="location-search">{location.search}</span>
    </div>
  );
}

function AuthProbe() {
  const { isAuthenticated } = useAuth();
  return <span data-testid="auth-status">{String(isAuthenticated)}</span>;
}

const getMock = vi.mocked(apiClient.get);
const postMock = vi.mocked(apiClient.post);
const deleteMock = vi.mocked(apiClient.delete);

describe('HotelCard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    getMock.mockResolvedValue(undefined as never);
  });

  it('рендерит рейтинг с подписью, отзывы, цену и фото-заглушку при отсутствии фото', () => {
    renderWithProviders(
      <>
        <HotelCard hotel={hotel1} />
        <HotelCard hotel={{ ...hotel1, id: 2, name: 'Отель без фото', primary_photo: null }} />
      </>,
    );

    const card = screen.getByTestId('hotel-card-1');
    expect(card).toHaveTextContent('Гранд Отель');
    expect(card).toHaveTextContent('9,2');
    expect(card).toHaveTextContent('Превосходно');
    expect(card).toHaveTextContent('120 отзывов');
    expect(normalizeText(card.querySelector('.price__value')?.textContent)).toBe('5 000 ₽');
    expect(card.querySelector('.price__prefix')).toHaveTextContent('от');
    expect(card.querySelector('.price__period')).toHaveTextContent('за ночь');
    expect(card).toHaveTextContent('Москва');
    expect(screen.getByRole('img', { name: 'Отель без фото — нет фото' })).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Добавить в избранное' })).toHaveLength(2);
  });

  it('показывает бейдж «Нет мест на выбранные даты» и приглушает карточку при available=false', () => {
    renderWithProviders(<HotelCard hotel={unavailableHotel} variant="row" />);

    const card = screen.getByTestId('hotel-card-3');
    expect(card).toHaveClass('hotel-card--unavailable');
    expect(card).toHaveTextContent('Нет мест на выбранные даты');
    expect(card).toHaveTextContent('Цена без учёта доступности');
  });

  it('по клику на сердце неавторизованного перенаправляет на /login и показывает toast', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <Routes>
        <Route path="/" element={<HotelCard hotel={hotel1} />} />
        <Route path="/login" element={<LocationProbe />} />
        <Route path="/hotels/:id" element={<div>Страница отеля</div>} />
      </Routes>,
      { route: '/' },
    );

    await user.click(screen.getByRole('button', { name: 'Добавить в избранное' }));

    await waitFor(() => {
      expect(screen.getByTestId('location-path')).toHaveTextContent('/login');
    });
    expect(screen.queryByText('Страница отеля')).not.toBeInTheDocument();
    expect(screen.getByText('Войдите, чтобы добавить отель в избранное')).toBeInTheDocument();
    expect(postMock).not.toHaveBeenCalled();
  });

  it('для авторизованного добавляет и убирает отель из избранного через API', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    getMock.mockImplementation(async (path) => {
      if (path === '/auth/me') {
        return guestUser as never;
      }
      return undefined as never;
    });
    postMock.mockResolvedValue({ hotel_id: 1, is_favorite: true } as never);
    deleteMock.mockResolvedValue(undefined as never);

    const user = userEvent.setup();
    renderWithProviders(
      <>
        <HotelCard hotel={hotel1} />
        <AuthProbe />
      </>,
      { route: '/' },
    );

    await waitFor(() => {
      expect(screen.getByTestId('auth-status')).toHaveTextContent('true');
    });

    const heart = screen.getByRole('button', { name: 'Добавить в избранное' });
    expect(heart).toHaveAttribute('aria-pressed', 'false');

    await user.click(heart);

    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith('/hotels/1/favorite');
    });
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Убрать из избранного' })).toHaveAttribute(
        'aria-pressed',
        'true',
      );
    });
    expect(screen.getByText('Отель добавлен в избранное')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Убрать из избранного' }));

    await waitFor(() => {
      expect(deleteMock).toHaveBeenCalledWith('/hotels/1/favorite');
    });
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Добавить в избранное' })).toHaveAttribute(
        'aria-pressed',
        'false',
      );
    });
  });

  it('при ошибке API откатывает состояние сердца и показывает toast ошибки', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    getMock.mockImplementation(async (path) => {
      if (path === '/auth/me') {
        return guestUser as never;
      }
      return undefined as never;
    });
    postMock.mockRejectedValue(new ApiError(500, 'Сервер временно недоступен'));

    const user = userEvent.setup();
    renderWithProviders(
      <>
        <HotelCard hotel={hotel1} />
        <AuthProbe />
      </>,
      { route: '/' },
    );

    await waitFor(() => {
      expect(screen.getByTestId('auth-status')).toHaveTextContent('true');
    });

    await user.click(screen.getByRole('button', { name: 'Добавить в избранное' }));

    expect(await screen.findByText('Сервер временно недоступен')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Добавить в избранное' })).toHaveAttribute(
        'aria-pressed',
        'false',
      );
    });
  });
});
