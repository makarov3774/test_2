import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  CalendarDays,
  ChevronDown,
  Heart,
  Hotel,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Search,
  Sun,
  UserRound,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import { useToast } from '../../context/ToastContext';
import { cn, getInitials } from '../../lib/utils';
import { IconButton } from '../ui/IconButton';
import { Skeleton } from '../ui/Skeleton';
import { MobileMenu } from './MobileMenu';

const navLinkClass = ({ isActive }: { isActive: boolean }) =>
  cn('header__link', isActive && 'header__link--active');

export function Header() {
  const { user, isLoading, isAuthenticated, isOwner, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setUserMenuOpen(false);
    setMobileOpen(false);
  }, [location.pathname, location.search]);

  useEffect(() => {
    if (!userMenuOpen) {
      return;
    }
    const handlePointerDown = (event: MouseEvent) => {
      if (userMenuRef.current && !userMenuRef.current.contains(event.target as Node)) {
        setUserMenuOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setUserMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [userMenuOpen]);

  const handleLogout = () => {
    setUserMenuOpen(false);
    logout();
    toast.info('Вы вышли из аккаунта');
    navigate('/');
  };

  return (
    <>
      <header className="site-header">
        <div className="header__inner container">
          <Link to="/" className="logo" aria-label="StayHub — на главную">
            <span className="logo__mark" aria-hidden="true">
              <Hotel size={20} strokeWidth={2.2} />
            </span>
            <span>
              Stay<span className="logo__accent">Hub</span>
            </span>
          </Link>

          <nav className="header__nav" aria-label="Основная навигация">
            <NavLink to="/search" className={navLinkClass}>
              <Search aria-hidden="true" />
              <span>Поиск</span>
            </NavLink>
            {isAuthenticated && (
              <>
                <NavLink to="/favorites" className={navLinkClass}>
                  <Heart aria-hidden="true" />
                  <span>Избранное</span>
                </NavLink>
                <NavLink to="/account/bookings" className={navLinkClass}>
                  <CalendarDays aria-hidden="true" />
                  <span>Мои бронирования</span>
                </NavLink>
              </>
            )}
            {isOwner && (
              <NavLink to="/owner" className={navLinkClass}>
                <LayoutDashboard aria-hidden="true" />
                <span>Панель владельца</span>
              </NavLink>
            )}
          </nav>

          <div className="header__right">
            <IconButton
              icon={theme === 'dark' ? Sun : Moon}
              label="Переключить тему"
              title={theme === 'dark' ? 'Включить светлую тему' : 'Включить тёмную тему'}
              onClick={toggleTheme}
            />

            <div className="header__auth">
              {isLoading ? (
                <Skeleton width={168} height={36} circle />
              ) : isAuthenticated && user ? (
                <div className="user-menu" ref={userMenuRef}>
                  <button
                    type="button"
                    className="user-menu__trigger"
                    aria-haspopup="menu"
                    aria-expanded={userMenuOpen}
                    onClick={() => setUserMenuOpen((value) => !value)}
                  >
                    <span className="avatar" aria-hidden="true">
                      {getInitials(user.full_name)}
                    </span>
                    <span className="user-menu__name">{user.full_name}</span>
                    <ChevronDown
                      className={cn('user-menu__chevron', userMenuOpen && 'user-menu__chevron--open')}
                      aria-hidden="true"
                    />
                  </button>

                  {userMenuOpen && (
                    <div className="user-menu__dropdown" role="menu" aria-label="Меню пользователя">
                      <div className="user-menu__head">
                        <span className="user-menu__full-name">{user.full_name}</span>
                        <span className="user-menu__email">{user.email}</span>
                      </div>
                      <Link
                        to="/account"
                        role="menuitem"
                        className="user-menu__item"
                        onClick={() => setUserMenuOpen(false)}
                      >
                        <UserRound aria-hidden="true" />
                        <span>Профиль</span>
                      </Link>
                      <Link
                        to="/account/bookings"
                        role="menuitem"
                        className="user-menu__item"
                        onClick={() => setUserMenuOpen(false)}
                      >
                        <CalendarDays aria-hidden="true" />
                        <span>Мои бронирования</span>
                      </Link>
                      <Link
                        to="/favorites"
                        role="menuitem"
                        className="user-menu__item"
                        onClick={() => setUserMenuOpen(false)}
                      >
                        <Heart aria-hidden="true" />
                        <span>Избранное</span>
                      </Link>
                      {isOwner && (
                        <Link
                          to="/owner"
                          role="menuitem"
                          className="user-menu__item"
                          onClick={() => setUserMenuOpen(false)}
                        >
                          <LayoutDashboard aria-hidden="true" />
                          <span>Панель владельца</span>
                        </Link>
                      )}
                      <div className="user-menu__divider" />
                      <button
                        type="button"
                        role="menuitem"
                        className="user-menu__item user-menu__item--danger"
                        onClick={handleLogout}
                      >
                        <LogOut aria-hidden="true" />
                        <span>Выйти</span>
                      </button>
                    </div>
                  )}
                </div>
              ) : (
                <>
                  <Link to="/login" className="btn btn--ghost">
                    Войти
                  </Link>
                  <Link to="/register" className="btn btn--primary">
                    Регистрация
                  </Link>
                </>
              )}
            </div>

            <IconButton
              icon={Menu}
              label="Открыть меню"
              variant="secondary"
              className="header__burger"
              aria-expanded={mobileOpen}
              aria-controls="mobile-menu"
              onClick={() => setMobileOpen(true)}
            />
          </div>
        </div>
      </header>

      <MobileMenu
        open={mobileOpen}
        onClose={() => setMobileOpen(false)}
        onLogout={handleLogout}
      />
    </>
  );
}
