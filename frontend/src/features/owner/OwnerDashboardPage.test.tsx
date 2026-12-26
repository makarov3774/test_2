import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApiError, get } from '../../api/client';
import type { OwnerStats } from '../../types/api';
import { renderWithProviders } from '../../test/render';
import OwnerDashboardPage from '../../pages/owner/OwnerDashboardPage';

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

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="chart-container">{children}</div>
  ),
  AreaChart: () => <div data-testid="area-chart" />,
  Area: () => null,
  CartesianGrid: () => null,
  XAxis: () => null,
  YAxis: () => null,
  Tooltip: () => null,
  PieChart: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Pie: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Cell: () => null,
}));

const mockGet = vi.mocked(get);

const baseStats: OwnerStats = {
  period_days: 30,
  from_date: '2026-11-27',
  to_date: '2026-12-26',
  total_revenue: 486500,
  gross_revenue: 500000,
  discounts_total: 13500,
  bookings_with_promo_count: 3,
  revenue_this_month: 312000,
  bookings_count: 14,
  active_bookings_count: 5,
  cancelled_bookings_count: 2,
  occupancy_rate: 37.4,
  average_rating: 8.9,
  hotels_count: 4,
  rooms_count: 47,
  revenue_by_day: [
    { date: '2026-11-27', revenue: 0 },
    { date: '2026-11-28', revenue: 25000 },
    { date: '2026-12-26', revenue: 37500 },
  ],
  bookings_by_status: [
    { status: 'confirmed', count: 12 },
    { status: 'cancelled', count: 2 },
  ],
  occupancy_by_hotel: [
    {
      hotel_id: 1,
      hotel_name: 'Гранд Аврора Москва',
      occupancy_rate: 52.1,
      revenue: 185000,
      bookings_count: 4,
    },
  ],
  top_rooms: [
    {
      room_id: 1,
      room_name: 'Стандарт',
      hotel_name: 'Гранд Аврора Москва',
      bookings_count: 3,
      revenue: 112500,
    },
  ],
};

