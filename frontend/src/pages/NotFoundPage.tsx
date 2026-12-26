import { Link } from 'react-router-dom';
import { Home } from 'lucide-react';

export default function NotFoundPage() {
  return (
    <div className="page container container--narrow">
      <div className="not-found">
        <div className="not-found__code" aria-hidden="true">
          404
        </div>
        <h1 className="not-found__title">Страница не найдена</h1>
        <p className="not-found__text">
          Возможно, она была удалена или вы ввели неверный адрес.
        </p>
        <div className="not-found__actions">
          <Link to="/" className="btn btn--primary">
            <Home className="btn__icon" aria-hidden="true" />
            На главную
          </Link>
        </div>
      </div>
    </div>
  );
}
