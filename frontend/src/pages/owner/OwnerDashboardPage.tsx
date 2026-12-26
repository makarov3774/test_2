import { LayoutDashboard } from 'lucide-react';
import { OwnerLayout } from '../../components/layout/OwnerLayout';
import { Badge } from '../../components/ui/Badge';

export default function OwnerDashboardPage() {
  return (
    <div className="page container">
      <OwnerLayout title="Кабинет владельца">
        <section className="stub-card">
          <div className="stub-card__icon" aria-hidden="true">
            <LayoutDashboard size={26} />
          </div>
          <Badge variant="primary" className="stub-card__eyebrow">
            Обзор
          </Badge>
          <h2 className="stub-card__title">Дашборд владельца</h2>
          <p className="stub-card__text">
            Раздел реализуется: выручка, бронирования, загрузка, средний рейтинг, графики и топ
            номеров за выбранный период.
          </p>
          <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
        </section>
      </OwnerLayout>
    </div>
  );
}
