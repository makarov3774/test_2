import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom';
import { UserPlus } from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { useAuth } from '../context/AuthContext';
import { getSafeRedirectPath } from '../lib/utils';

export default function RegisterPage() {
  const { isAuthenticated } = useAuth();
  const [searchParams] = useSearchParams();
  const location = useLocation();

  if (isAuthenticated) {
    const state = location.state as { from?: { pathname?: string; search?: string } } | null;
    const fromState = state?.from?.pathname
      ? `${state.from.pathname}${state.from.search ?? ''}`
      : undefined;
    const next = searchParams.get('next') ?? fromState;
    return <Navigate to={getSafeRedirectPath(next)} replace />;
  }

  return (
    <div className="page container container--narrow">
      <section className="stub-card">
        <div className="stub-card__icon" aria-hidden="true">
          <UserPlus size={26} />
        </div>
        <Badge variant="primary" className="stub-card__eyebrow">
          Регистрация
        </Badge>
        <h1 className="stub-card__title">Регистрация в StayHub</h1>
        <p className="stub-card__text">
          Раздел реализуется: создание аккаунта гостя или владельца отеля с валидацией полей.
        </p>
        <div className="stub-card__actions">
          <Link to="/login" className="btn btn--primary">
            Войти
          </Link>
          <Link to="/" className="btn btn--secondary">
            На главную
          </Link>
        </div>
        <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
      </section>
    </div>
  );
}
