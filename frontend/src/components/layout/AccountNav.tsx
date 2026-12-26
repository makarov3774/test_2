import { NavLink } from 'react-router-dom';
import { CalendarDays, Heart, UserRound } from 'lucide-react';
import { cn } from '../../lib/utils';

const NAV_ITEMS = [
  { to: '/account', label: 'Профиль', icon: UserRound, end: true },
  { to: '/account/bookings', label: 'Мои бронирования', icon: CalendarDays, end: false },
  { to: '/favorites', label: 'Избранное', icon: Heart, end: true },
] as const;

export function AccountNav({ className }: { className?: string }) {
  return (
    <nav className={cn('account-nav', className)} aria-label="Разделы личного кабинета">
      {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) =>
            cn('account-nav__link', isActive && 'account-nav__link--active')
          }
        >
          <Icon aria-hidden="true" />
          <span>{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