describe('OwnerDashboardPage', () => {
  beforeEach(() => {
    mockGet.mockReset();
  });

  it('показывает KPI, графики и топ категорий из статистики', async () => {
    mockGet.mockResolvedValue(baseStats);
    renderWithProviders(<OwnerDashboardPage />, { route: '/owner' });

    expect(await screen.findByText('486 500 ₽')).toBeInTheDocument();
    expect(screen.getByText('312 000 ₽')).toBeInTheDocument();
    expect(screen.getByText('Доход за период')).toBeInTheDocument();
    expect(screen.getByText('Доход в этом месяце')).toBeInTheDocument();
    expect(screen.getAllByText('Бронирований').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Загрузка')).toBeInTheDocument();
    expect(screen.getByText('37,4%')).toBeInTheDocument();
    expect(screen.getByText('Средний рейтинг')).toBeInTheDocument();
    expect(screen.getByText('8,9')).toBeInTheDocument();
    expect(screen.getByText('Отелей / категорий')).toBeInTheDocument();
    expect(screen.getByText('4 / 47')).toBeInTheDocument();
    expect(screen.getByText('Активных: 5 · Отменено: 2')).toBeInTheDocument();

    expect(screen.getByText('Выручка по дням')).toBeInTheDocument();
    expect(screen.getByText('Структура бронирований')).toBeInTheDocument();
    expect(screen.getByText('Стандарт')).toBeInTheDocument();
    expect(screen.getAllByText('Гранд Аврора Москва').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('112 500 ₽')).toBeInTheDocument();

    const occupancyBar = screen.getByRole('progressbar', { name: 'Загрузка' });
    expect(occupancyBar).toHaveAttribute('aria-valuenow', '37');
    expect(mockGet).toHaveBeenCalledWith('/owner/stats', { period: 30 });
  });

  it('показывает детализацию выручки: до скидок, скидки и брони с промокодом', async () => {
    mockGet.mockResolvedValue(baseStats);
    renderWithProviders(<OwnerDashboardPage />, { route: '/owner' });

    expect(await screen.findByText('Детализация выручки')).toBeInTheDocument();
    expect(screen.getByText(/С учётом сезонных цен и скидок/)).toBeInTheDocument();

    const grossItem = screen.getByText('До скидок').closest('div');
    expect(grossItem).not.toBeNull();
    expect(within(grossItem as HTMLElement).getByText('500 000 ₽')).toBeInTheDocument();

    const discountsItem = screen.getByText('Скидки по промокодам').closest('div');
    expect(discountsItem).not.toBeNull();
    expect(within(discountsItem as HTMLElement).getByText('13 500 ₽')).toBeInTheDocument();

    const promoBookingsItem = screen.getByText('Броней с промокодом').closest('div');
    expect(promoBookingsItem).not.toBeNull();
    expect(within(promoBookingsItem as HTMLElement).getByText('3')).toBeInTheDocument();
  });

  it('показывает нули в детализации, если новые поля статистики отсутствуют', async () => {
    const legacyStats: OwnerStats = { ...baseStats };
    delete legacyStats.gross_revenue;
    delete legacyStats.discounts_total;
    delete legacyStats.bookings_with_promo_count;
    mockGet.mockResolvedValue(legacyStats);

    renderWithProviders(<OwnerDashboardPage />, { route: '/owner' });

    expect(await screen.findByText('Детализация выручки')).toBeInTheDocument();

    const grossItem = screen.getByText('До скидок').closest('div');
    expect(grossItem).not.toBeNull();
    expect(within(grossItem as HTMLElement).getByText('0 ₽')).toBeInTheDocument();

    const discountsItem = screen.getByText('Скидки по промокодам').closest('div');
    expect(discountsItem).not.toBeNull();
    expect(within(discountsItem as HTMLElement).getByText('0 ₽')).toBeInTheDocument();

    const promoBookingsItem = screen.getByText('Броней с промокодом').closest('div');
    expect(promoBookingsItem).not.toBeNull();
    expect(within(promoBookingsItem as HTMLElement).getByText('0')).toBeInTheDocument();
  });

  it('переключает период 30/90/365 и запрашивает статистику заново', async () => {
    const user = userEvent.setup();
    mockGet.mockImplementation((_path, query) =>
      Promise.resolve({ ...baseStats, period_days: Number(query?.period ?? 30) }),
    );

    renderWithProviders(<OwnerDashboardPage />, { route: '/owner' });
    await screen.findByText('486 500 ₽');

    const period90 = screen.getByRole('button', { name: '90 дней' });
    expect(period90).toHaveAttribute('aria-pressed', 'false');
    await user.click(period90);

    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledWith('/owner/stats', { period: 90 });
    });
    expect(period90).toHaveAttribute('aria-pressed', 'true');

    await user.click(screen.getByRole('button', { name: '365 дней' }));
    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledWith('/owner/stats', { period: 365 });
    });
  });

  it('показывает приветственный EmptyState с CTA, если у владельца нет отелей', async () => {
    mockGet.mockResolvedValue({
      ...baseStats,
      hotels_count: 0,
      rooms_count: 0,
      total_revenue: 0,
      revenue_this_month: 0,
      bookings_count: 0,
      active_bookings_count: 0,
      cancelled_bookings_count: 0,
      average_rating: 0,
      occupancy_rate: 0,
      revenue_by_day: [],
      bookings_by_status: [
        { status: 'confirmed', count: 0 },
        { status: 'cancelled', count: 0 },
      ],
      occupancy_by_hotel: [],
      top_rooms: [],
    });

    renderWithProviders(<OwnerDashboardPage />, { route: '/owner' });

    expect(await screen.findByText('У вас пока нет отелей')).toBeInTheDocument();
    const cta = screen.getByRole('link', { name: /Добавить отель/i });
    expect(cta).toHaveAttribute('href', '/owner/hotels');
    expect(screen.queryByText('Доход за период')).not.toBeInTheDocument();
  });

  it('показывает ошибку и повторяет запрос по кнопке «Повторить»', async () => {
    const user = userEvent.setup();
    mockGet
      .mockRejectedValueOnce(new ApiError(500, null))
      .mockResolvedValueOnce(baseStats);

    renderWithProviders(<OwnerDashboardPage />, { route: '/owner' });

    expect(await screen.findByText('Не удалось загрузить статистику')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Повторить' }));
    expect(await screen.findByText('486 500 ₽')).toBeInTheDocument();
  });

  it('показывает пустой график, если дохода за период нет', async () => {
    mockGet.mockResolvedValue({
      ...baseStats,
      total_revenue: 0,
      revenue_by_day: [
        { date: '2026-11-27', revenue: 0 },
        { date: '2026-11-28', revenue: 0 },
      ],
    });

    renderWithProviders(<OwnerDashboardPage />, { route: '/owner' });

    expect(await screen.findByText('Пока нет дохода за период')).toBeInTheDocument();
  });
});
