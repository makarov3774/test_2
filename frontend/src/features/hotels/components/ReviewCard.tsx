import { formatDate } from '../../../lib/format';
import { cn, ratingLabel } from '../../../lib/utils';
import { RatingBadge } from '../../../components/ui/RatingBadge';
import type { Review } from '../../../types/api';

export interface ReviewCardProps {
  review: Review;
  className?: string;
}

export function ReviewCard({ review, className }: ReviewCardProps) {
  const initials = review.user.full_name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');

  return (
    <article className={cn('review-card', className)}>
      <header className="review-card__header">
        <div className="review-card__author">
          <span className="avatar" aria-hidden="true">
            {initials || 'Г'}
          </span>
          <div className="review-card__author-info">
            <strong className="review-card__name">{review.user.full_name}</strong>
            <time className="review-card__date" dateTime={review.created_at}>
              {formatDate(review.created_at)}
            </time>
          </div>
        </div>
        <RatingBadge rating={review.rating} showLabel={false} size="sm" />
      </header>
      <span className="review-card__label">{ratingLabel(review.rating)}</span>
      <p className="review-card__comment">{review.comment}</p>
    </article>
  );
}
