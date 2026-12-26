import { Skeleton } from '../../../components/ui/Skeleton';
import { cn } from '../../../lib/utils';

export interface HotelCardSkeletonProps {
  variant?: 'grid' | 'row';
  className?: string;
}

export function HotelCardSkeleton({ variant = 'grid', className }: HotelCardSkeletonProps) {
  return (
    <div
      className={cn(
        'hotel-card',
        variant === 'row' ? 'hotel-card--row' : 'hotel-card--grid',
        'hotel-card--skeleton',
        className,
      )}
      aria-hidden="true"
    >
      <div className="hotel-card__link hotel-card__link--skeleton">
        <Skeleton className="hotel-card__skeleton-photo" />
        <div className="hotel-card__body">
          <Skeleton width="55%" height={14} />
          <Skeleton width="80%" height={22} />
          <Skeleton width="45%" height={14} />
          <div className="hotel-card__skeleton-chips">
            <Skeleton width={92} height={26} />
            <Skeleton width={82} height={26} />
            <Skeleton width={104} height={26} />
          </div>
          <div className="hotel-card__skeleton-footer">
            <Skeleton width={120} height={26} />
            <Skeleton width={120} height={40} />
          </div>
        </div>
      </div>
    </div>
  );
}
