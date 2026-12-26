import type { ReactNode } from 'react';
import { Link, NavLink } from 'react-router-dom';
import {
  Building2,
  CalendarCheck,
  ExternalLink,
  LayoutDashboard,
  Moon,
  ShieldCheck,
  Sun,
  type LucideIcon,
} from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';
import { cn } from '../../lib/utils';
import './owner.css';

interface OwnerNavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

const OWNER_NAV: OwnerNavItem[] = [
  { to: '/owner', label: 'Обзор', icon: LayoutDashboard, end: true },
  { to: '/owner/hotels', label: 'Мои отели', icon: Building2 },
  { to: '/owner/bookings', label: 'Бронирования', icon: CalendarCheck },
];

export interface OwnerShellProps {
  children: ReactNode;
}

function linkClassName({ isActive }: { isActive: boolean }) {
  return cn('owner-shell__link', isActive && 'owner-shell__link--active');
}

export function OwnerShell({ children }: OwnerShellProps) {
  const { theme, toggleTheme } = useTheme();
  const themeLabel = theme === 'dark' ? 'Включить светлую тему' : 'Включить тёмную тему';

  return (
    <div className="owner-shell">
      <aside className="owner-shell__sidebar">
        <div className="owner-shell__brand">
          <span className="owner-shell__brand-mark" aria-hidden="true">
            <ShieldCheck size={22} />
          </span>
          <div className="owner-shell__brand-text">
            <span className="owner-shell__brand-name">StayHub</span>
            <span className="owner-shell__brand-subtitle">Панель владельца</span>
          </div>
        </div>

        <nav className="owner-shell__nav" aria-label="Навигация панели владельца">
          {OWNER_NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={linkClassName}>
              <Icon aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="owner-shell__sidebar-footer">
          <button
            type="button"
            className="owner-shell__sidebar-action"
            onClick={toggleTheme}
            aria-label={themeLabel}
          >
            {theme === 'dark' ? <Sun size={18} aria-hidden="true" /> : <Moon size={18} aria-hidden="true" />}
            <span>{theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}</span>
          </button>
          <Link to="/" className="owner-shell__sidebar-action">
            <ExternalLink size={18} aria-hidden="true" />
            <span>На сайт</span>
          </Link>
        </div>
      </aside>

      <div className="owner-shell__main">
        <header className="owner-shell__mobile-header">
          <div className="owner-shell__mobile-brand">
            <span className="owner-shell__brand-mark" aria-hidden="true">
              <ShieldCheck size={18} />
            </span>
            <div className="owner-shell__brand-text">
              <span className="owner-shell__brand-name">StayHub</span>
              <span className="owner-shell__brand-subtitle">Панель владельца</span>
            </div>
            <button
              type="button"
              className="owner-shell__icon-btn"
              onClick={toggleTheme}
              aria-label={themeLabel}
            >
              {theme === 'dark' ? <Sun size={18} aria-hidden="true" /> : <Moon size={18} aria-hidden="true" />}
            </button>
          </div>
          <nav className="owner-shell__mobile-nav" aria-label="Навигация панели владельца">
            {OWNER_NAV.map(({ to, label, icon: Icon, end }) => (
              <NavLink key={to} to={to} end={end} className={linkClassName}>
                <Icon aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
            <Link to="/" className="owner-shell__link">
              <ExternalLink aria-hidden="true" />
              <span>На сайт</span>
            </Link>
          </nav>
        </header>

        <div className="owner-shell__content">{children}</div>
      </div>
    </div>
  );
}
