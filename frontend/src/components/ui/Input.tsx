import { forwardRef } from 'react';
import type { InputHTMLAttributes } from 'react';
import { cn } from '../../lib/utils';
import { useFieldContext } from './FieldContext';

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  error?: boolean;
  invalid?: boolean;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  {
    error,
    invalid,
    className,
    id,
    required,
    'aria-describedby': ariaDescribedBy,
    'aria-invalid': ariaInvalid,
    ...rest
  },
  ref,
) {
  const field = useFieldContext();
  const isInvalid = error ?? invalid ?? field.invalid;

  return (
    <input
      ref={ref}
      id={id ?? field.id}
      required={required ?? field.required}
      className={cn('input', isInvalid && 'input--error', className)}
      {...rest}
      aria-invalid={ariaInvalid ?? (isInvalid || undefined)}
      aria-describedby={ariaDescribedBy ?? field.describedBy}
    />
  );
});
