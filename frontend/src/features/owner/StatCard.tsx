import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { cn, clamp } from '../../lib/utils';

export interface StatCardProps {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon: LucideIcon;
  accent?: 'primary' | 'success' | 'warning' | 'danger' | 'rating';
  progress?: number;
  className?: string;
}

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  accent = 'primary',
  progress,
  className,
}: StatCardProps) {
  const safeProgress =
    progress === undefined || !Number.isFinite(progress) ? undefined : clamp(progress, 0, 100);

  return (
    <Card className={cn('owner-stat', `owner-stat--${accent}`, className)}>
      <div className="owner-stat__top">
        <span className="owner-stat__label">{label}</span>
        <span className="owner-stat__icon" aria-hidden="true">
          <Icon size={18} />
        </span>
      </div>
      <div className="owner-stat__value">{value}</div>
      {safeProgress !== undefined && (
        <div
          className="owner-progress"
          role="progressbar"
          aria-label={label}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(safeProgress)}
        >
          <span className="owner-progress__bar" style={{ width: `${safeProgress}%` }} />
        </div>
      )}
      {hint && <div className="owner-stat__hint">{hint}</div>}
    </Card>
  );
}
