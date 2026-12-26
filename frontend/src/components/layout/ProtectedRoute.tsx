import { useEffect, useRef, type ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { Spinner } from '../ui/Spinner';

export interface ProtectedRouteProps {
  children?: ReactNode;
  /** Доступ только для пользователей с ролью owner. */
  ownerOnly?: boolean;
}

export function ProtectedRoute({ children, ownerOnly = false }: ProtectedRouteProps) {
  const { user, token, isLoading, isAuthenticated, isOwner } = useAuth();
  const toast = useToast();
  const location = useLocation();
  const forbiddenNotifiedRef = useRef(false);

  const isForbidden = !isLoading && Boolean(token && user) && ownerOnly && !isOwner;

  useEffect(() => {
    if (isForbidden && !forbiddenNotifiedRef.current) {
      forbiddenNotifiedRef.current = true;
      toast.error('Доступ только для владельцев отелей');
    }
  }, [isForbidden, toast]);

  if (isLoading) {
    return (
      <div className="route-loading" role="status" aria-live="polite">
        <Spinner size="lg" />
        <span>Проверяем авторизацию…</span>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    const nextPath = `${location.pathname}${location.search}${location.hash}`;
    return (
      <Navigate
        to={`/login?next=${encodeURIComponent(nextPath)}`}
        state={{ from: location }}
        replace
      />
    );
  }

  if (ownerOnly && !isOwner) {
    return <Navigate to="/" replace />;
  }

  return children ? <>{children}</> : <Outlet />;
}

export interface OwnerRouteProps {
  children?: ReactNode;
}

/** Синоним ProtectedRoute с ownerOnly для удобства. */
export function OwnerRoute({ children }: OwnerRouteProps) {
  return <ProtectedRoute ownerOnly>{children}</ProtectedRoute>;
}
