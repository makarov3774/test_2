import { cn } from '../../lib/utils';
import { formatCurrency } from '../../lib/format';

export interface PriceProps {
  value: number;
  /** Показывать «от» перед ценой. */
  from?: boolean;
  /** Показывать «за ночь» после цены. */
  perNight?: boolean;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

export function Price({ value, from = false, perNight = false, size = 'md', className }: PriceProps) {
  return (
    <span className={cn('price', size !== 'md' && `price--${size}`, className)}>
      {from && <span className="price__prefix">от</span>}
      <span className="price__value">{formatCurrency(value)}</span>
      {perNight && <span className="price__period">за ночь</span>}
    </span>
  );
}
