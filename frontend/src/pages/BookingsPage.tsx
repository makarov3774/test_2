import { CalendarDays } from 'lucide-react';
import { AccountNav } from '../components/layout/AccountNav';
import { Badge } from '../components/ui/Badge';

export default function BookingsPage() {
  return (
    <div className="page container">
      <AccountNav />
      <section className="stub-card">
        <div className="stub-card__icon" aria-hidden="true">
          <CalendarDays size={26} />
        </div>
        <Badge variant="primary" className="stub-card__eyebrow">
          Кабинет
        </Badge>
        <h1 className="stub-card__title">Мои бронирования</h1>
        <p className="stub-card__text">
          Раздел реализуется: список бронирований, фильтры по статусу, отмена брони и отзывы.
        </p>
        <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
      </section>
    </div>
  );
}
