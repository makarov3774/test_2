import type { HTMLAttributes } from 'react';
import { cn } from '../../lib/utils';

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  /** Подъём карточки при наведении. */
  hoverable?: boolean;
  /** Без внутренних отступов (например, для карточки с фото). */
  flush?: boolean;
  interactive?: boolean;
}

export function Card({
  hoverable = false,
  flush = false,
  interactive = false,
  className,
  children,
  ...rest
}: CardProps) {
  return (
    <div
      className={cn(
        'card',
        hoverable && 'card--hover',
        flush && 'card--flush',
        interactive && 'card--interactive',
        className,
      )}
      {...rest}
    >
      {children}
    </div>
  );
}
