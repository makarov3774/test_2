import { Building2 } from 'lucide-react';
import { OwnerLayout } from '../../components/layout/OwnerLayout';
import { Badge } from '../../components/ui/Badge';

export default function OwnerHotelsPage() {
  return (
    <div className="page container">
      <OwnerLayout title="Мои отели">
        <section className="stub-card">
          <div className="stub-card__icon" aria-hidden="true">
            <Building2 size={26} />
          </div>
          <Badge variant="primary" className="stub-card__eyebrow">
            Отели
          </Badge>
          <h2 className="stub-card__title">Управление отелями</h2>
          <p className="stub-card__text">
            Раздел реализуется: список отелей владельца, добавление, редактирование и удаление
            отелей.
          </p>
          <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
        </section>
      </OwnerLayout>
    </div>
  );
}
