import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import HotelPage from './HotelPage';
import { ApiError, apiClient, type QueryParams } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { guestUser, renderWithProviders } from '../test/render';
import {
  CHECK_IN,
  CHECK_OUT,
  bookingResponse,
  hotelDetail,
  normalizeText,
  review1,
  review2,
  reviewPage,
} from '../features/hotels/__tests__/fixtures';
import type { HotelDetail, ReviewPage } from '../types/api';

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
  const state = location.state as
    | { from?: { pathname?: string; search?: string } }
    | null;
  return (
    <div>
      <span data-testid="location-path">{location.pathname}</span>
      <span data-testid="location-search">{location.search}</span>
      <span data-testid="location-from">
        {state?.from ? `${state.from.pathname ?? ''}${state.from.search ?? ''}` : ''}
      </span>
    </div>
  );
}

function AuthProbe() {
  const { isAuthenticated } = useAuth();
  return <span data-testid="auth-status">{String(isAuthenticated)}</span>;
}

const getMock = vi.mocked(apiClient.get);
const postMock = vi.mocked(apiClient.post);

let hotelHandler: (query: QueryParams) => HotelDetail | Promise<HotelDetail>;
let reviewsHandler: (query: QueryParams) => ReviewPage | Promise<ReviewPage>;
let authUser = guestUser;

const HOTEL_ROUTE = `/hotels/1?check_in=${CHECK_IN}&check_out=${CHECK_OUT}&guests=3`;

function renderHotelPage() {
  return renderWithProviders(
    <Routes>
      <Route
        path="/hotels/:id"
        element={
          <>
            <HotelPage />
            <LocationProbe />
            <AuthProbe />
          </>
        }
      />
      <Route
        path="/login"
        element={
          <>
            <div>Страница входа</div>
            <LocationProbe />
          </>
        }
      />
      <Route
        path="/account/bookings"
        element={
          <>
            <div>Страница моих бронирований</div>
            <LocationProbe />
          </>
        }
      />
    </Routes>,
    { route: HOTEL_ROUTE },
  );
}

function hotelQuery() {
  return (getMock.mock.calls.find(([path]) => path === '/hotels/1')?.[1] ?? {}) as QueryParams;
}

