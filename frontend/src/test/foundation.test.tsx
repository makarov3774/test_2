import { describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import { Button } from '../components/ui/Button';
import { Modal } from '../components/ui/Modal';
import { Pagination } from '../components/ui/Pagination';
import { RatingBadge } from '../components/ui/RatingBadge';
import { ProtectedRoute } from '../components/layout/ProtectedRoute';
import { useTheme } from '../context/ThemeContext';
import { buildQueryString } from '../api/client';
import {
  addDaysISO,
  formatCurrency,
  formatDate,
  formatRating,
  nightsBetween,
} from '../lib/format';
import { getInitials, pluralize, ratingLabel } from '../lib/utils';
import { guestUser, jsonResponse, ownerUser, renderWithProviders } from './render';

function LocationProbe() {
  const location = useLocation();
  return (
    <div>
      <span data-testid="location-path">{location.pathname}</span>
      <span data-testid="location-search">{location.search}</span>
    </div>
  );
}

function ThemeProbe() {
  const { theme, toggleTheme } = useTheme();
  return (
    <div>
      <span data-testid="theme-value">{theme}</span>
      <button type="button" onClick={toggleTheme}>
        Переключить
      </button>
    </div>
  );
}

describe('UI-компоненты', () => {
  it('Button в состоянии loading блокируется и показывает спиннер', () => {
    renderWithProviders(<Button loading>Сохранить</Button>);
    const button = screen.getByRole('button', { name: 'Сохранить' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-busy', 'true');
    expect(button.querySelector('.btn__icon--spin')).toBeInTheDocument();
  });

  it('RatingBadge форматирует 9.2 и показывает оценку «Превосходно»', () => {
    renderWithProviders(<RatingBadge rating={9.2} />);
    expect(screen.getByText('9,2')).toBeInTheDocument();
    expect(screen.getByText('Превосходно')).toBeInTheDocument();
  });

  it('Modal открывается и закрывается по Escape', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    renderWithProviders(
      <Modal open onClose={onClose} title="Подтверждение">
        <p>Текст окна</p>
      </Modal>,
    );

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('Текст окна')).toBeInTheDocument();

    await user.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('Pagination вызывает onChange при выборе страницы и переходе вперёд', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    renderWithProviders(<Pagination page={2} pages={5} onChange={onChange} />);

    expect(screen.getByRole('button', { name: 'Страница 2' })).toHaveAttribute(
      'aria-current',
      'page',
    );

    await user.click(screen.getByRole('button', { name: 'Страница 3' }));
    expect(onChange).toHaveBeenCalledWith(3);

    onChange.mockClear();
    await user.click(screen.getByRole('button', { name: 'Следующая страница' }));
    expect(onChange).toHaveBeenCalledWith(3);
  });
});

describe('ThemeProvider', () => {
  it('переключает data-theme и сохраняет выбор в localStorage', async () => {
    const user = userEvent.setup();
    renderWithProviders(<ThemeProbe />);

    expect(screen.getByTestId('theme-value')).toHaveTextContent('light');
    expect(document.documentElement.dataset.theme).toBe('light');

    await user.click(screen.getByRole('button', { name: 'Переключить' }));

    expect(screen.getByTestId('theme-value')).toHaveTextContent('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(localStorage.getItem('stayhub_theme')).toBe('dark');
  });

  it('использует сохранённую тему при инициализации', () => {
    localStorage.setItem('stayhub_theme', 'dark');
    renderWithProviders(<ThemeProbe />);

    expect(screen.getByTestId('theme-value')).toHaveTextContent('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');
  });
});

describe('ProtectedRoute', () => {
  it('перенаправляет неавторизованного пользователя на /login с next', async () => {
    renderWithProviders(
      <Routes>
        <Route
          path="/login"
          element={
            <>
              <div>Страница входа</div>
              <LocationProbe />
            </>
          }
        />
        <Route
          path="/private"
          element={
            <ProtectedRoute>
              <div>Секретно</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      { route: '/private?tab=1' },
    );

    expect(await screen.findByText('Страница входа')).toBeInTheDocument();
    expect(screen.queryByText('Секретно')).not.toBeInTheDocument();
    expect(screen.getByTestId('location-path')).toHaveTextContent('/login');
    expect(screen.getByTestId('location-search').textContent).toContain('next=');
    expect(decodeURIComponent(screen.getByTestId('location-search').textContent ?? '')).toContain(
      '/private?tab=1',
    );
  });

  it('пускает авторизованного пользователя и загружает профиль через /auth/me', async () => {
    localStorage.setItem('stayhub_token', 'test-token');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(guestUser));
    vi.stubGlobal('fetch', fetchMock);

    renderWithProviders(
      <Routes>
        <Route
          path="/private"
          element={
            <ProtectedRoute>
              <div>Секретно</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      { route: '/private' },
    );

    expect(await screen.findByText('Секретно')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/me',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer test-token' }),
      }),
    );
  });

  it('ownerOnly не пускает гостя на /owner и возвращает на главную с уведомлением', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(guestUser)));

    renderWithProviders(
      <Routes>
        <Route
          path="/"
          element={
            <>
              <div>Главная</div>
              <LocationProbe />
            </>
          }
        />
        <Route
          path="/owner"
          element={
            <ProtectedRoute ownerOnly>
              <div>Панель владельца</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      { route: '/owner' },
    );

    expect(await screen.findByText('Главная')).toBeInTheDocument();
    expect(screen.queryByText('Панель владельца')).not.toBeInTheDocument();
    expect(screen.getByTestId('location-path')).toHaveTextContent('/');
    expect(await screen.findByText('Доступ только для владельцев отелей')).toBeInTheDocument();
  });

  it('ownerOnly пускает владельца на /owner', async () => {
    localStorage.setItem('stayhub_token', 'owner-token');
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(ownerUser)));

    renderWithProviders(
      <Routes>
        <Route
          path="/owner"
          element={
            <ProtectedRoute ownerOnly>
              <div>Панель владельца</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      { route: '/owner' },
    );

    expect(await screen.findByText('Панель владельца')).toBeInTheDocument();
  });
});

