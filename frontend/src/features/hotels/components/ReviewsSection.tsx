import { useInfiniteQuery } from '@tanstack/react-query';
import { MessageSquare } from 'lucide-react';
import { getErrorMessage } from '../../../api/client';
import { Button } from '../../../components/ui/Button';
import { EmptyState } from '../../../components/ui/EmptyState';
import { ErrorState } from '../../../components/ui/ErrorState';
import { Skeleton } from '../../../components/ui/Skeleton';
import { pluralize } from '../../../lib/utils';
import { getHotelReviews } from '../api';
import { ReviewCard } from './ReviewCard';

export interface ReviewsSectionProps {
  hotelId: number;
  className?: string;
}

export function ReviewsSection({ hotelId, className }: ReviewsSectionProps) {
  const query = useInfiniteQuery({
    queryKey: ['reviews', hotelId],
    initialPageParam: 1,
    queryFn: ({ pageParam }) => getHotelReviews(hotelId, pageParam, 5),
    getNextPageParam: (lastPage) =>
      lastPage.page < lastPage.pages ? lastPage.page + 1 : undefined,
  });

  const reviews = query.data?.pages.flatMap((page) => page.items) ?? [];
  const total = query.data?.pages[0]?.total ?? 0;

  return (
    <section id="reviews" className={className ?? 'hotel-section'} aria-labelledby="reviews-title">
      <div className="hotel-section__header">
        <h2 id="reviews-title" className="hotel-section__title">
          Отзывы гостей
        </h2>
        {query.data && total > 0 && (
          <span className="hotel-section__meta">
            {total} {pluralize(total, ['отзыв', 'отзыва', 'отзывов'])}
          </span>
        )}
      </div>

      {query.isLoading && (
        <div className="reviews-list" aria-hidden="true">
          {Array.from({ length: 2 }, (_, index) => (
            <div key={index} className="review-card review-card--skeleton">
              <div className="review-card__header">
                <Skeleton width={44} height={44} circle />
                <Skeleton width={140} height={16} />
                <Skeleton width={48} height={24} />
              </div>
              <Skeleton width="94%" height={14} />
              <Skeleton width="75%" height={14} />
            </div>
          ))}
        </div>
      )}

      {query.isError && reviews.length === 0 && (
        <ErrorState
          title="Не удалось загрузить отзывы"
          message={getErrorMessage(query.error)}
          onRetry={() => query.refetch()}
        />
      )}

      {!query.isLoading && !query.isError && reviews.length === 0 && (
        <EmptyState
          icon={MessageSquare}
          title="Отзывов пока нет"
          description="Станьте первым, кто поделится впечатлениями."
        />
      )}

      {reviews.length > 0 && (
        <>
          <div className="reviews-list">
            {reviews.map((review) => (
              <ReviewCard key={review.id} review={review} />
            ))}
          </div>

          {query.isFetchNextPageError && (
            <p className="reviews-list__error" role="alert">
              {getErrorMessage(query.error)}
            </p>
          )}

          {query.hasNextPage && (
            <div className="reviews-section__more">
              <Button
                variant="secondary"
                onClick={() => query.fetchNextPage()}
                loading={query.isFetchingNextPage}
              >
                Показать ещё
              </Button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
