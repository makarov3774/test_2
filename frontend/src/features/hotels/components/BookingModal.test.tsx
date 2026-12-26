import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApiError, apiClient, type QueryParams } from '../../../api/client';
import { addDaysISO, formatCurrency } from '../../../lib/format';
import { guestUser, renderWithProviders } from '../../../test/render';
import type { Booking, DailyPrice, PriceQuote } from '../../../types/api';
import { CHECK_IN, CHECK_OUT, bookingResponse, hotelDetail, roomStandard } from '../__tests__/fixtures';
import { BookingModal } from './BookingModal';

vi.mock('../../../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../api/client')>();
  const get = vi.fn();
  const post = vi.fn();
  return {
    ...actual,
    get,
    post,
    apiClient: {
      ...actual.apiClient,
      get,
      post,
    },
  };
});

const getMock = vi.mocked(apiClient.get);
const postMock = vi.mocked(apiClient.post);

let quoteHandler: (roomTypeId: number, query: QueryParams) => PriceQuote | Promise<PriceQuote>;

function makeDailyPrices(
  basePrice: number,
  pricePerNight: number,
  seasonal = false,
): DailyPrice[] {
  return [0, 1, 2].map((offset) => ({
    date: addDaysISO(CHECK_IN, offset),
    base_price: basePrice,
    price_per_night: pricePerNight,
    seasonal_price_id: seasonal ? 7 : null,
    seasonal_label: seasonal ? 'Новогодние праздники' : null,
  }));
}

function makeQuote(query: QueryParams): PriceQuote {
  const roomsCount = Math.max(1, Number(query.rooms_count ?? 1));
  const basePrice = 5000;
  const promoCode = typeof query.promo_code === 'string' ? query.promo_code : '';
  const dailyPrices = makeDailyPrices(basePrice, basePrice);
  const subtotal = basePrice * 3 * roomsCount;
  const discount = promoCode === 'NEWYEAR10' || promoCode === 'SALE10' ? subtotal * 0.1 : 0;
  const promo = discount
    ? {
        code: promoCode,
        discount_type: 'percent' as const,
        discount_value: 10,
        discount_amount: discount,
      }
    : null;
  return {
    room_type_id: roomStandard.id,
    check_in: CHECK_IN,
    check_out: CHECK_OUT,
    nights: 3,
    rooms_count: roomsCount,
    base_price_per_night: basePrice,
    daily_prices: dailyPrices,
    base_subtotal: subtotal,
    subtotal,
    seasonal_adjustment: 0,
    promo,
    discount_amount: discount,
    total_price: subtotal - discount,
  };
}

