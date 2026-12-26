import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import HotelPage from './HotelPage';
import { ApiError, apiClient, type QueryParams } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { addDaysISO } from '../lib/format';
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
import type { DailyPrice, HotelDetail, PriceQuote, ReviewPage, RoomType } from '../types/api';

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
let quoteHandler: (roomTypeId: number, query: QueryParams) => PriceQuote | Promise<PriceQuote>;
let authUser = guestUser;

const HOTEL_ROUTE = `/hotels/1?check_in=${CHECK_IN}&check_out=${CHECK_OUT}&guests=3`;

function makeDailyPrices(basePrice: number): DailyPrice[] {
  return [0, 1, 2].map((offset) => ({
    date: addDaysISO(CHECK_IN, offset),
    base_price: basePrice,
    price_per_night: basePrice,
    seasonal_price_id: null,
    seasonal_label: null,
  }));
}

function makeQuote(roomTypeId: number, query: QueryParams): PriceQuote {
  const roomsCount = Math.max(1, Number(query.rooms_count ?? 1));
  const basePrice = roomTypeId === 102 ? 9000 : 5000;
  const nights = 3;
  const dailyPrices = makeDailyPrices(basePrice);
  const subtotal = basePrice * nights * roomsCount;
  return {
    room_type_id: roomTypeId,
    check_in: String(query.check_in ?? CHECK_IN),
    check_out: String(query.check_out ?? CHECK_OUT),
    nights,
    rooms_count: roomsCount,
    base_price_per_night: basePrice,
    daily_prices: dailyPrices,
    base_subtotal: subtotal,
    subtotal,
    seasonal_adjustment: 0,
    promo: null,
    discount_amount: 0,
    total_price: subtotal,
  };
}

function renderHotelPage(route = HOTEL_ROUTE) {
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
    { route },
  );
}

function hotelQuery() {
  return (getMock.mock.calls.find(([path]) => path === '/hotels/1')?.[1] ?? {}) as QueryParams;
}

function quoteCalls(roomTypeId: number) {
  return getMock.mock.calls.filter(
    ([path]) => path === `/rooms/${roomTypeId}/price-quote`,
  );
}

