import { UserRound } from 'lucide-react';
import { AccountNav } from '../components/layout/AccountNav';
import { Badge } from '../components/ui/Badge';

export default function AccountPage() {
  return (
    <div className="page container">
      <AccountNav />
      <section className="stub-card">
        <div className="stub-card__icon" aria-hidden="true">
          <UserRound size={26} />
        </div>
        <Badge variant="primary" className="stub-card__eyebrow">
          Кабинет
        </Badge>
        <h1 className="stub-card__title">Профиль</h1>
        <p className="stub-card__text">
          Раздел реализуется: личные данные, редактирование имени и телефона, сохранение изменений.
        </p>
        <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
      </section>
    </div>
  );
}
