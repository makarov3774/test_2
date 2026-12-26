import { describe, expect, it } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import { formatCurrency, formatPriceDate } from '../../lib/format';
import type { DailyPrice } from '../../types/api';
import { PriceBreakdown } from './PriceBreakdown';

function makeDay(overrides: Partial<DailyPrice> = {}): DailyPrice {
  return {
    date: '2026-12-28',
    base_price: 5000,
    price_per_night: 5000,
    seasonal_price_id: null,
    seasonal_label: null,
    ...overrides,
  };
}

describe('PriceBreakdown', () => {
  it('рендерит строку на каждый день с датой и ценой, а также сводку', () => {
    render(
      <PriceBreakdown
        dailyPrices={[
          makeDay({ date: '2026-12-28', price_per_night: 5000 }),
          makeDay({ date: '2026-12-29', price_per_night: 6000 }),
        ]}
        roomsCount={1}
        subtotal={11000}
        totalPrice={11000}
      />,
    );

    expect(
      screen.getByRole('region', { name: 'Стоимость по дням' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Стоимость по дням')).toBeInTheDocument();

    const rows = screen.getAllByRole('listitem');
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent(formatPriceDate('2026-12-28', false));
    expect(rows[0]).toHaveTextContent('5 000 ₽');
    expect(rows[0].querySelector('time')).toHaveAttribute('dateTime', '2026-12-28');
    expect(rows[1]).toHaveTextContent(formatPriceDate('2026-12-29', false));
    expect(rows[1]).toHaveTextContent('6 000 ₽');

    expect(screen.getByText('Проживание (2 ночи)')).toBeInTheDocument();
    expect(screen.getAllByText('11 000 ₽')).toHaveLength(2);
    expect(screen.getByText('Итого')).toBeInTheDocument();
    expect(rows[0].querySelector('.price-breakdown__base-price')).toBeNull();
    expect(screen.queryByText('Сезонная цена')).not.toBeInTheDocument();
  });

  it('показывает сезонную метку, подпись и зачёркнутую базовую цену', () => {
    render(
      <PriceBreakdown
        dailyPrices={[
          makeDay({
            date: '2026-12-31',
            base_price: 5000,
            price_per_night: 6500,
            seasonal_price_id: 7,
            seasonal_label: 'Новогодние праздники',
          }),
        ]}
        roomsCount={1}
        subtotal={6500}
        totalPrice={6500}
      />,
    );

    const row = screen.getByRole('listitem');
    expect(within(row).getByText('Сезонная цена')).toBeInTheDocument();
    expect(within(row).getByText('Новогодние праздники')).toBeInTheDocument();
    const prices = within(row).getAllByText('6 500 ₽');
    expect(prices).toHaveLength(2);
    expect(prices[0]).toHaveClass('price-breakdown__price');
    expect(prices[1]).toHaveClass('price-breakdown__day-total');

    const basePrice = within(row).getByText('5 000 ₽');
    expect(basePrice.tagName).toBe('S');
    expect(basePrice).toHaveClass('price-breakdown__base-price');
    expect(basePrice).toHaveAccessibleName('Базовая цена 5 000 ₽');
  });

  it('не показывает базовую цену, если она совпадает с ценой за ночь', () => {
    render(
      <PriceBreakdown
        dailyPrices={[makeDay({ base_price: 5000, price_per_night: 5000 })]}
        roomsCount={1}
        subtotal={5000}
        totalPrice={5000}
      />,
    );

    const row = screen.getByRole('listitem');
    expect(row.querySelector('s')).toBeNull();
    expect(row.querySelector('.price-breakdown__base-price')).toBeNull();
  });

  it('при нескольких номерах показывает множитель и итог по дню', () => {
    render(
      <PriceBreakdown
        dailyPrices={[makeDay({ price_per_night: 4000 })]}
        roomsCount={2}
        subtotal={8000}
        totalPrice={8000}
      />,
    );

    const row = screen.getByRole('listitem');
    expect(within(row).getByText('× 2 номеров')).toBeInTheDocument();
    expect(within(row).getByText('4 000 ₽')).toBeInTheDocument();
    expect(within(row).getByText('8 000 ₽')).toBeInTheDocument();
    expect(screen.getByText('Проживание (1 ночь)')).toBeInTheDocument();
    expect(screen.getAllByText('8 000 ₽').length).toBeGreaterThanOrEqual(2);
  });

  it('показывает скидку по промокоду, базовую стоимость и сезонную надбавку', () => {
    render(
      <PriceBreakdown
        dailyPrices={[
          makeDay({ date: '2026-12-28', price_per_night: 5000 }),
          makeDay({ date: '2026-12-29', price_per_night: 6000 }),
        ]}
        roomsCount={1}
        subtotal={11000}
        baseSubtotal={10000}
        seasonalAdjustment={1000}
        discountAmount={500}
        promoCode="WINTER"
        totalPrice={10500}
      />,
    );

    expect(screen.getByText('Проживание (2 ночи)')).toBeInTheDocument();
    expect(screen.getByText('Базовая стоимость')).toBeInTheDocument();
    expect(screen.getByText('10 000 ₽')).toBeInTheDocument();
    expect(screen.getByText('Сезонная надбавка')).toBeInTheDocument();
    expect(screen.getByText('+1 000 ₽')).toBeInTheDocument();
    expect(screen.getByText('Скидка по промокоду WINTER')).toBeInTheDocument();
    expect(screen.getByText('\u2212500 ₽')).toBeInTheDocument();
    expect(screen.getByText('Итого')).toBeInTheDocument();
    expect(screen.getByText('10 500 ₽')).toBeInTheDocument();
  });

  it('показывает сезонную скидку и скидку без промокода', () => {
    render(
      <PriceBreakdown
        dailyPrices={[makeDay()]}
        roomsCount={1}
        subtotal={4000}
        seasonalAdjustment={-1000}
        discountAmount={500}
        promoCode={null}
        totalPrice={2500}
      />,
    );

    expect(screen.getByText('Сезонная скидка')).toBeInTheDocument();
    expect(screen.getByText('\u22121 000 ₽')).toBeInTheDocument();
    expect(screen.getByText('Скидка по промокоду')).toBeInTheDocument();
    expect(screen.getByText('\u2212500 ₽')).toBeInTheDocument();
    expect(screen.queryByText('Базовая стоимость')).not.toBeInTheDocument();
  });

  it('не показывает строки скидки и сезонной корректировки при нулевых значениях', () => {
    const { rerender } = render(
      <PriceBreakdown
        dailyPrices={[makeDay()]}
        roomsCount={1}
        subtotal={5000}
        totalPrice={5000}
        discountAmount={0}
        promoCode="EMPTY"
        seasonalAdjustment={0}
      />,
    );

    expect(screen.queryByText(/Скидка по промокоду/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Сезонн/)).not.toBeInTheDocument();

    rerender(
      <PriceBreakdown
        dailyPrices={[makeDay()]}
        roomsCount={1}
        subtotal={5000}
        totalPrice={5000}
      />,
    );
    expect(screen.queryByText(/Скидка по промокоду/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Сезонн/)).not.toBeInTheDocument();
  });

  it('при пустом списке дней скрывает список, но оставляет сводку', () => {
    render(
      <PriceBreakdown
        dailyPrices={[]}
        roomsCount={1}
        subtotal={0}
        totalPrice={0}
        discountAmount={200}
        promoCode="ZERO"
      />,
    );

    expect(screen.queryByRole('list')).not.toBeInTheDocument();
    expect(document.querySelector('.price-breakdown__days')).toBeNull();
    expect(screen.getByText('Стоимость по дням')).toBeInTheDocument();
    expect(screen.getByText('Проживание (0 ночей)')).toBeInTheDocument();
    expect(screen.getByText('Скидка по промокоду ZERO')).toBeInTheDocument();
    expect(screen.getByText('\u2212200 ₽')).toBeInTheDocument();
    expect(screen.getByText('Итого')).toBeInTheDocument();
    expect(screen.getAllByText(formatCurrency(0))).toHaveLength(2);
  });

  it('в compact-режиме скрывает заголовок, но сохраняет детали и применяет классы', () => {
    const { container } = render(
      <PriceBreakdown
        dailyPrices={[makeDay({ date: '2026-12-28', price_per_night: 5000 })]}
        roomsCount={1}
        subtotal={5000}
        totalPrice={5000}
        compact
        className="custom-class"
      />,
    );

    expect(screen.queryByText('Стоимость по дням')).not.toBeInTheDocument();
    expect(screen.getByRole('listitem')).toHaveTextContent('5 000 ₽');
    expect(screen.getByText('Проживание (1 ночь)')).toBeInTheDocument();
    expect(screen.getByText('Итого')).toBeInTheDocument();

    const root = container.querySelector('.price-breakdown');
    expect(root).toHaveClass('price-breakdown', 'price-breakdown--compact', 'custom-class');
    expect(
      screen.getByRole('region', { name: 'Детализация стоимости' }),
    ).toBeInTheDocument();
  });

  it('указывает год в датах, если дни относятся к разным годам', () => {
    render(
      <PriceBreakdown
        dailyPrices={[
          makeDay({ date: '2026-12-31', price_per_night: 5000 }),
          makeDay({ date: '2027-01-01', price_per_night: 7000 }),
        ]}
        roomsCount={1}
        subtotal={12000}
        totalPrice={12000}
      />,
    );

    const rows = screen.getAllByRole('listitem');
    expect(rows[0].querySelector('time')?.textContent).toBe(
      formatPriceDate('2026-12-31', true),
    );
    expect(rows[1].querySelector('time')?.textContent).toBe(
      formatPriceDate('2027-01-01', true),
    );
    expect(rows[0]).toHaveTextContent('2026');
    expect(rows[1]).toHaveTextContent('2027');
  });

  it('склоняет «ночь» для разных количеств дней', () => {
    const { rerender } = render(
      <PriceBreakdown
        dailyPrices={[makeDay()]}
        roomsCount={1}
        subtotal={5000}
        totalPrice={5000}
      />,
    );
    expect(screen.getByText('Проживание (1 ночь)')).toBeInTheDocument();

    rerender(
      <PriceBreakdown
        dailyPrices={[makeDay({ date: '2026-12-28' }), makeDay({ date: '2026-12-29' })]}
        roomsCount={1}
        subtotal={10000}
        totalPrice={10000}
      />,
    );
    expect(screen.getByText('Проживание (2 ночи)')).toBeInTheDocument();

    rerender(
      <PriceBreakdown
        dailyPrices={Array.from({ length: 5 }, (_, index) =>
          makeDay({ date: `2026-12-${String(28 + index).padStart(2, '0')}` }),
        )}
        roomsCount={1}
        subtotal={25000}
        totalPrice={25000}
      />,
    );
    expect(screen.getByText('Проживание (5 ночей)')).toBeInTheDocument();
  });
});
