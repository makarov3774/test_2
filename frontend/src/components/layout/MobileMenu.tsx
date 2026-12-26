import { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { Link, NavLink, useLocation } from 'react-router-dom';
import {
  CalendarDays,
  Heart,
  Home,
  LayoutDashboard,
  LogOut,
  Search,
  UserRound,
  X,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { cn, getInitials } from '../../lib/utils';
import { Button } from '../ui/Button';
import { IconButton } from '../ui/IconButton';

export interface MobileMenuProps {
  open: boolean;
  onClose: () => void;
  onLogout: () => void;
}

const linkClass = ({ isActive }: { isActive: boolean }) =>
  cn('drawer__link', isActive && 'drawer__link--active');

export function MobileMenu({ open, onClose, onLogout }: MobileMenuProps) {
  const { user, isAuthenticated, isOwner } = useAuth();
  const location = useLocation();
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) {
      return;
    }
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const previouslyFocused =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;

    closeButtonRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onCloseRef.current();
      }
    };
    document.addEventListener('keydown', handleKeyDown);

    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.body.style.overflow = previousOverflow;
      if (previouslyFocused && document.contains(previouslyFocused)) {
        previouslyFocused.focus();
      }
    };
  }, [open]);

  // Закрываем меню при переходе на другой маршрут.
  useEffect(() => {
    onCloseRef.current();
  }, [location.pathname, location.search]);

  if (!open || typeof document === 'undefined') {
    return null;
  }

  return createPortal(
    <>
      <div className="drawer-overlay" onClick={onClose} aria-hidden="true" />
      <aside
        id="mobile-menu"
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Меню навигации"
      >
        <div className="drawer__header">
          <Link to="/" className="logo" onClick={onClose} aria-label="StayHub — на главную">
            <span className="logo__mark" aria-hidden="true">
              <Home size={20} strokeWidth={2.2} />
            </span>
            <span>
              Stay<span className="logo__accent">Hub</span>
            </span>
          </Link>
          <IconButton
            ref={closeButtonRef}
            icon={X}
            label="Закрыть меню"
            variant="secondary"
            onClick={onClose}
          />
        </div>

        <div className="drawer__body">
          <div>
            <div className="drawer__section-title">Навигация</div>
            <nav className="drawer__nav" aria-label="Основная навигация">
              <NavLink to="/" end className={linkClass} onClick={onClose}>
                <Home aria-hidden="true" />
                <span>Главная</span>
              </NavLink>
              <NavLink to="/search" className={linkClass} onClick={onClose}>
                <Search aria-hidden="true" />
                <span>Поиск отелей</span>
              </NavLink>
              {isAuthenticated && (
                <>
                  <NavLink to="/favorites" className={linkClass} onClick={onClose}>
                    <Heart aria-hidden="true" />
                    <span>Избранное</span>
                  </NavLink>
                  <NavLink to="/account/bookings" className={linkClass} onClick={onClose}>
                    <CalendarDays aria-hidden="true" />
                    <span>Мои бронирования</span>
                  </NavLink>
                  <NavLink to="/account" end className={linkClass} onClick={onClose}>
                    <UserRound aria-hidden="true" />
                    <span>Профиль</span>
                  </NavLink>
                </>
              )}
              {isOwner && (
                <NavLink to="/owner" className={linkClass} onClick={onClose}>
                  <LayoutDashboard aria-hidden="true" />
                  <span>Панель владельца</span>
                </NavLink>
              )}
            </nav>
          </div>

          {isAuthenticated && user && (
            <div>
              <div className="drawer__section-title">Аккаунт</div>
              <div className="drawer__user">
                <span className="avatar avatar--lg" aria-hidden="true">
                  {getInitials(user.full_name)}
                </span>
                <div className="drawer__user-info">
                  <div className="drawer__user-name">{user.full_name}</div>
                  <div className="drawer__user-email">{user.email}</div>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="drawer__footer">
          {isAuthenticated ? (
            <Button
              variant="secondary"
              icon={LogOut}
              onClick={() => {
                onClose();
                onLogout();
              }}
            >
              Выйти
            </Button>
          ) : (
            <>
              <Link to="/login" className="btn btn--secondary" onClick={onClose}>
                Войти
              </Link>
              <Link to="/register" className="btn btn--primary" onClick={onClose}>
                Регистрация
              </Link>
            </>
          )}
        </div>
      </aside>
    </>,
    document.body,
  );
}
