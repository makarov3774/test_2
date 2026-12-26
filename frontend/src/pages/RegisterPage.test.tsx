import { describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import RegisterPage from './RegisterPage';
import { guestUser, jsonResponse, ownerUser, renderWithProviders } from '../test/render';

function LocationProbe() {
  const location = useLocation();
  return <span data-testid="location-path">{location.pathname}</span>;
}

function renderRegister(route = '/register') {
  return renderWithProviders(
    <Routes>
      <Route path="/register" element={<RegisterPage />} />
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
          <>
            <div>Кабинет владельца</div>
            <LocationProbe />
          </>
        }
      />
    </Routes>,
    { route },
  );
}

async function fillBaseFields(
  user: ReturnType<typeof userEvent.setup>,
  overrides: { confirm?: string; password?: string } = {},
) {
  await user.type(screen.getByLabelText(/^Имя и фамилия/), 'Анна Смирнова');
  await user.type(screen.getByLabelText(/^Email/), 'owner@stayhub.ru');
  await user.type(screen.getByLabelText(/^Пароль/), overrides.password ?? 'Owner123!');
  await user.type(
    screen.getByLabelText(/^Подтверждение пароля/),
    overrides.confirm ?? overrides.password ?? 'Owner123!',
  );
}

describe('RegisterPage', () => {
  it('показывает ошибку, если пароли не совпадают', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);

    renderRegister();
    await fillBaseFields(user, { password: 'Owner123!', confirm: 'Owner1234!' });
    await user.click(screen.getByRole('button', { name: 'Зарегистрироваться' }));

    expect(await screen.findByText('Пароли не совпадают')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('передаёт роль owner в register и ведёт в кабинет владельца', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ access_token: 'owner-token', token_type: 'bearer', user: ownerUser }, 201),
    );
    vi.stubGlobal('fetch', fetchMock);

    renderRegister();
    await user.click(screen.getByRole('radio', { name: /Я владелец отеля/ }));
    expect(screen.getByRole('radio', { name: /Я владелец отеля/ })).toBeChecked();

    await fillBaseFields(user);
    await user.click(screen.getByRole('button', { name: 'Зарегистрироваться' }));

    expect(await screen.findByText('Кабинет владельца')).toBeInTheDocument();
    expect(screen.getByTestId('location-path')).toHaveTextContent('/owner');
    expect(await screen.findByText('Добро пожаловать в StayHub!')).toBeInTheDocument();

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/auth/register');
    expect(init.method).toBe('POST');
    const body = JSON.parse(String(init.body));
    expect(body).toMatchObject({
      email: 'owner@stayhub.ru',
      full_name: 'Анна Смирнова',
      password: 'Owner123!',
      role: 'owner',
    });
    expect(body.phone).toBeUndefined();
  });

  it('показывает понятную ошибку 409 при занятом email', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(
        {
          detail:
            'Пользователь с таким email уже зарегистрирован. Войдите или используйте другой email.',
        },
        409,
      ),
    );
    vi.stubGlobal('fetch', fetchMock);

    renderRegister();
    await fillBaseFields(user, { confirm: 'Owner123!' });
    await user.click(screen.getByRole('button', { name: 'Зарегистрироваться' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(
      'Пользователь с таким email уже зарегистрирован. Войдите или используйте другой email.',
    );
  });

  it('гостя перенаправляет на главную и не передаёт role', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ access_token: 'guest-token', token_type: 'bearer', user: guestUser }, 201),
    );
    vi.stubGlobal('fetch', fetchMock);

    renderRegister();
    await user.type(screen.getByLabelText(/^Имя и фамилия/), 'Иван Петров');
    await user.type(screen.getByLabelText(/^Email/), 'guest@stayhub.ru');
    await user.type(screen.getByLabelText(/^Пароль/), 'Guest123!');
    await user.type(screen.getByLabelText(/^Подтверждение пароля/), 'Guest123!');
    await user.click(screen.getByRole('button', { name: 'Зарегистрироваться' }));

    expect(await screen.findByText('Главная')).toBeInTheDocument();
    expect(screen.getByTestId('location-path')).toHaveTextContent('/');
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const body = JSON.parse(String(init.body));
    expect(body.role).toBeUndefined();
  });
});
