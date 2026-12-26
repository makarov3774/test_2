import { Link } from 'react-router-dom';
import { Heart, Search } from 'lucide-react';
import { AccountNav } from '../components/layout/AccountNav';
import { Badge } from '../components/ui/Badge';
import { EmptyState } from '../components/ui/EmptyState';

export default function FavoritesPage() {
  return (
    <div className="page container">
      <AccountNav />
      <section className="stub-card">
        <div className="stub-card__icon" aria-hidden="true">
          <Heart size={26} />
        </div>
        <Badge variant="primary" className="stub-card__eyebrow">
          Избранное
        </Badge>
        <h1 className="stub-card__title">Избранные отели</h1>
        <p className="stub-card__text">
          Раздел реализуется: список отелей, которые вы сохранили, с возможностью сравнить их и
          забронировать позже.
        </p>
        <EmptyState
          icon={Heart}
          title="В избранном пока пусто"
          description="Добавляйте отели, которые хотите сравнить или забронировать позже."
          action={
            <Link to="/search" className="btn btn--primary">
              <Search className="btn__icon" aria-hidden="true" />
              Перейти к поиску
            </Link>
          }
          style={{ padding: '24px 0 0' }}
        />
        <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
      </section>
    </div>
  );
}