function makeSeasonalQuote(query: QueryParams): PriceQuote {
  const roomsCount = Math.max(1, Number(query.rooms_count ?? 1));
  const basePrice = 5000;
  const pricePerNight = 6500;
  const dailyPrices = makeDailyPrices(basePrice, pricePerNight, true);
  const baseSubtotal = basePrice * 3 * roomsCount;
  const subtotal = pricePerNight * 3 * roomsCount;
  return {
    room_type_id: roomStandard.id,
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
}

function renderModal({ authenticated = false }: { authenticated?: boolean } = {}) {
  if (authenticated) {
    localStorage.setItem('stayhub_token', 'guest-token');
  }
  const onClose = vi.fn();
  return renderWithProviders(
    <BookingModal
      open
      onClose={onClose}
      hotel={hotelDetail}
      room={roomStandard}
      checkIn={CHECK_IN}
      checkOut={CHECK_OUT}
      guests={3}
    />,
    { route: '/hotels/1' },
  );
}

function quoteCalls() {
  return getMock.mock.calls.filter(([path]) => path === '/rooms/101/price-quote');
}

describe('BookingModal', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    quoteHandler = (_roomTypeId, query) => makeQuote(query);
    postMock.mockResolvedValue(bookingResponse as never);
    getMock.mockImplementation(async (path, query) => {
      if (path === '/auth/me') {
        return guestUser as never;
      }
      const match = /^\/rooms\/(\d+)\/price-quote$/.exec(path);
      if (match) {
        return (await quoteHandler(Number(match[1]), (query ?? {}) as QueryParams)) as never;
      }
      throw new Error(`Неожиданный GET ${path}`);
    });
  });

  it('показывает загрузку, затем сезонный расчёт по дням и пересчитывает при смене количества номеров', async () => {
    quoteHandler = (_roomTypeId, query) => makeSeasonalQuote(query);
    const user = userEvent.setup();
    renderModal();

    expect(screen.getByText('Рассчитываем стоимость…')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Войти и забронировать' })).toBeInTheDocument();

    const dialog = await screen.findByRole('dialog');
    expect(await within(dialog).findByText('Стоимость по дням')).toBeInTheDocument();
    expect(within(dialog).getByText('Сезонные цены учтены')).toBeInTheDocument();
    expect(within(dialog).getAllByText('Сезонная цена').length).toBeGreaterThanOrEqual(1);
    expect(within(dialog).getAllByText('Новогодние праздники').length).toBeGreaterThanOrEqual(1);
    expect(within(dialog).getAllByText('6 500 ₽').length).toBeGreaterThanOrEqual(1);
    expect(within(dialog).getAllByText(formatCurrency(39000)).length).toBeGreaterThanOrEqual(1);

    expect(quoteCalls()).toEqual(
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
    expect(getMock.mock.calls.some(([, q]) => q && 'promo_code' in q)).toBe(false);

    await user.click(
      within(dialog).getByRole('button', { name: 'Увеличить количество номеров' }),
    );

    await waitFor(() => {
      expect(
        quoteCalls().some(([, q]) => (q as QueryParams | undefined)?.rooms_count === 3),
      ).toBe(true);
    });
    expect(await within(dialog).findByText('Стоимость по дням')).toBeInTheDocument();
    await waitFor(() => {
      expect(within(dialog).getAllByText(formatCurrency(58500)).length).toBeGreaterThanOrEqual(1);
    });
  });

  it('применяет промокод, показывает скидку и сбрасывает его при изменении ввода', async () => {
    const user = userEvent.setup();
    renderModal();

    const dialog = await screen.findByRole('dialog');
    expect(await within(dialog).findByText('Стоимость по дням')).toBeInTheDocument();

    const promoInput = within(dialog).getByLabelText('Промокод');
    await user.type(promoInput, ' newyear10 ');
    await user.click(within(dialog).getByRole('button', { name: 'Применить' }));

    await waitFor(() => {
      const calls = quoteCalls();
      expect(
        calls.some(([, q]) => (q as QueryParams | undefined)?.promo_code === 'NEWYEAR10'),
      ).toBe(true);
    });
    expect(await within(dialog).findByText('Промокод применён')).toBeInTheDocument();
    expect(within(dialog).getByText('NEWYEAR10')).toBeInTheDocument();
    expect(within(dialog).getByText('Скидка по промокоду NEWYEAR10')).toBeInTheDocument();
    expect(within(dialog).getByText('−3 000 ₽')).toBeInTheDocument();
    await waitFor(() => {
      expect(within(dialog).getAllByText(formatCurrency(27000)).length).toBeGreaterThanOrEqual(1);
    });

    const callCountBeforeEdit = quoteCalls().length;
    await user.clear(promoInput);

    await waitFor(() => {
      expect(quoteCalls().length).toBeGreaterThan(callCountBeforeEdit);
      const lastCall = quoteCalls()[quoteCalls().length - 1];
      expect(lastCall[1]).not.toHaveProperty('promo_code');
    });
    await waitFor(() => {
      expect(within(dialog).queryByText('Промокод применён')).not.toBeInTheDocument();
    });
    expect(within(dialog).getAllByText(formatCurrency(30000)).length).toBeGreaterThanOrEqual(1);
  });

  it('показывает ошибку промокода у поля, блокирует подтверждение и позволяет убрать промокод', async () => {
    quoteHandler = (_roomTypeId, query) => {
      if (query.promo_code === 'BADCODE') {
        throw new ApiError(404, 'Промокод не найден');
      }
      return makeQuote(query);
    };
    const user = userEvent.setup();
    renderModal({ authenticated: true });

    const dialog = await screen.findByRole('dialog');
    expect(await within(dialog).findByText('Стоимость по дням')).toBeInTheDocument();
    const confirmButton = await within(dialog).findByRole('button', { name: 'Забронировать' });
    await waitFor(() => {
      expect(confirmButton).toBeEnabled();
    });

    const promoInput = within(dialog).getByLabelText('Промокод');
    await user.type(promoInput, 'badcode');
    await user.click(within(dialog).getByRole('button', { name: 'Применить' }));

    expect(await within(dialog).findByText('Промокод не найден')).toBeInTheDocument();
    expect(promoInput).toHaveAttribute('aria-invalid', 'true');
    expect(confirmButton).toBeDisabled();

    await user.click(within(dialog).getByRole('button', { name: 'Убрать промокод' }));

    await waitFor(() => {
      expect(within(dialog).queryByText('Промокод не найден')).not.toBeInTheDocument();
    });
    await waitFor(() => {
      expect(confirmButton).toBeEnabled();
    });
    expect(await within(dialog).findByText('Стоимость по дням')).toBeInTheDocument();
    expect(promoInput).toHaveValue('');
  });

  it('показывает общую ошибку расчёта и блокирует бронирование без промокода', async () => {
    quoteHandler = () => {
      throw new ApiError(404, 'Категория номера не найдена');
    };
    renderModal({ authenticated: true });

    const dialog = await screen.findByRole('dialog');
    expect(await within(dialog).findByText('Категория номера не найдена')).toBeInTheDocument();
    const confirmButton = await within(dialog).findByRole('button', { name: 'Забронировать' });
    expect(confirmButton).toBeDisabled();
    expect(within(dialog).queryByText('Промокод применён')).not.toBeInTheDocument();
  });

  it('отправляет промокод в POST /bookings и показывает снимок расчёта в успехе', async () => {
    const snapshotBooking: Booking = {
      ...bookingResponse,
      id: 88,
      code: 'SH-777888',
      total_price: 27000,
      subtotal: 30000,
      base_subtotal: 30000,
      discount_amount: 3000,
      promo_code: 'SALE10',
      rooms_count: 2,
      price_per_night: 5000,
      daily_prices: makeDailyPrices(5000, 5000),
    };
    postMock.mockResolvedValue(snapshotBooking as never);
    const user = userEvent.setup();
    renderModal({ authenticated: true });

    const dialog = await screen.findByRole('dialog');
    expect(await within(dialog).findByText('Стоимость по дням')).toBeInTheDocument();
    const promoInput = within(dialog).getByLabelText('Промокод');
    await user.type(promoInput, 'sale10');
    await user.click(within(dialog).getByRole('button', { name: 'Применить' }));
    await waitFor(() => {
      expect(
        quoteCalls().some(([, q]) => (q as QueryParams | undefined)?.promo_code === 'SALE10'),
      ).toBe(true);
    });
    await waitFor(() => {
      expect(within(dialog).getAllByText(formatCurrency(27000)).length).toBeGreaterThanOrEqual(1);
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
        rooms_count: 2,
        promo_code: 'SALE10',
      });
    });

    expect(await within(dialog).findByText('SH-777888')).toBeInTheDocument();
    expect(within(dialog).getByText('Промокод: SALE10')).toBeInTheDocument();
    expect(within(dialog).getByText('Скидка: 3 000 ₽')).toBeInTheDocument();
    expect(
      within(dialog).getByRole('region', { name: 'Детализация стоимости' }),
    ).toBeInTheDocument();
    expect(within(dialog).getAllByText(formatCurrency(27000)).length).toBeGreaterThanOrEqual(1);
  });
});
