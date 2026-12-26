import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { TooltipProps } from 'recharts';
import type { BookingsByStatus, RevenueByDay } from '../../types/api';
import { formatCurrency, formatDateShort } from '../../lib/format';
import { pluralize } from '../../lib/utils';
import { EmptyState } from '../../components/ui/EmptyState';
import { TrendingUp } from 'lucide-react';

function formatShortDay(iso: string): string {
  return formatDateShort(iso).slice(0, 5);
}

function formatCompactMoney(value: number): string {
  const abs = Math.abs(value);
  if (abs >= 1_000_000) {
    return `${(value / 1_000_000).toLocaleString('ru-RU', { maximumFractionDigits: 1 })} млн`;
  }
  if (abs >= 1_000) {
    return `${Math.round(value / 1_000)} тыс.`;
  }
  return String(value);
}

interface RevenueTooltipProps extends TooltipProps<number, string> {
  active?: boolean;
  payload?: Array<{ payload?: RevenueByDay; value?: number }>;
  label?: string | number;
}

function RevenueTooltip({ active, payload }: RevenueTooltipProps) {
  if (!active || !payload || payload.length === 0) {
    return null;
  }
  const point = payload[0]?.payload;
  const date = point?.date ?? '';
  const value = point?.revenue ?? Number(payload[0]?.value ?? 0);

  return (
    <div className="owner-chart-tooltip">
      <span className="owner-chart-tooltip__label">{date ? formatDateShort(date) : '—'}</span>
      <strong className="owner-chart-tooltip__value">{formatCurrency(value)}</strong>
    </div>
  );
}

export interface RevenueChartProps {
  data: RevenueByDay[];
}

export function RevenueChart({ data }: RevenueChartProps) {
  const hasRevenue = data.some((item) => item.revenue > 0);

  if (data.length === 0 || !hasRevenue) {
    return (
      <EmptyState
        icon={TrendingUp}
        title="Пока нет дохода за период"
        description="Когда появятся подтверждённые бронирования, здесь отобразится выручка по дням."
      />
    );
  }

  return (
    <div className="owner-chart" role="img" aria-label="График выручки по дням за выбранный период">
      <ResponsiveContainer width="100%" height={260}>
        <AreaChart data={data} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="owner-revenue-gradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--color-primary)" stopOpacity={0.36} />
              <stop offset="100%" stopColor="var(--color-primary)" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={formatShortDay}
            tick={{ fill: 'var(--color-text-muted)', fontSize: 12 }}
            tickLine={false}
            axisLine={{ stroke: 'var(--color-border)' }}
            minTickGap={24}
          />
          <YAxis
            tickFormatter={formatCompactMoney}
            tick={{ fill: 'var(--color-text-muted)', fontSize: 12 }}
            tickLine={false}
            axisLine={false}
            width={64}
          />
          <Tooltip content={<RevenueTooltip />} cursor={{ stroke: 'var(--color-border-strong)' }} />
          <Area
            type="monotone"
            dataKey="revenue"
            name="Выручка"
            stroke="var(--color-primary)"
            strokeWidth={2.5}
            fill="url(#owner-revenue-gradient)"
            activeDot={{ r: 5, fill: 'var(--color-primary)', stroke: 'var(--color-surface)', strokeWidth: 2 }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export interface BookingsStatusChartProps {
  data: BookingsByStatus[];
}

export function BookingsStatusChart({ data }: BookingsStatusChartProps) {
  const confirmed = data.find((item) => item.status === 'confirmed')?.count ?? 0;
  const cancelled = data.find((item) => item.status === 'cancelled')?.count ?? 0;
  const total = confirmed + cancelled;

  if (total === 0) {
    return (
      <EmptyState
        title="Пока нет бронирований за период"
        description="Распределение подтверждённых и отменённых броней появится здесь."
      />
    );
  }

  const chartData = [
    {
      status: 'confirmed' as const,
      name: 'Подтверждено',
      value: confirmed,
      color: 'var(--color-success)',
    },
    {
      status: 'cancelled' as const,
      name: 'Отменено',
      value: cancelled,
      color: 'var(--color-danger)',
    },
  ];

  return (
    <div className="owner-status-chart">
      <div className="owner-chart" role="img" aria-label={`Структура бронирований: подтверждено ${confirmed}, отменено ${cancelled}`}>
        <ResponsiveContainer width="100%" height={220}>
          <PieChart>
            <Pie
              data={chartData}
              dataKey="value"
              nameKey="name"
              innerRadius={58}
              outerRadius={88}
              paddingAngle={2}
              stroke="var(--color-surface)"
              strokeWidth={2}
            >
              {chartData.map((entry) => (
                <Cell key={entry.status} fill={entry.color} />
              ))}
            </Pie>
            <Tooltip
              formatter={(value: number, name: string) => [
                `${value} ${pluralize(Number(value), ['бронирование', 'бронирования', 'бронирований'])}`,
                name,
              ]}
              contentStyle={{
                backgroundColor: 'var(--color-surface)',
                borderColor: 'var(--color-border)',
                borderRadius: 'var(--radius-md)',
                color: 'var(--color-text)',
                boxShadow: 'var(--shadow-md)',
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <ul className="owner-status-legend">
        <li>
          <span className="owner-status-legend__dot owner-status-legend__dot--confirmed" aria-hidden="true" />
          <span className="owner-status-legend__label">Подтверждено</span>
          <strong>{confirmed}</strong>
        </li>
        <li>
          <span className="owner-status-legend__dot owner-status-legend__dot--cancelled" aria-hidden="true" />
          <span className="owner-status-legend__label">Отменено</span>
          <strong>{cancelled}</strong>
        </li>
      </ul>
    </div>
  );
}
