import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import BookingsPage from './BookingsPage';
import type { Booking } from '../types/api';
import { addDaysISO, todayISO } from '../lib/format';
import { guestUser, jsonResponse, renderWithProviders } from '../test/render';

function makeBooking(overrides: Partial<Booking> & Pick<Booking, 'id' | 'code'>): Booking {
  const today = todayISO();
  return {
    status: 'confirmed',
    hotel: {
      id: 10,
      name: 'Гранд Аврора',
      city: 'Москва',
      address: 'ул. Тверская, 1',
      primary_photo: null,
    },
    room_type: {
      id: 100,
      name: 'Стандарт',
      capacity: 2,
      beds: '1 двуспальная кровать',
    },
    check_in: addDaysISO(today, 2),
    check_out: addDaysISO(today, 5),
    nights: 3,
    guests: 2,
    rooms_count: 1,
    price_per_night: 5000,
    total_price: 15000,
    created_at: '2026-12-20T10:00:00Z',
    cancelled_at: null,
    review_id: null,
    can_review: false,
    ...overrides,
  };
}

function buildBookings(): Booking[] {
  const today = todayISO();
  return [
    makeBooking({ id: 1, code: 'SH-1001', can_review: false }),
    makeBooking({
      id: 2,
      code: 'SH-1002',
      hotel: {
        id: 11,
        name: 'Сочи Палас',
        city: 'Сочи',
        address: 'ул. Морская, 5',
        primary_photo: 'https://example.com/sochi.jpg',
      },
      room_type: { id: 101, name: 'Люкс', capacity: 2, beds: '2 кровати' },
      check_in: addDaysISO(today, -6),
      check_out: addDaysISO(today, -3),
      can_review: true,
    }),
    makeBooking({
      id: 3,
      code: 'SH-1003',
      status: 'cancelled',
      hotel: {
        id: 12,
        name: 'Казань Резорт',
        city: 'Казань',
        address: 'ул. Кремлёвская, 7',
        primary_photo: null,
      },
      cancelled_at: '2026-12-21T10:00:00Z',
      can_review: false,
    }),
    makeBooking({
      id: 4,
      code: 'SH-1004',
      hotel: {
        id: 13,
        name: 'Питер Отель',
        city: 'Санкт-Петербург',
        address: 'Невский пр., 10',
        primary_photo: null,
      },
      check_in: addDaysISO(today, -10),
      check_out: addDaysISO(today, -7),
      review_id: 77,
      can_review: false,
    }),
  ];
}

