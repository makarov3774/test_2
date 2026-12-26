import { Link, useParams } from 'react-router-dom';
import { Building2 } from 'lucide-react';
import { Badge } from '../components/ui/Badge';

export default function HotelPage() {
  const { id } = useParams<{ id: string }>();

  return (
    <div className="page container">
      <section className="stub-card">
        <div className="stub-card__icon" aria-hidden="true">
          <Building2 size={26} />
        </div>
        <Badge variant="primary" className="stub-card__eyebrow">
          Отель{id ? ` №${id}` : ''}
        </Badge>
        <h1 className="stub-card__title">Карточка отеля</h1>
        <p className="stub-card__text">
          Раздел реализуется: галерея, описание, удобства, категории номеров, выбор дат, форма
          бронирования и отзывы гостей.
        </p>
        <div className="stub-card__actions">
          <Link to="/search" className="btn btn--secondary">
            К поиску отелей
          </Link>
        </div>
        <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
      </section>
    </div>
  );
}
