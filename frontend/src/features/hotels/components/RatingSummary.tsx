import { formatRating } from '../../../lib/format';
import { cn, pluralize, ratingLabel } from '../../../lib/utils';

export interface RatingSummaryProps {
  rating: number;
  reviewsCount: number;
  className?: string;
}

export function RatingSummary({ rating, reviewsCount, className }: RatingSummaryProps) {
  const hasReviews = reviewsCount > 0 && rating > 0;
  const label = hasReviews ? ratingLabel(rating) : 'Нет отзывов';

  return (
    <div className={cn('rating-summary', className)}>
      <div className="rating-summary__score" aria-label={`Рейтинг ${formatRating(rating)} из 10`}>
        {formatRating(rating)}
      </div>
      <div className="rating-summary__meta">
        <strong className="rating-summary__label">{label}</strong>
        <span className="rating-summary__count">
          {reviewsCount} {pluralize(reviewsCount, ['отзыв', 'отзыва', 'отзывов'])}
        </span>
      </div>
    </div>
  );
}
