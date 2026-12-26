import { forwardRef } from 'react';
import type { TextareaHTMLAttributes } from 'react';
import { cn } from '../../lib/utils';
import { useFieldContext } from './FieldContext';

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  error?: boolean;
  invalid?: boolean;
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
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
    <textarea
      ref={ref}
      id={id ?? field.id}
      required={required ?? field.required}
      className={cn('textarea', isInvalid && 'textarea--error', className)}
      {...rest}
      aria-invalid={ariaInvalid ?? (isInvalid || undefined)}
      aria-describedby={ariaDescribedBy ?? field.describedBy}
    />
  );
});
