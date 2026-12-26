import { useId } from 'react';
import { formatCurrency, formatPriceDate } from '../../lib/format';
import { cn, pluralize } from '../../lib/utils';
import type { DailyPrice } from '../../types/api';
import './pricing.css';

export interface PriceBreakdownProps {
  dailyPrices: DailyPrice[];
  roomsCount: number;
  subtotal: number;
  totalPrice: number;
  discountAmount?: number;
  promoCode?: string | null;
  baseSubtotal?: number;
  seasonalAdjustment?: number;
  compact?: boolean;
  className?: string;
}

const NIGHT_FORMS = ['ночь', 'ночи', 'ночей'] as const;

function isFiniteNumber(value: number | undefined): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

export function PriceBreakdown({
  dailyPrices,
  roomsCount,
  subtotal,
  totalPrice,
  discountAmount,
  promoCode,
  baseSubtotal,
  seasonalAdjustment,
  compact = false,
  className,
}: PriceBreakdownProps) {
  const headingId = useId();
  const safeRoomsCount = Math.max(1, Math.trunc(isFiniteNumber(roomsCount) ? roomsCount : 1));
  const nights = dailyPrices.length;

  const years = new Set(
    dailyPrices
      .map((day) => day.date.slice(0, 4))
      .filter((year) => /^\d{4}$/.test(year)),
  );
  const includeYear = years.size > 1;

  const discount = isFiniteNumber(discountAmount) ? discountAmount : 0;
  const adjustment = isFiniteNumber(seasonalAdjustment) ? seasonalAdjustment : 0;
  const promo = promoCode?.trim() ?? '';

  return (
    <section
      className={cn(
        'price-breakdown',
        compact && 'price-breakdown--compact',
        className,
      )}
      aria-labelledby={compact ? undefined : headingId}
      aria-label={compact ? 'Детализация стоимости' : undefined}
    >
      {!compact && (
        <h3 id={headingId} className="price-breakdown__title">
          Стоимость по дням
        </h3>
      )}

      {dailyPrices.length > 0 && (
        <ul className="price-breakdown__days" aria-label="Стоимость по дням">
          {dailyPrices.map((day, index) => {
            const isSeasonal = day.seasonal_price_id != null;
            const hasBaseDiff = day.base_price !== day.price_per_night;
            const dayTotal = day.price_per_night * safeRoomsCount;

            return (
              <li key={`${day.date}-${index}`} className="price-breakdown__day">
                <div className="price-breakdown__day-info">
                  <div className="price-breakdown__day-head">
                    <time
                      className="price-breakdown__date"
                      dateTime={day.date}
                    >
                      {formatPriceDate(day.date, includeYear)}
                    </time>
                    {isSeasonal && (
                      <span className="price-breakdown__badge">
                        Сезонная цена
                      </span>
                    )}
                    {isSeasonal && day.seasonal_label && (
                      <span className="price-breakdown__season-label">
                        {day.seasonal_label}
                      </span>
                    )}
                  </div>

                  <div className="price-breakdown__day-prices">
                    <span className="price-breakdown__price">
                      {formatCurrency(day.price_per_night)}
                    </span>
                    {hasBaseDiff && (
                      <s
                        className="price-breakdown__base-price"
                        aria-label={`Базовая цена ${formatCurrency(day.base_price)}`}
                        title="Базовая цена до сезонной корректировки"
                      >
                        {formatCurrency(day.base_price)}
                      </s>
                    )}
                    {safeRoomsCount > 1 && (
                      <span className="price-breakdown__rooms">
                        × {safeRoomsCount} номеров
                      </span>
                    )}
                  </div>
                </div>

                <span className="price-breakdown__day-total">
                  {formatCurrency(dayTotal)}
                </span>
              </li>
            );
          })}
        </ul>
      )}

      <dl className="price-breakdown__summary">
        <div className="price-breakdown__row">
          <dt className="price-breakdown__label">
            Проживание ({nights} {pluralize(nights, NIGHT_FORMS)})
          </dt>
          <dd className="price-breakdown__value">
            {formatCurrency(subtotal)}
          </dd>
        </div>

        {isFiniteNumber(baseSubtotal) && baseSubtotal !== subtotal && (
          <div className="price-breakdown__row">
            <dt className="price-breakdown__label">Базовая стоимость</dt>
            <dd className="price-breakdown__value">
              {formatCurrency(baseSubtotal)}
            </dd>
          </div>
        )}

        {adjustment !== 0 && (
          <div className="price-breakdown__row">
            <dt className="price-breakdown__label">
              {adjustment > 0 ? 'Сезонная надбавка' : 'Сезонная скидка'}
            </dt>
            <dd className="price-breakdown__value">
              {adjustment > 0
                ? `+${formatCurrency(adjustment)}`
                : `\u2212${formatCurrency(Math.abs(adjustment))}`}
            </dd>
          </div>
        )}

        {discount > 0 && (
          <div className="price-breakdown__row">
            <dt className="price-breakdown__label">
              {promo ? `Скидка по промокоду ${promo}` : 'Скидка по промокоду'}
            </dt>
            <dd className="price-breakdown__value">
              {`\u2212${formatCurrency(discount)}`}
            </dd>
          </div>
        )}

        <div className="price-breakdown__row price-breakdown__row--total">
          <dt className="price-breakdown__label">Итого</dt>
          <dd className="price-breakdown__value price-breakdown__total">
            <strong>{formatCurrency(totalPrice)}</strong>
          </dd>
        </div>
      </dl>
    </section>
  );
}

export default PriceBreakdown;