describe('HotelPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    authUser = guestUser;
    hotelHandler = () => hotelDetail;
    reviewsHandler = () => reviewPage;
    quoteHandler = (roomTypeId, query) => makeQuote(roomTypeId, query);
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
      const quoteMatch = /^\/rooms\/(\d+)\/price-quote$/.exec(path);
      if (quoteMatch) {
        return (await quoteHandler(
          Number(quoteMatch[1]),
          (query ?? {}) as QueryParams,
        )) as never;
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
    await waitFor(() => {
      expect(normalizeText(dialog.textContent)).toContain('30 000 ₽');
    });
    expect(within(dialog).getByText('Стоимость по дням')).toBeInTheDocument();
    expect(quoteCalls(101)).toEqual(
      expect.arrayContaining([
        expect.arrayContaining([
          '/rooms/101/price-quote',
          expect.objectContaining({
            check_in: CHECK_IN,
            check_out: CHECK_OUT,
            rooms_count: 2,
          }),
        ]),
      ]),
    );

    await user.click(
      within(dialog).getByRole('button', { name: 'Увеличить количество номеров' }),
    );
    await waitFor(() => {
      expect(normalizeText(dialog.textContent)).toContain('45 000 ₽');
    });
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

    await waitFor(() => {
      expect(normalizeText(dialog.textContent)).toContain('30 000 ₽');
    });
    await user.click(
      within(dialog).getByRole('button', { name: 'Увеличить количество номеров' }),
    );
    await waitFor(() => {
      expect(normalizeText(dialog.textContent)).toContain('45 000 ₽');
    });

    const confirmButton = within(dialog).getByRole('button', { name: 'Забронировать' });
    await waitFor(() => {
      expect(confirmButton).toBeEnabled();
    });
    await user.click(confirmButton);

    await waitFor(() => {
      expect(postMock).toHaveBeenCalledWith('/bookings', {
        room_type_id: 101,
        check_in: CHECK_IN,
        check_out: CHECK_OUT,
        guests: 3,
        rooms_count: 3,
        promo_code: undefined,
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
    await waitFor(() => {
      expect(normalizeText(dialog.textContent)).toContain('30 000 ₽');
    });
    const confirmButton = within(dialog).getByRole('button', { name: 'Забронировать' });
    await waitFor(() => {
      expect(confirmButton).toBeEnabled();
    });
    await user.click(confirmButton);

    expect(
      await within(dialog).findByText('На выбранные даты нет свободных номеров'),
    ).toBeInTheDocument();
    await waitFor(() => {
      const calls = getMock.mock.calls.filter(([path]) => path === '/hotels/1');
      expect(calls.length).toBeGreaterThanOrEqual(2);
    });
  });

  it('показывает сезонную среднюю цену, бейдж и сезонный расчёт в модалке', async () => {
    const seasonalRoom: RoomType = {
      ...hotelDetail.room_types[0],
      total_price: 45000,
      base_total_price: 30000,
      average_price_per_night: 7500,
      has_seasonal_prices: true,
    };
    hotelHandler = () => ({
      ...hotelDetail,
      min_price: 7500,
      room_types: [seasonalRoom, hotelDetail.room_types[1]],
    });
    quoteHandler = (roomTypeId, query) => {
      const roomsCount = Math.max(1, Number(query.rooms_count ?? 1));
      const basePrice = 5000;
      const dailyPrices: DailyPrice[] = [0, 1, 2].map((offset) => ({
        date: addDaysISO(CHECK_IN, offset),
        base_price: basePrice,
        price_per_night: 7500,
        seasonal_price_id: 7,
        seasonal_label: 'Новогодние праздники',
      }));
      const baseSubtotal = basePrice * 3 * roomsCount;
      const subtotal = 7500 * 3 * roomsCount;
      return {
        room_type_id: roomTypeId,
        check_in: CHECK_IN,
        check_out: CHECK_OUT,
        nights: 3,
        rooms_count: roomsCount,
        base_price_per_night: basePrice,
        daily_prices: dailyPrices,
        base_subtotal: baseSubtotal,
        subtotal,
        seasonal_adjustment: subtotal - baseSubtotal,
        promo: null,
        discount_amount: 0,
        total_price: subtotal,
      };
    };
    const user = userEvent.setup();
    renderHotelPage();

    expect(await screen.findByRole('heading', { name: 'Стандарт' })).toBeInTheDocument();
    expect(screen.getByText('Сезонные цены')).toBeInTheDocument();
    expect(screen.getByText('Базовая: 5 000 ₽')).toBeInTheDocument();
    expect(screen.getAllByText('7 500 ₽').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('45 000 ₽')).toBeInTheDocument();

    await user.click(screen.getAllByRole('button', { name: 'Забронировать' })[0]);
    const dialog = await screen.findByRole('dialog');
    expect(await within(dialog).findByText('Стоимость по дням')).toBeInTheDocument();
    expect(within(dialog).getByText('Сезонные цены учтены')).toBeInTheDocument();
    expect(within(dialog).getAllByText('Сезонная цена').length).toBeGreaterThanOrEqual(1);
    expect(within(dialog).getAllByText('Новогодние праздники').length).toBeGreaterThanOrEqual(1);
    await waitFor(() => {
      expect(normalizeText(dialog.textContent)).toContain('45 000 ₽');
    });
  });

  it('показывает бейдж «Есть сезонные цены» и базовую цену, если средняя цена не задана', async () => {
    const seasonalRoom: RoomType = {
      ...hotelDetail.room_types[0],
      total_price: null,
      base_total_price: null,
      average_price_per_night: null,
      has_seasonal_prices: true,
    };
    hotelHandler = () => ({
      ...hotelDetail,
      room_types: [seasonalRoom],
    });
    renderHotelPage();

    expect(await screen.findByRole('heading', { name: 'Стандарт' })).toBeInTheDocument();
    expect(screen.getByText('Есть сезонные цены')).toBeInTheDocument();
    expect(screen.getAllByText('5 000 ₽').length).toBeGreaterThanOrEqual(1);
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
