import type { HTMLAttributes } from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { cn } from '../../lib/utils';
import { Button } from './Button';

export interface ErrorStateProps extends HTMLAttributes<HTMLDivElement> {
  title?: string;
  message?: string;
  onRetry?: () => void;
  retryLabel?: string;
}

export function ErrorState({
  title = 'Не удалось загрузить данные',
  message = 'Не удалось связаться с сервером. Проверьте подключение и попробуйте ещё раз.',
  onRetry,
  retryLabel = 'Повторить',
  className,
  ...rest
}: ErrorStateProps) {
  return (
    <div className={cn('empty-state', 'error-state', className)} role="alert" {...rest}>
      <div className="empty-state__icon" aria-hidden="true">
        <AlertCircle size={30} />
      </div>
      <h3 className="empty-state__title">{title}</h3>
      <p className="empty-state__description">{message}</p>
      {onRetry && (
        <div className="empty-state__actions">
          <Button variant="secondary" icon={RefreshCw} onClick={onRetry}>
            {retryLabel}
          </Button>
        </div>
      )}
    </div>
  );
}
