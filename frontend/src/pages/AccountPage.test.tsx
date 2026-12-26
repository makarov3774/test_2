import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import AccountPage from './AccountPage';
import { guestUser, jsonResponse, renderWithProviders } from '../test/render';

describe('AccountPage', () => {
  it('отображает данные пользователя', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/auth/me')) {
        return jsonResponse(guestUser);
      }
      throw new Error(`Неожиданный запрос: ${url}`);
    });
    vi.stubGlobal('fetch', fetchMock);

    renderWithProviders(<AccountPage />, { route: '/account' });

    expect(await screen.findByRole('heading', { name: 'Личный кабинет' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Иван Петров' })).toBeInTheDocument();
    expect(screen.getByText('guest@stayhub.ru')).toBeInTheDocument();
    expect(screen.getAllByText('Гость').length).toBeGreaterThan(0);
    expect(screen.getByText(/На StayHub с/)).toBeInTheDocument();
    expect(screen.getAllByText('Мои бронирования').length).toBeGreaterThan(0);
  });

  it('сохраняет изменения через PATCH /users/me и обновляет AuthContext', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    const updatedUser = {
      ...guestUser,
      full_name: 'Иван Иванов',
      phone: '+7 999 000-00-00',
    };
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      if (url.endsWith('/auth/me') && method === 'GET') {
        return jsonResponse(guestUser);
      }
      if (url.endsWith('/users/me') && method === 'PATCH') {
        return jsonResponse(updatedUser);
      }
      throw new Error(`Неожиданный запрос: ${method} ${url}`);
    });
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();

    renderWithProviders(<AccountPage />, { route: '/account' });
    await screen.findByRole('heading', { name: 'Иван Петров' });

    const nameInput = screen.getByLabelText(/^Имя и фамилия/);
    const phoneInput = screen.getByLabelText(/^Телефон/);
    await user.clear(nameInput);
    await user.type(nameInput, 'Иван Иванов');
    await user.clear(phoneInput);
    await user.type(phoneInput, '+7 999 000-00-00');
    await user.click(screen.getByRole('button', { name: 'Сохранить изменения' }));

    await waitFor(() => {
      const patchCall = fetchMock.mock.calls.find(
        ([url, init]) => String(url).endsWith('/users/me') && init?.method === 'PATCH',
      );
      expect(patchCall).toBeTruthy();
    });

    const patchCall = fetchMock.mock.calls.find(
      ([url, init]) => String(url).endsWith('/users/me') && init?.method === 'PATCH',
    ) as [string, RequestInit];
    expect(JSON.parse(String(patchCall[1].body))).toEqual({
      full_name: 'Иван Иванов',
      phone: '+7 999 000-00-00',
    });

    expect(await screen.findByRole('heading', { name: 'Иван Иванов' })).toBeInTheDocument();
    expect(await screen.findByText('Изменения сохранены')).toBeInTheDocument();
  });

  it('показывает ошибку валидации и не отправляет PATCH при пустом имени', async () => {
    localStorage.setItem('stayhub_token', 'guest-token');
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      jsonResponse(guestUser),
    );
    vi.stubGlobal('fetch', fetchMock);
    const user = userEvent.setup();

    renderWithProviders(<AccountPage />, { route: '/account' });
    await screen.findByRole('heading', { name: 'Иван Петров' });

    const nameInput = screen.getByLabelText(/^Имя и фамилия/);
    await user.clear(nameInput);
    await user.click(screen.getByRole('button', { name: 'Сохранить изменения' }));

    expect(await screen.findByText('Введите имя и фамилию')).toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([, init]) => init?.method === 'PATCH'),
    ).toBe(false);
  });
});
