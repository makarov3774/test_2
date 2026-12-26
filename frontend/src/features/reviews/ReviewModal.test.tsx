import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { Booking } from '../../types/api';
import { addDaysISO, todayISO } from '../../lib/format';
import { jsonResponse, renderWithProviders } from '../../test/render';
import { ReviewModal } from './ReviewModal';

function makeBooking(): Booking {
  const today = todayISO();
  return {
    id: 2,
    code: 'SH-1002',
    status: 'confirmed',
    hotel: {
      id: 11,
      name: 'Сочи Палас',
      city: 'Сочи',
      address: 'ул. Морская, 5',
      primary_photo: null,
    },
    room_type: { id: 101, name: 'Люкс', capacity: 2, beds: '2 кровати' },
    check_in: addDaysISO(today, -6),
    check_out: addDaysISO(today, -3),
    nights: 3,
    guests: 2,
    rooms_count: 1,
    price_per_night: 8000,
    total_price: 24000,
    created_at: '2026-12-20T10:00:00Z',
    cancelled_at: null,
    review_id: null,
    can_review: true,
  };
}

describe('ReviewModal', () => {
  it('позволяет выбрать оценку 1–10 и показывает подпись', async () => {
    const user = userEvent.setup();
    const booking = makeBooking();
    renderWithProviders(<ReviewModal open booking={booking} onClose={vi.fn()} />);

    expect(screen.getByText('Сочи Палас')).toBeInTheDocument();
    expect(screen.getByText('Нажмите на число, чтобы поставить оценку')).toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: 'Оценка 9' }));
    expect(screen.getByRole('radio', { name: 'Оценка 9' })).toBeChecked();
    expect(screen.getByText('9 из 10 — Отлично')).toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: 'Оценка 10' }));
    expect(screen.getByText('10 из 10 — Превосходно')).toBeInTheDocument();
  });

  it('валидирует обязательную оценку и короткий комментарий', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    const booking = makeBooking();
    renderWithProviders(<ReviewModal open booking={booking} onClose={vi.fn()} />);

    await user.click(screen.getByRole('button', { name: 'Отправить отзыв' }));
    expect(await screen.findByText('Выберите оценку от 1 до 10')).toBeInTheDocument();
    expect(
      screen.getByText('Комментарий должен содержать не менее 10 символов'),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: 'Оценка 8' }));
    await user.type(screen.getByLabelText(/^Комментарий/), 'Коротко');
    await user.click(screen.getByRole('button', { name: 'Отправить отзыв' }));

    expect(
      await screen.findByText('Комментарий должен содержать не менее 10 символов'),
    ).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('отправляет POST /reviews, инвалидирует запросы и показывает тост', async () => {
    const user = userEvent.setup();
    const booking = makeBooking();
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(
        {
          id: 1,
          hotel_id: booking.hotel.id,
          user: { id: 1, full_name: 'Иван Петров' },
          rating: 10,
          comment: 'Очень понравилось, вернёмся снова!',
          created_at: '2026-12-26T12:00:00Z',
        },
        201,
      ),
    );
    vi.stubGlobal('fetch', fetchMock);
    const onClose = vi.fn();
    const { queryClient } = renderWithProviders(
      <ReviewModal open booking={booking} onClose={onClose} />,
    );
    const invalidateSpy = vi.spyOn(queryClient, 'invalidateQueries');

    await user.click(screen.getByRole('radio', { name: 'Оценка 10' }));
    await user.type(screen.getByLabelText(/^Комментарий/), 'Очень понравилось, вернёмся снова!');
    await user.click(screen.getByRole('button', { name: 'Отправить отзыв' }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/reviews');
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual({
      booking_id: 2,
      rating: 10,
      comment: 'Очень понравилось, вернёмся снова!',
    });

    expect(await screen.findByText('Спасибо за отзыв!')).toBeInTheDocument();
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));

    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['bookings'] });
    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['hotel', 11] });
    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['reviews', 11] });
  });

  it('показывает ошибку API 409 внутри модалки', async () => {
    const user = userEvent.setup();
    const booking = makeBooking();
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ detail: 'Отзыв к бронированию уже оставлен' }, 409));
    vi.stubGlobal('fetch', fetchMock);
    const onClose = vi.fn();
    renderWithProviders(<ReviewModal open booking={booking} onClose={onClose} />);

    await user.click(screen.getByRole('radio', { name: 'Оценка 7' }));
    await user.type(screen.getByLabelText(/^Комментарий/), 'Было неплохо, но шумно ночью.');
    await user.click(screen.getByRole('button', { name: 'Отправить отзыв' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Отзыв к бронированию уже оставлен');
    expect(onClose).not.toHaveBeenCalled();
  });
});
