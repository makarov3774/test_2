import { forwardRef } from 'react';
import type { ReactNode, SelectHTMLAttributes } from 'react';
import { ChevronDown } from 'lucide-react';
import { cn } from '../../lib/utils';
import { useFieldContext } from './FieldContext';

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  error?: boolean;
  invalid?: boolean;
  /** Опция-плейсхолдер с пустым значением. */
  placeholder?: string;
  wrapperClassName?: string;
  children?: ReactNode;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  {
    error,
    invalid,
    className,
    wrapperClassName,
    id,
    required,
    placeholder,
    children,
    'aria-describedby': ariaDescribedBy,
    'aria-invalid': ariaInvalid,
    ...rest
  },
  ref,
) {
  const field = useFieldContext();
  const isInvalid = error ?? invalid ?? field.invalid;

  return (
    <div className={cn('select', wrapperClassName)}>
      <select
        ref={ref}
        id={id ?? field.id}
        required={required ?? field.required}
        className={cn('select__control', isInvalid && 'select__control--error', className)}
        {...rest}
        aria-invalid={ariaInvalid ?? (isInvalid || undefined)}
        aria-describedby={ariaDescribedBy ?? field.describedBy}
      >
        {placeholder && (
          <option value="" disabled>
            {placeholder}
          </option>
        )}
        {children}
      </select>
      <ChevronDown className="select__chevron" aria-hidden="true" />
    </div>
  );
});
