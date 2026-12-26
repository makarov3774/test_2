import { Star } from 'lucide-react';
import { clamp, cn, pluralize } from '../../lib/utils';

export interface StarsProps {
  /** Звёздность отеля 0..5. */
  rating: number;
  size?: number;
  className?: string;
}

export function Stars({ rating, size = 16, className }: StarsProps) {
  const value = Math.round(clamp(rating, 0, 5));
  const label = `${value} ${pluralize(value, ['звезда', 'звезды', 'звёзд'])}`;

  return (
    <span className={cn('stars', className)} role="img" aria-label={label}>
      {Array.from({ length: 5 }, (_, index) => {
        const filled = index < value;
        return (
          <Star
            key={index}
            size={size}
            className={filled ? 'stars__star' : 'stars__star stars__star--empty'}
            fill={filled ? 'currentColor' : 'none'}
            strokeWidth={filled ? 1.5 : 1.8}
            aria-hidden="true"
          />
        );
      })}
    </span>
  );
}
