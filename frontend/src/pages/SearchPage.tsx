import { Link } from 'react-router-dom';
import { Search } from 'lucide-react';
import { Badge } from '../components/ui/Badge';

export default function SearchPage() {
  return (
    <div className="page container">
      <section className="stub-card">
        <div className="stub-card__icon" aria-hidden="true">
          <Search size={26} />
        </div>
        <Badge variant="primary" className="stub-card__eyebrow">
          Поиск
        </Badge>
        <h1 className="stub-card__title">Поиск отелей</h1>
        <p className="stub-card__text">
          Раздел реализуется: фильтры по городу, датам, цене, рейтингу и удобствам, сортировка,
          список отелей и пагинация.
        </p>
        <div className="stub-card__actions">
          <Link to="/" className="btn btn--secondary">
            На главную
          </Link>
        </div>
        <p className="stub-card__note">Страница-заглушка frontend-фундамента StayHub.</p>
      </section>
    </div>
  );
}
