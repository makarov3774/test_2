import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  Building2,
  CalendarCheck,
  Gauge,
  Plus,
  Star,
  TrendingUp,
  Wallet,
} from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { EmptyState } from '../../components/ui/EmptyState';
import { ErrorState } from '../../components/ui/ErrorState';
import { Skeleton } from '../../components/ui/Skeleton';
import { getErrorMessage } from '../../api/client';
import { formatCurrency, formatDateShort, formatRating } from '../../lib/format';
import { OWNER_STATS_PERIODS } from '../../lib/constants';
import { pluralize } from '../../lib/utils';
import type { StatsPeriod } from '../../types/api';
import { OwnerShell } from '../../features/owner/OwnerShell';
import { StatCard } from '../../features/owner/StatCard';
import { BookingsStatusChart, RevenueChart } from '../../features/owner/DashboardCharts';
import { fetchOwnerStats, ownerKeys } from '../../features/owner/api';
import '../../features/owner/owner.css';

function DashboardSkeleton() {
  return (
    <div className="owner-dashboard" aria-label="Загрузка статистики" role="status">
      <div className="owner-kpi-grid">
        {Array.from({ length: 6 }, (_, index) => (
          <Card key={index} className="owner-skeleton-card">
            <Skeleton width="55%" height={14} />
            <Skeleton width="70%" height={30} />
            <Skeleton width="45%" height={12} />
          </Card>
        ))}
      </div>
      <div className="owner-charts-grid">
        <Card className="owner-skeleton-card">
          <Skeleton width="35%" height={20} />
          <Skeleton height={240} />
        </Card>
        <Card className="owner-skeleton-card">
          <Skeleton width="45%" height={20} />
          <Skeleton height={240} />
        </Card>
      </div>
    </div>
  );
}

