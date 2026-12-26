import { forwardRef } from 'react';
import type { ButtonHTMLAttributes } from 'react';
import { Loader2, type LucideIcon } from 'lucide-react';
import { cn } from '../../lib/utils';

export type IconButtonVariant = 'ghost' | 'secondary' | 'primary' | 'danger';
export type IconButtonSize = 'sm' | 'md' | 'lg';

export interface IconButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'aria-label'> {
  /** Обязательная доступная подпись для кнопки-иконки. */
  label: string;
  icon: LucideIcon;
  variant?: IconButtonVariant;
  size?: IconButtonSize;
  loading?: boolean;
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  {
    label,
    icon: Icon,
    variant = 'ghost',
    size = 'md',
    loading = false,
    type = 'button',
    className,
    disabled,
    ...rest
  },
  ref,
) {
  const iconSize = size === 'sm' ? 17 : size === 'lg' ? 22 : 19;
  return (
    <button
      ref={ref}
      type={type}
      className={cn(
        'icon-btn',
        variant !== 'ghost' && `icon-btn--${variant}`,
        size !== 'md' && `icon-btn--${size}`,
        className,
      )}
      aria-label={label}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? (
        <Loader2 size={iconSize} className="btn__icon--spin" aria-hidden="true" />
      ) : (
        <Icon size={iconSize} aria-hidden="true" />
      )}
    </button>
  );
});
