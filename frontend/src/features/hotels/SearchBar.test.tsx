import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import { SearchBar } from './components/SearchBar';
import { apiClient } from '../../api/client';
import { addDaysISO, todayISO } from '../../lib/format';
import { renderWithProviders } from '../../test/render';
import { cities } from './__tests__/fixtures';

vi.mock('../../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/client')>();
  const get = vi.fn();
  const post = vi.fn();
  const patch = vi.fn();
  const del = vi.fn();
  return {
    ...actual,
    get,
    post,
    patch,
    deleteRequest: del,
    del,
    delete: del,
    apiClient: { request: vi.fn(), get, post, patch, delete: del },
  };
});

function LocationProbe() {
  const location = useLocation();
  return (
    <div>
      <span data-testid="location-path">{location.pathname}</span>
      <span data-testid="location-search">{location.search}</span>
    </div>
  );
}

const getMock = vi.mocked(apiClient.get);

describe('SearchBar', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    getMock.mockImplementation(async (path) => {
      if (path === '/cities') {
        return cities as never;
      }
      return undefined as never;
    });
  });

  it('подставляет даты по умолчанию, datalist городов и переходит на /search', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <Routes>
        <Route path="/" element={<SearchBar variant="hero" />} />
        <Route path="/search" element={<LocationProbe />} />
      </Routes>,
      { route: '/' },
    );

    const cityInput = screen.getByLabelText('Город или направление');
    const checkInInput = screen.getByLabelText('Заезд');
    const checkOutInput = screen.getByLabelText('Выезд');
    const guestsSelect = screen.getByLabelText('Гости');

    const today = todayISO();
    expect(checkInInput).toHaveValue(addDaysISO(today, 1));
    expect(checkOutInput).toHaveValue(addDaysISO(today, 3));
    expect(guestsSelect).toHaveValue('2');

    await waitFor(() => {
      const options = Array.from(document.querySelectorAll('datalist option')).map(
        (option) => option.getAttribute('value'),
      );
      expect(options).toEqual(['Москва', 'Санкт-Петербург', 'Сочи']);
    });

    await user.type(cityInput, 'Казань');
    await user.selectOptions(guestsSelect, '4');
    await user.click(screen.getByRole('button', { name: 'Найти' }));

    await waitFor(() => {
      expect(screen.getByTestId('location-path')).toHaveTextContent('/search');
    });
    const params = new URLSearchParams(screen.getByTestId('location-search').textContent ?? '');
    expect(params.get('city')).toBe('Казань');
    expect(params.get('check_in')).toBe(addDaysISO(today, 1));
    expect(params.get('check_out')).toBe(addDaysISO(today, 3));
    expect(params.get('guests')).toBe('4');
  });

  it('авто-корректирует дату выезда при изменении заезда и отправляет обновлённые даты', async () => {
    const user = userEvent.setup();
    const checkIn = addDaysISO(todayISO(), 10);
    const checkOut = addDaysISO(todayISO(), 13);
    const newCheckIn = addDaysISO(todayISO(), 20);

    renderWithProviders(
      <Routes>
        <Route
          path="/"
          element={<SearchBar initialCheckIn={checkIn} initialCheckOut={checkOut} />}
        />
        <Route path="/search" element={<LocationProbe />} />
      </Routes>,
      { route: '/' },
    );

    const checkInInput = screen.getByLabelText('Заезд');
    const checkOutInput = screen.getByLabelText('Выезд');
    expect(checkOutInput).toHaveValue(checkOut);

    fireEvent.change(checkInInput, { target: { value: newCheckIn } });
    expect(checkOutInput).toHaveValue(addDaysISO(newCheckIn, 1));

    await user.click(screen.getByRole('button', { name: 'Найти' }));

    await waitFor(() => {
      expect(screen.getByTestId('location-path')).toHaveTextContent('/search');
    });
    const params = new URLSearchParams(screen.getByTestId('location-search').textContent ?? '');
    expect(params.get('check_in')).toBe(newCheckIn);
    expect(params.get('check_out')).toBe(addDaysISO(newCheckIn, 1));
  });

  it('показывает ошибки валидации с role=alert и не выполняет переход', async () => {
    const user = userEvent.setup();
    const checkIn = addDaysISO(todayISO(), 10);
    const checkOut = addDaysISO(todayISO(), 13);
    const yesterday = addDaysISO(todayISO(), -1);

    renderWithProviders(
      <Routes>
        <Route
          path="/"
          element={<SearchBar initialCheckIn={checkIn} initialCheckOut={checkOut} />}
        />
        <Route path="/search" element={<LocationProbe />} />
      </Routes>,
      { route: '/' },
    );

    fireEvent.change(screen.getByLabelText('Заезд'), { target: { value: yesterday } });
    await user.click(screen.getByRole('button', { name: 'Найти' }));

    const alerts = await screen.findAllByRole('alert');
    expect(alerts.map((alert) => alert.textContent)).toContain(
      'Дата заезда не может быть в прошлом',
    );
    expect(screen.queryByTestId('location-path')).not.toBeInTheDocument();
  });
});
