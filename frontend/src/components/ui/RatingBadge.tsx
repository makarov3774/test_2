import { cn, pluralize, ratingLabel } from '../../lib/utils';
import { formatRating } from '../../lib/format';

export interface RatingBadgeProps {
  /** Рейтинг 0..10. */
  rating: number;
  showLabel?: boolean;
  reviewsCount?: number;
  size?: 'sm' | 'md';
  className?: string;
}

function ratingLevel(rating: number): 'excellent' | 'good' | 'average' | 'poor' {
  if (rating >= 9) {
    return 'excellent';
  }
  if (rating >= 8) {
    return 'good';
  }
  if (rating >= 7) {
    return 'average';
  }
  return 'poor';
}

export function RatingBadge({
  rating,
  showLabel = true,
  reviewsCount,
  size = 'md',
  className,
}: RatingBadgeProps) {
  const safeRating = Number.isFinite(rating) ? rating : 0;
  const level = ratingLevel(safeRating);
  const label = safeRating <= 0 ? 'Нет отзывов' : ratingLabel(safeRating);

  return (
    <span
      className={cn('rating-badge', `rating-badge--${level}`, size === 'sm' && 'rating-badge--sm', className)}
      title={`Рейтинг ${formatRating(safeRating)} из 10 — ${label}`}
    >
      <span className="rating-badge__score">{formatRating(safeRating)}</span>
      {showLabel && <span className="rating-badge__label">{label}</span>}
      {reviewsCount !== undefined && (
        <span className="rating-badge__reviews">
          {reviewsCount} {pluralize(reviewsCount, ['отзыв', 'отзыва', 'отзывов'])}
        </span>
      )}
    </span>
  );
}
