import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import LoginPage from './LoginPage';
import { guestUser, jsonResponse, renderWithProviders } from '../test/render';

function LocationProbe() {
  const location = useLocation();
  return <span data-testid="location-path">{location.pathname}</span>;
}

function renderLogin(route = '/login') {
  return renderWithProviders(
    <Routes>
      <Route path="/login" element={<LoginPage />} />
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
        path="/account"
        element={
          <>
            <div>Страница кабинета</div>
            <LocationProbe />
          </>
        }
      />
    </Routes>,
    { route },
  );
}

describe('LoginPage', () => {
  it('успешно входит, вызывает login и перенаправляет на next', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ access_token: 'guest-token', token_type: 'bearer', user: guestUser }),
    );
    vi.stubGlobal('fetch', fetchMock);

    renderLogin('/login?next=%2Faccount');

    await user.type(screen.getByLabelText(/^Email/), 'guest@stayhub.ru');
    await user.type(screen.getByLabelText(/^Пароль/), 'Guest123!');
    await user.click(screen.getByRole('button', { name: 'Войти' }));

    expect(await screen.findByText('Страница кабинета')).toBeInTheDocument();
    expect(screen.getByTestId('location-path')).toHaveTextContent('/account');
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/auth/login');
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual({
      email: 'guest@stayhub.ru',
      password: 'Guest123!',
    });
    expect(localStorage.getItem('stayhub_token')).toBe('guest-token');
  });

  it('показывает ошибку API при неверных данных', async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ detail: 'Неверный email или пароль' }, 401));
    vi.stubGlobal('fetch', fetchMock);

    renderLogin();

    await user.type(screen.getByLabelText(/^Email/), 'wrong@stayhub.ru');
    await user.type(screen.getByLabelText(/^Пароль/), 'Wrong123!');
    await user.click(screen.getByRole('button', { name: 'Войти' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Неверный email или пароль');
    expect(screen.getByText('Вход в StayHub')).toBeInTheDocument();
  });

  it('валидирует пустые поля и не отправляет запрос', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);

    renderLogin();

    await user.click(screen.getByRole('button', { name: 'Войти' }));

    expect(await screen.findByText('Введите email')).toBeInTheDocument();
    expect(screen.getByText('Введите пароль')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('кнопки демо-доступа подставляют данные, но не выполняют вход', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);

    renderLogin();

    await user.click(screen.getByRole('button', { name: /Гость/ }));
    expect(screen.getByLabelText(/^Email/)).toHaveValue('guest@stayhub.ru');
    expect(screen.getByLabelText(/^Пароль/)).toHaveValue('Guest123!');

    await user.click(screen.getByRole('button', { name: /Владелец/ }));
    expect(screen.getByLabelText(/^Email/)).toHaveValue('owner@stayhub.ru');
    expect(screen.getByLabelText(/^Пароль/)).toHaveValue('Owner123!');

    expect(fetchMock).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Войти' })).toBeEnabled());
  });
});
