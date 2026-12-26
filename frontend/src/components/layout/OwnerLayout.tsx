import type { ReactNode } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { Building2, CalendarCheck, LayoutDashboard, ShieldCheck, type LucideIcon } from 'lucide-react';
import { cn } from '../../lib/utils';

const OWNER_NAV: Array<{ to: string; label: string; icon: LucideIcon; end?: boolean }> = [
  { to: '/owner', label: 'Обзор', icon: LayoutDashboard, end: true },
  { to: '/owner/hotels', label: 'Мои отели', icon: Building2 },
  { to: '/owner/bookings', label: 'Бронирования', icon: CalendarCheck },
];

export interface OwnerLayoutProps {
  children?: ReactNode;
  title?: string;
}

export function OwnerLayout({ children, title = 'Кабинет владельца' }: OwnerLayoutProps) {
  return (
    <div className="owner-layout">
      <div className="owner-layout__header">
        <span className="owner-layout__eyebrow">
          <ShieldCheck size={14} aria-hidden="true" />
          Для владельцев отелей
        </span>
        <h1 className="owner-layout__title">{title}</h1>
      </div>

      <nav className="owner-layout__nav" aria-label="Разделы кабинета владельца">
        {OWNER_NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn('owner-layout__link', isActive && 'owner-layout__link--active')
            }
          >
            <Icon aria-hidden="true" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="owner-layout__content">{children ?? <Outlet />}</div>
    </div>
  );
}
