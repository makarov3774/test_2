import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import HomePage from './HomePage';
import { apiClient } from '../api/client';
import { addDaysISO, todayISO } from '../lib/format';
import { guestUser, ownerUser, renderWithProviders } from '../test/render';
import {
  cities,
  hotel1,
  hotel2,
  hotelSearchResponse,
} from '../features/hotels/__tests__/fixtures';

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
  return (
    <div>
      <span data-testid="location-path">{location.pathname}</span>
      <span data-testid="location-search">{location.search}</span>
    </div>
  );
}

const getMock = vi.mocked(apiClient.get);

describe('HomePage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    getMock.mockImplementation(async (path) => {
      if (path === '/cities') {
        return cities;
      }
      if (path === '/hotels') {
        return hotelSearchResponse();
      }
      if (path === '/auth/me') {
        return guestUser;
      }
      throw new Error(`Неожиданный GET ${path}`);
    });
  });

  it('показывает hero, направления и популярные отели, а поиск ведёт на /search с параметрами', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/search" element={<LocationProbe />} />
      </Routes>,
      { route: '/' },
    );

    expect(
      screen.getByRole('heading', {
        name: 'Найдите идеальный отель для следующего путешествия',
      }),
    ).toBeInTheDocument();
    expect(await screen.findByText('Гранд Отель')).toBeInTheDocument();
    expect(screen.getByText('Уютный Дом')).toBeInTheDocument();
    expect(await screen.findByRole('link', { name: 'Отели в городе Москва' })).toHaveAttribute(
      'href',
      '/search?city=%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0',
    );

    const hotelsCall = getMock.mock.calls.find(([path]) => path === '/hotels');
    expect(hotelsCall?.[1]).toEqual(
      expect.objectContaining({ sort: 'popular', page_size: 6 }),
    );

    const today = todayISO();
    const checkIn = addDaysISO(today, 10);
    const checkOut = addDaysISO(today, 13);

    await user.type(screen.getByLabelText('Город или направление'), 'Сочи');
    fireEvent.change(screen.getByLabelText('Заезд'), { target: { value: checkIn } });
    fireEvent.change(screen.getByLabelText('Выезд'), { target: { value: checkOut } });
    await user.selectOptions(screen.getByLabelText('Гости'), '3');
    await user.click(screen.getByRole('button', { name: 'Найти' }));

    await waitFor(() => {
      expect(screen.getByTestId('location-path')).toHaveTextContent('/search');
    });
    const search = screen.getByTestId('location-search').textContent ?? '';
    expect(decodeURIComponent(search)).toContain('city=Сочи');
    expect(search).toContain(`check_in=${checkIn}`);
    expect(search).toContain(`check_out=${checkOut}`);
    expect(search).toContain('guests=3');
  });

  it('показывает CTA владельца со ссылкой в кабинет для owner', async () => {
    localStorage.setItem('stayhub_token', 'owner-token');
    getMock.mockImplementation(async (path) => {
      if (path === '/cities') {
        return cities;
      }
      if (path === '/hotels') {
        return hotelSearchResponse([hotel1, hotel2]);
      }
      if (path === '/auth/me') {
        return ownerUser;
      }
      throw new Error(`Неожиданный GET ${path}`);
    });

    renderWithProviders(<HomePage />, { route: '/' });

    const ownerLink = await screen.findByRole('link', { name: /Перейти в кабинет/ });
    expect(ownerLink).toHaveAttribute('href', '/owner');
    expect(
      screen.getByRole('heading', { name: 'Разместите свой отель на StayHub' }),
    ).toBeInTheDocument();
  });

  it('показывает ссылку регистрации для гостя', async () => {
    renderWithProviders(<HomePage />, { route: '/' });

    const registerLink = await screen.findByRole('link', { name: /Стать владельцем/ });
    expect(registerLink).toHaveAttribute('href', '/register');
    expect(screen.getByText('Лучшие цены')).toBeInTheDocument();
    expect(screen.getByText('Поддержка 24/7')).toBeInTheDocument();
  });
});
