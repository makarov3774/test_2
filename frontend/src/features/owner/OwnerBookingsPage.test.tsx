import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { get, patch } from '../../api/client';
import type { OwnerBooking, OwnerBookingPage, OwnerHotelSummary } from '../../types/api';
import { renderWithProviders } from '../../test/render';
import OwnerBookingsPage from '../../pages/owner/OwnerBookingsPage';

vi.mock('../../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/client')>();
  return {
    ...actual,
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    deleteRequest: vi.fn(),
  };
});

const mockGet = vi.mocked(get);
const mockPatch = vi.mocked(patch);

const hotelSummary: OwnerHotelSummary = {
  id: 1,
  name: 'Гранд Аврора Москва',
  city: 'Москва',
  country: 'Россия',
  address: 'ул. Тверская, 12',
  stars: 5,
  rating: 9.3,
  reviews_count: 3,
  min_price: 12500,
  primary_photo: null,
  room_types_count: 4,
  total_units: 17,
  active_bookings_count: 2,
  created_at: '2026-12-01T08:00:00Z',
};

const confirmedBooking: OwnerBooking = {
  id: 15,
  code: 'SH-7K2M9Q4X',
  status: 'confirmed',
  hotel_id: 1,
  room_type_id: 1,
  hotel: {
    id: 1,
    name: 'Гранд Аврора Москва',
    city: 'Москва',
    address: 'ул. Тверская, 12',
    primary_photo: null,
  },
  room_type: {
    id: 1,
    name: 'Стандарт',
    capacity: 2,
    beds: '1 двуспальная кровать',
  },
  guest: {
    id: 1,
    full_name: 'Иван Петров',
    email: 'guest@stayhub.ru',
    phone: '+7 900 123-45-67',
  },
  check_in: '2026-12-28',
  check_out: '2026-12-31',
  nights: 3,
  guests: 2,
  rooms_count: 1,
  price_per_night: 12500,
  total_price: 37500,
  created_at: '2026-12-26T10:35:00Z',
  cancelled_at: null,
  review_id: null,
  can_review: false,
};

const cancelledBooking: OwnerBooking = {
  ...confirmedBooking,
  id: 16,
  code: 'SH-CANCELLED',
  status: 'cancelled',
  guest: {
    id: 2,
    full_name: 'Анна Смирнова',
    email: 'anna@stayhub.ru',
    phone: null,
  },
  total_price: 5000,
  cancelled_at: '2026-12-26T11:00:00Z',
};

function buildPage(page = 1): OwnerBookingPage {
  return {
    items: [confirmedBooking, cancelledBooking],
    total: 45,
    page,
    page_size: 20,
    pages: 3,
  };
}

describe('OwnerBookingsPage', () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockPatch.mockReset();

    mockGet.mockImplementation((path, query) => {
      if (path === '/owner/hotels') {
        return Promise.resolve([hotelSummary]);
      }
      if (path === '/owner/bookings') {
        return Promise.resolve(buildPage(Number(query?.page ?? 1)));
      }
      return Promise.reject(new Error(`Unexpected GET ${path}`));
    });
  });

  it('показывает список бронирований, гостя, сумму, статусы и счётчик всего', async () => {
    renderWithProviders(<OwnerBookingsPage />, { route: '/owner/bookings' });

    expect(await screen.findByText('Иван Петров')).toBeInTheDocument();
    expect(screen.getByText('guest@stayhub.ru')).toBeInTheDocument();
    expect(screen.getByText('+7 900 123-45-67')).toBeInTheDocument();
    expect(screen.getAllByText('Стандарт').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('Гранд Аврора Москва').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('37 500 ₽')).toBeInTheDocument();
    expect(screen.getByText('Анна Смирнова')).toBeInTheDocument();
    expect(screen.getAllByText('Подтверждено').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('Отменено').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/Всего бронирований/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('45').length).toBeGreaterThanOrEqual(1);

    expect(screen.getAllByRole('button', { name: 'Отменить' })).toHaveLength(1);
    expect(mockGet).toHaveBeenCalledWith('/owner/bookings', {
      page: 1,
      page_size: 20,
      status: undefined,
      hotel_id: undefined,
    });
  });

  it('фильтрует по статусу и отелю, сбрасывая страницу на первую', async () => {
    const user = userEvent.setup();
    renderWithProviders(<OwnerBookingsPage />, { route: '/owner/bookings' });
    await screen.findByText('Иван Петров');

    await user.click(screen.getByRole('button', { name: 'Следующая страница' }));
    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledWith(
        '/owner/bookings',
        expect.objectContaining({ page: 2, page_size: 20 }),
      );
    });

    await user.selectOptions(screen.getByLabelText('Статус'), 'cancelled');
    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledWith('/owner/bookings', {
        page: 1,
        page_size: 20,
        status: 'cancelled',
        hotel_id: undefined,
      });
    });

    await user.selectOptions(screen.getByLabelText('Отель'), '1');
    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledWith('/owner/bookings', {
        page: 1,
        page_size: 20,
        status: 'cancelled',
        hotel_id: 1,
      });
    });
  });

  it('отменяет подтверждённое бронирование через PATCH с подтверждением', async () => {
    const user = userEvent.setup();
    mockPatch.mockResolvedValue({
      ...confirmedBooking,
      status: 'cancelled',
      cancelled_at: '2026-12-26T12:00:00Z',
    });

    renderWithProviders(<OwnerBookingsPage />, { route: '/owner/bookings' });
    await screen.findByText('Иван Петров');

    await user.click(screen.getByRole('button', { name: 'Отменить' }));
    const dialog = await screen.findByRole('dialog', { name: 'Отменить бронирование?' });
    expect(within(dialog).getByText(/SH-7K2M9Q4X/)).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Да, отменить' }));

    await waitFor(() => {
      expect(mockPatch).toHaveBeenCalledWith('/owner/bookings/15', { status: 'cancelled' });
    });
    expect(await screen.findByText('Бронирование отменено')).toBeInTheDocument();
  });

  it('переключает страницу через пагинацию', async () => {
    const user = userEvent.setup();
    renderWithProviders(<OwnerBookingsPage />, { route: '/owner/bookings' });
    await screen.findByText('Иван Петров');

    expect(screen.getByRole('button', { name: 'Страница 1' })).toHaveAttribute(
      'aria-current',
      'page',
    );

    await user.click(screen.getByRole('button', { name: 'Следующая страница' }));

    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledWith(
        '/owner/bookings',
        expect.objectContaining({ page: 2, page_size: 20 }),
      );
    });
    expect(await screen.findByRole('button', { name: 'Страница 2' })).toHaveAttribute(
      'aria-current',
      'page',
    );
  });

  it('показывает EmptyState, если бронирований нет', async () => {
    mockGet.mockImplementation((path) => {
      if (path === '/owner/hotels') {
        return Promise.resolve([hotelSummary]);
      }
      if (path === '/owner/bookings') {
        return Promise.resolve({
          items: [],
          total: 0,
          page: 1,
          page_size: 20,
          pages: 0,
        });
      }
      return Promise.reject(new Error(`Unexpected GET ${path}`));
    });

    renderWithProviders(<OwnerBookingsPage />, { route: '/owner/bookings' });
    expect(await screen.findByText('Бронирований пока нет')).toBeInTheDocument();
  });
});
