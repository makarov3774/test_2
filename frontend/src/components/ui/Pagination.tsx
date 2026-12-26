import { ChevronLeft, ChevronRight } from 'lucide-react';
import { clamp, cn } from '../../lib/utils';

export interface PaginationProps {
  page: number;
  pages: number;
  onChange: (page: number) => void;
  className?: string;
}

type PageItem = number | 'ellipsis-start' | 'ellipsis-end';

function getPageItems(page: number, pages: number): PageItem[] {
  if (pages <= 7) {
    return Array.from({ length: pages }, (_, index) => index + 1);
  }
  if (page <= 3) {
    return [1, 2, 3, 4, 'ellipsis-end', pages];
  }
  if (page >= pages - 2) {
    return [1, 'ellipsis-start', pages - 3, pages - 2, pages - 1, pages];
  }
  return [1, 'ellipsis-start', page - 1, page, page + 1, 'ellipsis-end', pages];
}

export function Pagination({ page, pages, onChange, className }: PaginationProps) {
  if (!Number.isFinite(pages) || pages <= 1) {
    return null;
  }

  const current = clamp(Math.trunc(page) || 1, 1, pages);
  const items = getPageItems(current, pages);

  const goTo = (next: number) => {
    const target = clamp(next, 1, pages);
    if (target !== current) {
      onChange(target);
    }
  };

  return (
    <nav className={cn('pagination', className)} aria-label="Пагинация">
      <button
        type="button"
        className="pagination__btn pagination__btn--nav"
        onClick={() => goTo(current - 1)}
        disabled={current <= 1}
        aria-label="Предыдущая страница"
      >
        <ChevronLeft size={18} aria-hidden="true" />
        <span className="pagination__nav-label">Назад</span>
      </button>

      {items.map((item) =>
        typeof item === 'number' ? (
          <button
            key={item}
            type="button"
            className={cn(
              'pagination__btn',
              item === current && 'pagination__btn--active',
            )}
            onClick={() => goTo(item)}
            aria-label={`Страница ${item}`}
            aria-current={item === current ? 'page' : undefined}
          >
            {item}
          </button>
        ) : (
          <span key={item} className="pagination__ellipsis" aria-hidden="true">
            …
          </span>
        ),
      )}

      <button
        type="button"
        className="pagination__btn pagination__btn--nav"
        onClick={() => goTo(current + 1)}
        disabled={current >= pages}
        aria-label="Следующая страница"
      >
        <span className="pagination__nav-label">Вперёд</span>
        <ChevronRight size={18} aria-hidden="true" />
      </button>
    </nav>
  );
}
