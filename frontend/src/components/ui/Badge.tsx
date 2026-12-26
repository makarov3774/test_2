import type { HTMLAttributes, ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';
import { cn } from '../../lib/utils';

export type BadgeVariant =
  | 'neutral'
  | 'success'
  | 'danger'
  | 'warning'
  | 'primary'
  | 'accent'
  | 'rating';

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  size?: 'sm' | 'md' | 'lg';
  icon?: LucideIcon;
  children?: ReactNode;
}

export function Badge({
  variant = 'neutral',
  size = 'md',
  icon: Icon,
  className,
  children,
  ...rest
}: BadgeProps) {
  return (
    <span
      className={cn('badge', `badge--${variant}`, size === 'lg' && 'badge--lg', className)}
      {...rest}
    >
      {Icon && <Icon className="badge__icon" aria-hidden="true" />}
      {children}
    </span>
  );
}
