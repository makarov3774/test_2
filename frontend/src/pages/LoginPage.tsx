import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom';
import { LogIn } from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { useAuth } from '../context/AuthContext';
import { getSafeRedirectPath } from '../lib/utils';

export default function LoginPage() {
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
          <LogIn size={26} />
        </div>
        <Badge variant="primary" className="stub-card__eyebrow">
          Вход
        </Badge>
        <h1 className="stub-card__title">Вход в StayHub</h1>
        <p className="stub-card__text">
          Раздел реализуется: форма входа по email и паролю с валидацией и обработкой ошибок API.
        </p>
        <div className="stub-card__actions">
          <Link to="/register" className="btn btn--primary">
            Зарегистрироваться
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