function setupFetch(bookings: Booking[]) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url.endsWith('/auth/me') && method === 'GET') {
      return jsonResponse(guestUser);
    }
    if (url.endsWith('/bookings') && method === 'GET') {
      return jsonResponse(bookings);
    }
    throw new Error(`Неожиданный запрос: ${method} ${url}`);
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('BookingsPage', () => {
  it('показывает список, статусы, фильтры и кнопку отзыва только при can_review', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    setupFetch(buildBookings());

    renderWithProviders(<BookingsPage />, { route: '/account/bookings' });

    expect(await screen.findByText('Гранд Аврора')).toBeInTheDocument();
    expect(screen.getByText('Сочи Палас')).toBeInTheDocument();
    expect(screen.getByText('Код брони: SH-1001')).toBeInTheDocument();
    expect(screen.getAllByText('Проживание завершено').length).toBeGreaterThan(0);
    expect(screen.getByText('Отзыв оставлен')).toBeInTheDocument();

    expect(screen.getAllByRole('button', { name: 'Оставить отзыв' })).toHaveLength(1);

    const allTab = screen.getByRole('tab', { name: /Все/ });
    expect(allTab).toHaveTextContent('4');
    const upcomingTab = screen.getByRole('tab', { name: /Предстоящие/ });
    expect(upcomingTab).toHaveTextContent('1');

    const user = userEvent.setup();
    await user.click(screen.getByRole('tab', { name: /Отменённые/ }));
    expect(screen.getByText('Казань Резорт')).toBeInTheDocument();
    expect(screen.queryByText('Гранд Аврора')).not.toBeInTheDocument();
  });

  it('показывает пустое состояние со ссылкой на поиск', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    setupFetch([]);

    renderWithProviders(<BookingsPage />, { route: '/account/bookings' });

    expect(await screen.findByText('У вас пока нет бронирований')).toBeInTheDocument();
    const link = screen.getByRole('link', { name: 'Найти отель' });
    expect(link).toHaveAttribute('href', '/search');
  });

  it('отменяет бронирование через ConfirmDialog и вызывает POST cancel', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    let serverBookings = [makeBooking({ id: 1, code: 'SH-2001', can_review: false })];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url.endsWith('/auth/me') && method === 'GET') {
        return jsonResponse(guestUser);
      }
      if (url.endsWith('/bookings') && method === 'GET') {
        return jsonResponse(serverBookings);
      }
      if (url.endsWith('/bookings/1/cancel') && method === 'POST') {
        const cancelled: Booking = {
          ...serverBookings[0],
          status: 'cancelled',
          cancelled_at: '2026-12-26T12:00:00Z',
          can_review: false,
        };
        serverBookings = [cancelled];
        return jsonResponse(cancelled);
      }
      throw new Error(`Неожиданный запрос: ${method} ${url}`);
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();

    renderWithProviders(<BookingsPage />, { route: '/account/bookings' });
    await screen.findByText('Гранд Аврора');

    await user.click(screen.getByRole('button', { name: 'Отменить бронирование' }));

    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('Отменить бронирование?')).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Да, отменить' }));

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) => String(url).endsWith('/bookings/1/cancel') && init?.method === 'POST',
        ),
      ).toBe(true);
    });

    expect(await screen.findByText('Бронирование отменено')).toBeInTheDocument();
    expect(await screen.findByText('Отменено')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Отменить бронирование' })).not.toBeInTheDocument();
    });
  });

  it('показывает промокод со скидкой и раскрывает детализацию по дням', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    const today = todayISO();
    const detailed = makeBooking({
      id: 21,
      code: 'SH-3001',
      subtotal: 16500,
      base_subtotal: 15000,
      discount_amount: 1500,
      promo_code: 'SUMMER',
      daily_prices: [
        {
          date: addDaysISO(today, 2),
          base_price: 5000,
          price_per_night: 5500,
          seasonal_price_id: 1,
          seasonal_label: 'Высокий сезон',
        },
        {
          date: addDaysISO(today, 3),
          base_price: 5000,
          price_per_night: 5500,
          seasonal_price_id: 1,
          seasonal_label: 'Высокий сезон',
        },
        {
          date: addDaysISO(today, 4),
          base_price: 5000,
          price_per_night: 5500,
          seasonal_price_id: null,
          seasonal_label: null,
        },
      ],
    });
    setupFetch([detailed]);
    const user = userEvent.setup();

    renderWithProviders(<BookingsPage />, { route: '/account/bookings' });

    expect(await screen.findByText('Гранд Аврора')).toBeInTheDocument();
    expect(screen.getByText('Промокод: SUMMER · скидка 1 500 ₽')).toBeInTheDocument();
    expect(screen.getByText('15 000 ₽')).toBeInTheDocument();

    const toggle = screen.getByRole('button', { name: 'Детализация стоимости' });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    const controlsId = toggle.getAttribute('aria-controls');
    expect(controlsId).toBeTruthy();
    expect(
      screen.queryByRole('region', { name: 'Детализация стоимости' }),
    ).not.toBeInTheDocument();

    await user.click(toggle);

    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    const region = screen.getByRole('region', { name: 'Детализация стоимости' });
    expect(document.getElementById(controlsId as string)).toContainElement(region);
    expect(within(region).getByText('Проживание (3 ночи)')).toBeInTheDocument();
    expect(within(region).getByText('Скидка по промокоду SUMMER')).toBeInTheDocument();
    expect(within(region).getAllByText('Сезонная цена')).toHaveLength(2);
    expect(within(region).getAllByText('Высокий сезон')).toHaveLength(2);
    expect(within(region).getByText('Базовая стоимость')).toBeInTheDocument();

    await user.click(toggle);

    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(
      screen.queryByRole('region', { name: 'Детализация стоимости' }),
    ).not.toBeInTheDocument();
  });

  it('показывает промокод без скидки и не рисует фиктивную скидку', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    setupFetch([
      makeBooking({
        id: 22,
        code: 'SH-3002',
        discount_amount: 0,
        promo_code: 'FREE',
        subtotal: 15000,
        daily_prices: [],
      }),
    ]);

    renderWithProviders(<BookingsPage />, { route: '/account/bookings' });

    expect(await screen.findByText('Гранд Аврора')).toBeInTheDocument();
    expect(screen.getByText('Промокод: FREE')).toBeInTheDocument();
    expect(screen.queryByText(/скидка/i)).not.toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Детализация стоимости' }),
    ).toHaveAttribute('aria-expanded', 'false');
  });

  it('рендерит устаревшую бронь без новых полей и не падает', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    setupFetch([makeBooking({ id: 23, code: 'SH-LEGACY' })]);

    renderWithProviders(<BookingsPage />, { route: '/account/bookings' });

    expect(await screen.findByText('Гранд Аврора')).toBeInTheDocument();
    expect(screen.getByText('Код брони: SH-LEGACY')).toBeInTheDocument();
    expect(screen.getByText('15 000 ₽')).toBeInTheDocument();
    expect(screen.queryByText(/Промокод/)).not.toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: 'Детализация стоимости' }),
    ).not.toBeInTheDocument();
  });
});
