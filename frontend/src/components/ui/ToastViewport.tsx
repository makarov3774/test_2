import { createPortal } from 'react-dom';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';
import { cn } from '../../lib/utils';

export type ToastType = 'success' | 'error' | 'info';

export interface ToastItem {
  id: string;
  type: ToastType;
  message: string;
  title?: string;
}

export interface ToastViewportProps {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
  className?: string;
}

const ICONS = {
  success: CheckCircle2,
  error: AlertCircle,
  info: Info,
} as const;

const DEFAULT_TITLES: Record<ToastType, string> = {
  success: 'Готово',
  error: 'Ошибка',
  info: 'Уведомление',
};

export function ToastViewport({ toasts, onDismiss, className }: ToastViewportProps) {
  if (typeof document === 'undefined') {
    return null;
  }

  return createPortal(
    <div
      className={cn('toast-viewport', className)}
      aria-live="polite"
      aria-relevant="additions"
    >
      {toasts.map((toast) => {
        const Icon = ICONS[toast.type];
        return (
          <div
            key={toast.id}
            className={cn('toast', `toast--${toast.type}`)}
            role={toast.type === 'error' ? 'alert' : 'status'}
          >
            <Icon className="toast__icon" aria-hidden="true" />
            <div className="toast__content">
              <div className="toast__title">{toast.title ?? DEFAULT_TITLES[toast.type]}</div>
              <div className="toast__message">{toast.message}</div>
            </div>
            <button
              type="button"
              className="toast__close"
              aria-label="Закрыть уведомление"
              onClick={() => onDismiss(toast.id)}
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </div>,
    document.body,
  );
}
