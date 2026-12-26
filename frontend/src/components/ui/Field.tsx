import { useId } from 'react';
import type { HTMLAttributes, ReactNode } from 'react';
import { cn } from '../../lib/utils';
import { FieldContext } from './FieldContext';

export interface FieldProps extends Omit<HTMLAttributes<HTMLDivElement>, 'children'> {
  label?: ReactNode;
  /** Текст ошибки; при наличии контрол получает aria-invalid и aria-describedby. */
  error?: string | null;
  hint?: ReactNode;
  /** id контрола. Если не передан — генерируется автоматически и передаётся в Input/Select/Textarea. */
  htmlFor?: string;
  required?: boolean;
  children: ReactNode;
  labelClassName?: string;
}

export function Field({
  label,
  error,
  hint,
  htmlFor,
  required = false,
  children,
  className,
  labelClassName,
  ...rest
}: FieldProps) {
  const autoId = useId();
  const controlId = htmlFor ?? `${autoId}-control`;
  const errorId = error ? `${controlId}-error` : undefined;
  const hintId = hint && !error ? `${controlId}-hint` : undefined;
  const describedBy = [errorId, hintId].filter(Boolean).join(' ') || undefined;

  return (
    <div className={cn('field', className)} {...rest}>
      {label && (
        <label className={cn('field__label', labelClassName)} htmlFor={controlId}>
          {label}
          {required && (
            <span className="field__required" aria-hidden="true">
              *
            </span>
          )}
        </label>
      )}
      <FieldContext.Provider
        value={{ id: controlId, describedBy, invalid: Boolean(error), required }}
      >
        {children}
      </FieldContext.Provider>
      {error && (
        <p className="field__error" id={errorId} role="alert">
          {error}
        </p>
      )}
      {hintId && (
        <p className="field__hint" id={hintId}>
          {hint}
        </p>
      )}
    </div>
  );
}
