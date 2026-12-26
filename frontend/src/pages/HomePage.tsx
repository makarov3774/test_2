import { Link } from 'react-router-dom';
import { Search, Sparkles } from 'lucide-react';
import { Badge } from '../components/ui/Badge';

export default function HomePage() {
  return (
    <div className="page container">
      <section className="stub-card">
        <div className="stub-card__icon" aria-hidden="true">
          <Search size={26} />
        </div>
        <Badge variant="primary" className="stub-card__eyebrow">
          Главная
        </Badge>
        <h1 className="stub-card__title">Найдите идеальный отель для поездки</h1>
        <p className="stub-card__text">
          Раздел реализуется: здесь появятся форма поиска, популярные направления, подборка отелей
          и преимущества StayHub.
        </p>
        <div className="stub-card__actions">
          <Link to="/search" className="btn btn--primary">
            <Search className="btn__icon" aria-hidden="true" />
            Перейти к поиску
          </Link>
          <Link to="/register" className="btn btn--secondary">
            <Sparkles className="btn__icon" aria-hidden="true" />
            Стать владельцем
          </Link>
        </div>
        <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
      </section>
    </div>
  );
}
