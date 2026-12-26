import { CalendarCheck } from 'lucide-react';
import { OwnerLayout } from '../../components/layout/OwnerLayout';
import { Badge } from '../../components/ui/Badge';

export default function OwnerBookingsPage() {
  return (
    <div className="page container">
      <OwnerLayout title="Бронирования">
        <section className="stub-card">
          <div className="stub-card__icon" aria-hidden="true">
            <CalendarCheck size={26} />
          </div>
          <Badge variant="primary" className="stub-card__eyebrow">
            Бронирования
          </Badge>
          <h2 className="stub-card__title">Бронирования отелей</h2>
          <p className="stub-card__text">
            Раздел реализуется: список бронирований с фильтрами по отелю и статусу, данными гостя и
            отменой брони.
          </p>
          <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
        </section>
      </OwnerLayout>
    </div>
  );
}