describe('HotelPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    authUser = guestUser;
    hotelHandler = () => hotelDetail;
    reviewsHandler = () => reviewPage;
    postMock.mockResolvedValue(bookingResponse as never);

    getMock.mockImplementation(async (path, query) => {
      if (path === '/auth/me') {
        return authUser as never;
      }
      if (path === '/hotels/1') {
        return (await hotelHandler((query ?? {}) as QueryParams)) as never;
      }
      if (path === '/hotels/1/reviews') {
        return (await reviewsHandler((query ?? {}) as QueryParams)) as never;
      }
      throw new Error(`Неожиданный GET ${path}`);
    });
  });

  it('рендерит отель, галерею, удобства и комнаты, открывает BookingModal, пересчитывает итог и ведёт гостя на /login', async () => {
    const user = userEvent.setup();
    renderHotelPage();

    expect(await screen.findByRole('heading', { name: 'Гранд Отель' })).toBeInTheDocument();
    expect(hotelQuery()).toEqual(
      expect.objectContaining({ check_in: CHECK_IN, check_out: CHECK_OUT, guests: 3 }),
    );

    expect(screen.getAllByText('9,2').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('Превосходно').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('120 отзывов').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Россия, Москва, ул. Тверская, 1')).toBeInTheDocument();
    expect(screen.getByText('Роскошный отель в центре Москвы с панорамным видом.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Все фото \(3\)/ })).toBeInTheDocument();

    expect(screen.getByRole('heading', { name: 'Стандарт' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Люкс' })).toBeInTheDocument();
    expect(screen.getByText('Свободно 4 номера')).toBeInTheDocument();
    expect(screen.getByText('Комфортный номер с двуспальной кроватью.')).toBeInTheDocument();
    expect(screen.getAllByText('Wi-Fi').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('Бассейн').length).toBeGreaterThanOrEqual(1);
    expect(await screen.findByText(review1.comment)).toBeInTheDocument();

    const bookButtons = screen.getAllByRole('button', { name: 'Забронировать' });
    expect(bookButtons[0]).toBeEnabled();
    await user.click(bookButtons[0]);

    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('Стандарт')).toBeInTheDocument();
    expect(within(dialog).getByText(/Минимум 2 номера/)).toBeInTheDocument();
    expect(normalizeText(dialog.textContent)).toContain('30 000 ₽');

    await user.click(
      within(dialog).getByRole('button', { name: 'Увеличить количество номеров' }),
    );
    expect(normalizeText(dialog.textContent)).toContain('45 000 ₽');
    expect(within(dialog).getByText('3')).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Войти и забронировать' }));

    await waitFor(() => {
      expect(screen.getByTestId('location-path')).toHaveTextContent('/login');
    });
    expect(screen.getByText('Страница входа')).toBeInTheDocument();
    expect(screen.getByTestId('location-from')).toHaveTextContent(
      `/hotels/1?check_in=${CHECK_IN}&check_out=${CHECK_OUT}&guests=3`,
    );
    expect(postMock).not.toHaveBeenCalled();
  });

  it('для авторизованного создаёт бронь через POST /bookings и показывает подтверждение с кодом', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    const user = userEvent.setup();
    renderHotelPage();

    await waitFor(() => {
      expect(screen.getByTestId('auth-status')).toHaveTextContent('true');
    });
    expect(await screen.findByRole('heading', { name: 'Гранд Отель' })).toBeInTheDocument();

    await user.click(screen.getAllByRole('button', { name: 'Забронировать' })[0]);
    const dialog = await screen.findByRole('dialog');

    expect(normalizeText(dialog.textContent)).toContain('30 000 ₽');
    await user.click(
      within(dialog).getByRole('button', { name: 'Увеличить количество номеров' }),
    );
    expect(normalizeText(dialog.textContent)).toContain('45 000 ₽');

    await user.click(within(dialog).getByRole('button', { name: 'Забронировать' }));

    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith('/bookings', {
        room_type_id: 101,
        check_in: CHECK_IN,
        check_out: CHECK_OUT,
        guests: 3,
        rooms_count: 3,
      });
    });

    expect(await within(dialog).findByText('SH-123456')).toBeInTheDocument();
    expect(within(dialog).getAllByText('Бронирование подтверждено').length).toBeGreaterThanOrEqual(1);
    expect(normalizeText(dialog.textContent)).toContain('45 000 ₽');

    await waitFor(() => {
      const calls = getMock.mock.calls.filter(([path]) => path === '/hotels/1');
      expect(calls.length).toBeGreaterThanOrEqual(2);
    });

    await user.click(within(dialog).getByRole('button', { name: 'Мои бронирования' }));

    expect(await screen.findByText('Страница моих бронирований')).toBeInTheDocument();
    expect(screen.getByTestId('location-path')).toHaveTextContent('/account/bookings');
  });

  it('показывает detail ошибки 409 из ApiError и инвалидирует отель', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    postMock.mockRejectedValue(new ApiError(409, 'На выбранные даты нет свободных номеров'));
    const user = userEvent.setup();
    renderHotelPage();

    await waitFor(() => {
      expect(screen.getByTestId('auth-status')).toHaveTextContent('true');
    });
    expect(await screen.findByRole('heading', { name: 'Гранд Отель' })).toBeInTheDocument();

    await user.click(screen.getAllByRole('button', { name: 'Забронировать' })[0]);
    const dialog = await screen.findByRole('dialog');
    await user.click(within(dialog).getByRole('button', { name: 'Забронировать' }));

    expect(
      await within(dialog).findByText('На выбранные даты нет свободных номеров'),
    ).toBeInTheDocument();
    await waitFor(() => {
      const calls = getMock.mock.calls.filter(([path]) => path === '/hotels/1');
      expect(calls.length).toBeGreaterThanOrEqual(2);
    });
  });

  it('загружает отзывы и догружает следующую страницу по кнопке «Показать ещё»', async () => {
    reviewsHandler = (query) => {
      if (query.page === 2) {
        return { items: [review2], total: 2, page: 2, page_size: 5, pages: 2 };
      }
      return { items: [review1], total: 2, page: 1, page_size: 5, pages: 2 };
    };
    const user = userEvent.setup();
    renderHotelPage();

    expect(await screen.findByText(review1.comment)).toBeInTheDocument();
    expect(screen.getByText('2 отзыва')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Показать ещё' }));

    expect(await screen.findByText(review2.comment)).toBeInTheDocument();
    expect(screen.getByText(review1.comment)).toBeInTheDocument();
    expect(getMock).toHaveBeenCalledWith('/hotels/1/reviews', { page: 2, page_size: 5 });
  });

  it('показывает EmptyState при 404 отеле', async () => {
    hotelHandler = () => {
      throw new ApiError(404, 'Отель не найден');
    };
    renderHotelPage();

    expect(await screen.findByText('Отель не найден')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'К поиску отелей' })).toHaveAttribute(
      'href',
      '/search',
    );
  });
});