export default function OwnerDashboardPage() {
  const [period, setPeriod] = useState<StatsPeriod>(30);

  const statsQuery = useQuery({
    queryKey: ownerKeys.stats(period),
    queryFn: () => fetchOwnerStats(period),
  });

  const stats = statsQuery.data;
  const grossRevenue = stats?.gross_revenue ?? 0;
  const discountsTotal = stats?.discounts_total ?? 0;
  const bookingsWithPromo = stats?.bookings_with_promo_count ?? 0;

  return (
    <OwnerShell>
      <header className="owner-page-header">
        <div className="owner-page-header__titles">
          <span className="owner-eyebrow">Обзор</span>
          <h1 className="owner-page-title">Дашборд владельца</h1>
          <p className="owner-page-subtitle">
            Выручка, бронирования и загрузка ваших отелей за выбранный период.
          </p>
        </div>
        <div className="owner-segmented" role="group" aria-label="Период статистики">
          {OWNER_STATS_PERIODS.map((option) => (
            <button
              key={option.value}
              type="button"
              className="owner-segmented__btn"
              aria-pressed={period === option.value}
              onClick={() => setPeriod(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </header>

      {statsQuery.isLoading ? (
        <DashboardSkeleton />
      ) : statsQuery.isError ? (
        <Card>
          <ErrorState
            title="Не удалось загрузить статистику"
            message={getErrorMessage(statsQuery.error)}
            onRetry={() => void statsQuery.refetch()}
          />
        </Card>
      ) : stats ? (
        stats.hotels_count === 0 ? (
          <Card className="owner-welcome">
            <EmptyState
              icon={Building2}
              title="У вас пока нет отелей"
              description="Добавьте первый отель, чтобы принимать бронирования и видеть статистику."
              action={
                <Link to="/owner/hotels" className="btn btn--primary">
                  <Plus size={18} aria-hidden="true" />
                  Добавить отель
                </Link>
              }
            />
          </Card>
        ) : (
          <div className="owner-dashboard">
            <section className="owner-kpi-grid" aria-label="Ключевые показатели">
              <StatCard
                label="Доход за период"
                value={formatCurrency(stats.total_revenue)}
                hint={`С учётом сезонных цен и скидок · ${formatDateShort(stats.from_date)} — ${formatDateShort(stats.to_date)}`}
                icon={Wallet}
                accent="primary"
              />
              <StatCard
                label="Доход в этом месяце"
                value={formatCurrency(stats.revenue_this_month)}
                hint="С начала текущего месяца"
                icon={TrendingUp}
                accent="success"
              />
              <StatCard
                label="Бронирований"
                value={stats.bookings_count}
                hint={`Активных: ${stats.active_bookings_count} · Отменено: ${stats.cancelled_bookings_count}`}
                icon={CalendarCheck}
                accent="rating"
              />
              <StatCard
                label="Загрузка"
                value={`${formatRating(stats.occupancy_rate)}%`}
                hint="Средняя загрузка номеров за период"
                icon={Gauge}
                accent="warning"
                progress={stats.occupancy_rate}
              />
              <StatCard
                label="Средний рейтинг"
                value={formatRating(stats.average_rating)}
                hint={
                  stats.average_rating > 0
                    ? 'Средняя оценка ваших отелей'
                    : 'Пока нет отзывов'
                }
                icon={Star}
                accent="rating"
              />
              <StatCard
                label="Отелей / категорий"
                value={`${stats.hotels_count} / ${stats.rooms_count}`}
                hint={`${stats.rooms_count} ${pluralize(stats.rooms_count, ['номер', 'номера', 'номеров'])} в категориях`}
                icon={Building2}
                accent="primary"
              />
            </section>

            <Card className="owner-revenue-breakdown">
              <div className="owner-card-heading">
                <div>
                  <h2 className="owner-card-title">Детализация выручки</h2>
                  <p className="owner-card-subtitle">
                    Суммы по подтверждённым бронированиям за период
                  </p>
                </div>
              </div>
              <dl className="owner-revenue-breakdown__grid">
                <div className="owner-revenue-breakdown__item">
                  <dt>До скидок</dt>
                  <dd>{formatCurrency(grossRevenue)}</dd>
                </div>
                <div className="owner-revenue-breakdown__item">
                  <dt>Скидки по промокодам</dt>
                  <dd>{formatCurrency(discountsTotal)}</dd>
                </div>
                <div className="owner-revenue-breakdown__item">
                  <dt>Броней с промокодом</dt>
                  <dd>{bookingsWithPromo}</dd>
                </div>
              </dl>
            </Card>

            <div className="owner-charts-grid">
              <Card className="owner-chart-card">
                <div className="owner-card-heading">
                  <div>
                    <h2 className="owner-card-title">Выручка по дням</h2>
                    <p className="owner-card-subtitle">
                      Подтверждённые бронирования за период {stats.period_days} дней
                    </p>
                  </div>
                </div>
                <RevenueChart data={stats.revenue_by_day} />
              </Card>

              <Card className="owner-chart-card">
                <div className="owner-card-heading">
                  <div>
                    <h2 className="owner-card-title">Структура бронирований</h2>
                    <p className="owner-card-subtitle">Все брони, созданные за период</p>
                  </div>
                </div>
                <BookingsStatusChart data={stats.bookings_by_status} />
              </Card>
            </div>

            <div className="owner-dashboard-bottom">
              <Card className="owner-chart-card">
                <div className="owner-card-heading">
                  <div>
                    <h2 className="owner-card-title">Загрузка по отелям</h2>
                    <p className="owner-card-subtitle">Процент занятости номеров за период</p>
                  </div>
                </div>
                {stats.occupancy_by_hotel.length === 0 ? (
                  <EmptyState
                    icon={Building2}
                    title="Нет данных о загрузке"
                    description="Добавьте категории номеров, чтобы отслеживать загрузку отелей."
                  />
                ) : (
                  <ul className="owner-occupancy-list">
                    {stats.occupancy_by_hotel.map((item) => {
                      const rate = Math.min(Math.max(item.occupancy_rate, 0), 100);
                      return (
                        <li key={item.hotel_id} className="owner-occupancy-item">
                          <div className="owner-occupancy-item__top">
                            <div className="owner-occupancy-item__name">
                              <strong>{item.hotel_name}</strong>
                              <span>
                                {item.bookings_count}{' '}
                                {pluralize(item.bookings_count, ['бронирование', 'бронирования', 'бронирований'])}
                              </span>
                            </div>
                            <div className="owner-occupancy-item__values">
                              <strong>{formatRating(item.occupancy_rate)}%</strong>
                              <span>{formatCurrency(item.revenue)}</span>
                            </div>
                          </div>
                          <div
                            className="owner-progress"
                            role="progressbar"
                            aria-label={`Загрузка отеля ${item.hotel_name}`}
                            aria-valuemin={0}
                            aria-valuemax={100}
                            aria-valuenow={Math.round(rate)}
                          >
                            <span className="owner-progress__bar" style={{ width: `${rate}%` }} />
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </Card>

              <Card className="owner-chart-card">
                <div className="owner-card-heading">
                  <div>
                    <h2 className="owner-card-title">Топ категорий</h2>
                    <p className="owner-card-subtitle">Самые доходные категории номеров</p>
                  </div>
                </div>
                {stats.top_rooms.length === 0 ? (
                  <EmptyState
                    icon={TrendingUp}
                    title="Пока нет данных по категориям"
                    description="Когда появятся подтверждённые бронирования, здесь будет рейтинг категорий."
                  />
                ) : (
                  <div className="owner-table-wrap">
                    <table className="owner-table owner-top-rooms">
                      <thead>
                        <tr>
                          <th>Категория</th>
                          <th>Отель</th>
                          <th>Бронирований</th>
                          <th>Выручка</th>
                        </tr>
                      </thead>
                      <tbody>
                        {stats.top_rooms.map((room) => (
                          <tr key={room.room_id}>
                            <td data-label="Категория">
                              <strong>{room.room_name}</strong>
                            </td>
                            <td data-label="Отель" className="text-secondary">
                              {room.hotel_name}
                            </td>
                            <td data-label="Бронирований">{room.bookings_count}</td>
                            <td data-label="Выручка" className="owner-table__price">
                              {formatCurrency(room.revenue)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </div>
          </div>
        )
      ) : null}
    </OwnerShell>
  );
}
