import type { ReactNode } from 'react';
import { cn } from '../../../lib/utils';
import { HotelCardSkeleton } from './HotelCardSkeleton';

export interface HotelGridProps {
  children: ReactNode;
  className?: string;
}

export function HotelGrid({ children, className }: HotelGridProps) {
  return <div className={cn('hotel-grid', className)}>{children}</div>;
}

export function HotelGridSkeleton({
  count = 6,
  variant = 'grid',
}: {
  count?: number;
  variant?: 'grid' | 'row';
}) {
  return (
    <div className={cn(variant === 'row' ? 'hotel-list' : 'hotel-grid')}>
      {Array.from({ length: count }, (_, index) => (
        <HotelCardSkeleton key={index} variant={variant} />
      ))}
    </div>
  );
}
