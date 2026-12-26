import type { HTMLAttributes, ReactNode } from 'react';
import { AlertCircle, CheckCircle2, Info, TriangleAlert, type LucideIcon } from 'lucide-react';
import { cn } from '../../lib/utils';

export type AlertVariant = 'error' | 'success' | 'info' | 'warning';

export interface AlertProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  variant?: AlertVariant;
  title?: ReactNode;
  icon?: LucideIcon;
  children?: ReactNode;
}

const DEFAULT_ICONS: Record<AlertVariant, LucideIcon> = {
  error: AlertCircle,
  success: CheckCircle2,
  info: Info,
  warning: TriangleAlert,
};

export function Alert({
  variant = 'info',
  title,
  icon,
  className,
  children,
  ...rest
}: AlertProps) {
  const Icon = icon ?? DEFAULT_ICONS[variant];
  return (
    <div
      className={cn('alert', `alert--${variant}`, className)}
      role={variant === 'error' || variant === 'warning' ? 'alert' : 'status'}
      {...rest}
    >
      <Icon className="alert__icon" aria-hidden="true" />
      <div className="alert__content">
        {title && <div className="alert__title">{title}</div>}
        {children}
      </div>
    </div>
  );
}