describe('Утилиты и API-клиент', () => {
  it('форматирует деньги, даты, рейтинг и склонения', () => {
    expect(formatCurrency(12500).replace(/[\u00A0\u202F]/g, ' ')).toBe('12 500 ₽');
    expect(formatDate('2027-01-12')).toContain('янв');
    expect(formatDate('2027-01-12')).toContain('2027');
    expect(formatRating(9.2)).toBe('9,2');
    expect(nightsBetween('2026-12-28', '2026-12-31')).toBe(3);
    expect(addDaysISO('2026-12-28', 3)).toBe('2026-12-31');
    expect(pluralize(1, ['ночь', 'ночи', 'ночей'])).toBe('ночь');
    expect(pluralize(2, ['ночь', 'ночи', 'ночей'])).toBe('ночи');
    expect(pluralize(5, ['ночь', 'ночи', 'ночей'])).toBe('ночей');
    expect(getInitials('Иван Петров')).toBe('ИП');
    expect(ratingLabel(9.2)).toBe('Превосходно');
    expect(ratingLabel(8.1)).toBe('Отлично');
  });

  it('buildQueryString сериализует массивы повторяющимися параметрами', () => {
    const qs = buildQueryString({
      city: 'Москва',
      amenities: ['wifi', 'breakfast'],
      page: 1,
      empty: '',
      missing: undefined,
    });
    expect(qs).toContain('city=%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0');
    expect(qs).toContain('amenities=wifi&amenities=breakfast');
    expect(qs).toContain('page=1');
    expect(qs).not.toContain('empty');
    expect(qs).not.toContain('missing');
  });
});
