import { useParams } from 'react-router-dom';
import { Pencil } from 'lucide-react';
import { OwnerLayout } from '../../components/layout/OwnerLayout';
import { Badge } from '../../components/ui/Badge';

export default function OwnerHotelEditPage() {
  const { id } = useParams<{ id: string }>();

  return (
    <div className="page container">
      <OwnerLayout title="Редактировать отель">
        <section className="stub-card">
          <div className="stub-card__icon" aria-hidden="true">
            <Pencil size={26} />
          </div>
          <Badge variant="primary" className="stub-card__eyebrow">
            Отель{id ? ` №${id}` : ''}
          </Badge>
          <h2 className="stub-card__title">Редактирование отеля</h2>
          <p className="stub-card__text">
            Раздел реализуется: основные поля отеля, фото, удобства, категории номеров и блокировки
            дат.
          </p>
          <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
        </section>
      </OwnerLayout>
    </div>
  );
}
