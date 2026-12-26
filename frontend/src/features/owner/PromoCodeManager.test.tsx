import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApiError, deleteRequest, get, patch, post } from '../../api/client';
import { addDaysISO, formatDateShort, todayISO } from '../../lib/format';
import type { PromoCode } from '../../types/api';
import { renderWithProviders } from '../../test/render';
import { PromoCodeManager } from './PromoCodeManager';

vi.mock('../../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/client')>();
  return {
    ...actual,
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    deleteRequest: vi.fn(),
  };
});

const mockGet = vi.mocked(get);
const mockPost = vi.mocked(post);
const mockPatch = vi.mocked(patch);
const mockDelete = vi.mocked(deleteRequest);

function makePromo(overrides: Partial<PromoCode> = {}): PromoCode {
  const today = todayISO();
  return {
    id: 1,
    hotel_id: 1,
    code: 'SUMMER10',
    discount_type: 'percent',
    discount_value: 10,
    valid_from: addDaysISO(today, -1),
    valid_until: addDaysISO(today, 5),
    max_uses: 100,
    used_count: 3,
    is_active: true,
    created_at: '2026-12-20T10:00:00Z',
    updated_at: '2026-12-20T10:00:00Z',
    ...overrides,
  };
}

function renderManager() {
  return renderWithProviders(<PromoCodeManager hotelId={1} hotelName="Гранд Аврора" />);
}

function getItem(code: string): HTMLElement {
  const item = screen.getByText(code).closest('li');
  if (!item) {
    throw new Error(`Не найден элемент списка для кода ${code}`);
  }
  return item;
}

describe('PromoCodeManager', () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockPost.mockReset();
    mockPatch.mockReset();
    mockDelete.mockReset();
    mockGet.mockResolvedValue([]);
  });

  it('загружает промокоды и отображает скидки, сроки, использование и статусы', async () => {
    const today = todayISO();
    const promos: PromoCode[] = [
      makePromo({
        id: 1,
        code: 'SUMMER10',
        discount_type: 'percent',
        discount_value: 10,
        valid_from: addDaysISO(today, -1),
        valid_until: addDaysISO(today, 5),
        max_uses: 100,
        used_count: 3,
        is_active: true,
      }),
      makePromo({
        id: 2,
        code: 'FIXED5000',
        discount_type: 'fixed',
        discount_value: 5000,
        valid_from: addDaysISO(today, -2),
        valid_until: addDaysISO(today, 3),
        max_uses: null,
        used_count: 2,
        is_active: true,
      }),
      makePromo({
        id: 3,
        code: 'OFFCODE',
        valid_from: addDaysISO(today, -5),
        valid_until: addDaysISO(today, -1),
        is_active: false,
      }),
      makePromo({
        id: 4,
        code: 'EXPIRED',
        valid_from: addDaysISO(today, -5),
        valid_until: addDaysISO(today, -1),
      }),
      makePromo({
        id: 5,
        code: 'FUTURE',
        valid_from: addDaysISO(today, 2),
        valid_until: addDaysISO(today, 10),
      }),
      makePromo({
        id: 6,
        code: 'USEDUP',
        max_uses: 2,
        used_count: 2,
      }),
    ];
    mockGet.mockResolvedValue(promos);

    renderManager();

    expect(await screen.findByText('SUMMER10')).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledWith('/owner/hotels/1/promos');
    expect(screen.getByText('SUMMER10')).toHaveClass('owner-promo-code');

    const summerItem = getItem('SUMMER10');
    expect(within(summerItem).getByText('10%')).toBeInTheDocument();
    expect(
      within(summerItem).getByText(
        `${formatDateShort(addDaysISO(today, -1))} — ${formatDateShort(addDaysISO(today, 5))}`,
      ),
    ).toBeInTheDocument();
    expect(within(summerItem).getByText('3 / 100')).toBeInTheDocument();
    expect(within(summerItem).getByText('Активен')).toBeInTheDocument();

    const fixedItem = getItem('FIXED5000');
    expect(within(fixedItem).getByText('5 000 ₽')).toBeInTheDocument();
    expect(within(fixedItem).getByText('2 / без ограничения')).toBeInTheDocument();
    expect(within(fixedItem).getByText('Активен')).toBeInTheDocument();

    const offItem = getItem('OFFCODE');
    expect(within(offItem).getByText('Выключен')).toBeInTheDocument();
    expect(within(offItem).queryByText('Истёк')).not.toBeInTheDocument();

    expect(within(getItem('EXPIRED')).getByText('Истёк')).toBeInTheDocument();
    expect(within(getItem('FUTURE')).getByText('Ещё не действует')).toBeInTheDocument();
    expect(within(getItem('USEDUP')).getByText('Лимит исчерпан')).toBeInTheDocument();

    expect(
      screen.getByRole('button', { name: 'Редактировать промокод SUMMER10' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Удалить промокод SUMMER10' })).toBeInTheDocument();
  });

  it('показывает пустое состояние', async () => {
    renderManager();

    expect(await screen.findByText('Промокодов пока нет')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Добавить промокод' })).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledWith('/owner/hotels/1/promos');
  });

  it('показывает ошибку загрузки и повторяет запрос', async () => {
    const user = userEvent.setup();
    mockGet
      .mockRejectedValueOnce(new ApiError(500, 'Сервер временно недоступен'))
      .mockResolvedValueOnce([makePromo()]);

    renderManager();

    expect(await screen.findByText('Сервер временно недоступен')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Повторить' }));

    expect(await screen.findByText('SUMMER10')).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledTimes(2);
  });

  it('валидирует поля формы без отправки запроса', async () => {
    const user = userEvent.setup();
    const today = todayISO();
    renderManager();

    await screen.findByText('Промокодов пока нет');
    await user.click(screen.getByRole('button', { name: 'Добавить промокод' }));
    const dialog = await screen.findByRole('dialog', { name: 'Добавить промокод' });

    expect(within(dialog).getByText('От 1 до 100%')).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Создать промокод' }));

    expect(
      within(dialog).getByText(
        'Код должен содержать 3–32 символа: латиница A-Z, цифры, дефис или подчёркивание',
      ),
    ).toBeInTheDocument();
    expect(within(dialog).getByText('Укажите размер скидки больше 0')).toBeInTheDocument();
    expect(within(dialog).getByText('Укажите дату начала действия')).toBeInTheDocument();
    expect(within(dialog).getByText('Укажите дату окончания действия')).toBeInTheDocument();

    await user.type(within(dialog).getByLabelText(/Код промокода/), 'ab');
    await user.type(within(dialog).getByLabelText(/Размер скидки/), '150');
    fireEvent.change(within(dialog).getByLabelText(/Дата начала действия/), {
      target: { value: addDaysISO(today, 5) },
    });
    fireEvent.change(within(dialog).getByLabelText(/Дата окончания действия/), {
      target: { value: addDaysISO(today, 2) },
    });
    await user.type(within(dialog).getByLabelText(/Максимум использований/), '0');

    await user.click(within(dialog).getByRole('button', { name: 'Создать промокод' }));

    expect(
      within(dialog).getByText(
        'Код должен содержать 3–32 символа: латиница A-Z, цифры, дефис или подчёркивание',
      ),
    ).toBeInTheDocument();
    expect(
      within(dialog).getByText('Скидка в процентах должна быть больше 0 и не превышать 100'),
    ).toBeInTheDocument();
    expect(
      within(dialog).getByText('Дата начала действия не может быть позже даты окончания'),
    ).toBeInTheDocument();
    expect(
      within(dialog).getByText('Максимум использований — целое число от 1'),
    ).toBeInTheDocument();

    await user.selectOptions(within(dialog).getByLabelText(/Тип скидки/), 'fixed');
    expect(within(dialog).getByText('До 1 000 000 ₽')).toBeInTheDocument();
    expect(mockPost).not.toHaveBeenCalled();
    expect(mockPatch).not.toHaveBeenCalled();
  });

  it('создаёт промокод с нормализованным кодом и без лимита использований', async () => {
    const user = userEvent.setup();
    const today = todayISO();
    const validFrom = addDaysISO(today, 1);
    const validUntil = addDaysISO(today, 10);
    const created = makePromo({
      id: 10,
      code: 'SUMMER15',
      discount_value: 15,
      valid_from: validFrom,
      valid_until: validUntil,
      max_uses: null,
      used_count: 0,
    });
    mockPost.mockResolvedValue(created);

    renderManager();
    await screen.findByText('Промокодов пока нет');
    await user.click(screen.getByRole('button', { name: 'Добавить промокод' }));
    const dialog = await screen.findByRole('dialog', { name: 'Добавить промокод' });

    await user.type(within(dialog).getByLabelText(/Код промокода/), ' summer15 ');
    await user.type(within(dialog).getByLabelText(/Размер скидки/), '15');
    fireEvent.change(within(dialog).getByLabelText(/Дата начала действия/), {
      target: { value: validFrom },
    });
    fireEvent.change(within(dialog).getByLabelText(/Дата окончания действия/), {
      target: { value: validUntil },
    });

    await user.click(within(dialog).getByRole('button', { name: 'Создать промокод' }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith('/owner/hotels/1/promos', {
        code: 'SUMMER15',
        discount_type: 'percent',
        discount_value: 15,
        valid_from: validFrom,
        valid_until: validUntil,
        max_uses: null,
        is_active: true,
      });
    });

    expect(await screen.findByText('Промокод создан')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledTimes(2);
    });
  });

  it('редактирует промокод и отправляет PATCH /owner/promos/{id}', async () => {
    const user = userEvent.setup();
    const today = todayISO();
    const promo = makePromo({
      id: 7,
      code: 'SUMMER10',
      discount_value: 10,
      valid_from: addDaysISO(today, -1),
      valid_until: addDaysISO(today, 5),
      max_uses: 100,
      used_count: 3,
      is_active: true,
    });
    mockGet.mockResolvedValue([promo]);
    mockPatch.mockResolvedValue({ ...promo, code: 'SUMMER20', discount_value: 12.5 });

    renderManager();
    await screen.findByText('SUMMER10');

    await user.click(screen.getByRole('button', { name: 'Редактировать промокод SUMMER10' }));
    const dialog = await screen.findByRole('dialog', { name: 'Редактировать промокод' });

    expect(within(dialog).getByLabelText(/Код промокода/)).toHaveValue('SUMMER10');
    expect(within(dialog).getByLabelText(/Размер скидки/)).toHaveValue(10);
    expect(within(dialog).getByLabelText(/Дата начала действия/)).toHaveValue(promo.valid_from);
    expect(within(dialog).getByLabelText(/Дата окончания действия/)).toHaveValue(promo.valid_until);
    expect(within(dialog).getByLabelText(/Максимум использований/)).toHaveValue(100);
    expect(
      within(dialog).getByText('Не меньше уже использованного количества: 3'),
    ).toBeInTheDocument();
    const activeToggle = within(dialog).getByRole('switch', { name: 'Промокод активен' });
    expect(activeToggle).toBeChecked();

    const codeInput = within(dialog).getByLabelText(/Код промокода/);
    await user.clear(codeInput);
    await user.type(codeInput, 'summer20');

    const valueInput = within(dialog).getByLabelText(/Размер скидки/);
    await user.clear(valueInput);
    await user.type(valueInput, '12.5');

    const maxUsesInput = within(dialog).getByLabelText(/Максимум использований/);
    await user.clear(maxUsesInput);
    await user.type(maxUsesInput, '20');

    await user.click(activeToggle);

    await user.click(within(dialog).getByRole('button', { name: 'Сохранить' }));

    await waitFor(() => {
      expect(mockPatch).toHaveBeenCalledWith('/owner/promos/7', {
        code: 'SUMMER20',
        discount_type: 'percent',
        discount_value: 12.5,
        valid_from: promo.valid_from,
        valid_until: promo.valid_until,
        max_uses: 20,
        is_active: false,
      });
    });

    expect(await screen.findByText('Промокод обновлён')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
  });

  it('не позволяет установить лимит меньше уже использованного количества', async () => {
    const user = userEvent.setup();
    const promo = makePromo({ max_uses: 10, used_count: 3 });
    mockGet.mockResolvedValue([promo]);

    renderManager();
    await screen.findByText('SUMMER10');

    await user.click(screen.getByRole('button', { name: 'Редактировать промокод SUMMER10' }));
    const dialog = await screen.findByRole('dialog', { name: 'Редактировать промокод' });

    const maxUsesInput = within(dialog).getByLabelText(/Максимум использований/);
    await user.clear(maxUsesInput);
    await user.type(maxUsesInput, '2');
    await user.click(within(dialog).getByRole('button', { name: 'Сохранить' }));

    expect(
      await within(dialog).findByText(
        'Лимит использований не может быть меньше уже использованного количества',
      ),
    ).toBeInTheDocument();
    expect(mockPatch).not.toHaveBeenCalled();
  });

  it('показывает ошибку API 409 в модалке', async () => {
    const user = userEvent.setup();
    const today = todayISO();
    mockPost.mockRejectedValue(new ApiError(409, 'Промокод с таким кодом уже существует'));

    renderManager();
    await screen.findByText('Промокодов пока нет');
    await user.click(screen.getByRole('button', { name: 'Добавить промокод' }));
    const dialog = await screen.findByRole('dialog', { name: 'Добавить промокод' });

    await user.type(within(dialog).getByLabelText(/Код промокода/), 'DUPCODE');
    await user.type(within(dialog).getByLabelText(/Размер скидки/), '10');
    fireEvent.change(within(dialog).getByLabelText(/Дата начала действия/), {
      target: { value: addDaysISO(today, -1) },
    });
    fireEvent.change(within(dialog).getByLabelText(/Дата окончания действия/), {
      target: { value: addDaysISO(today, 5) },
    });
    await user.click(within(dialog).getByRole('button', { name: 'Создать промокод' }));

    expect(
      await within(dialog).findByText('Промокод с таким кодом уже существует'),
    ).toBeInTheDocument();
    expect(screen.getByRole('dialog', { name: 'Добавить промокод' })).toBeInTheDocument();
  });

  it('удаляет промокод после подтверждения', async () => {
    const user = userEvent.setup();
    const promo = makePromo({ id: 1, code: 'SUMMER10' });
    mockGet.mockResolvedValue([promo]);
    mockDelete.mockResolvedValue(undefined);

    renderManager();
    await screen.findByText('SUMMER10');

    await user.click(screen.getByRole('button', { name: 'Удалить промокод SUMMER10' }));
    const confirm = await screen.findByRole('dialog', { name: 'Удалить промокод?' });

    expect(confirm).toHaveTextContent('SUMMER10');
    expect(
      within(confirm).getByText(/Уже оформленные брони с этим промокодом не изменятся\./),
    ).toBeInTheDocument();

    await user.click(within(confirm).getByRole('button', { name: 'Удалить' }));

    await waitFor(() => {
      expect(mockDelete).toHaveBeenCalledWith('/owner/promos/1');
    });
    expect(await screen.findByText('Промокод удалён')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Удалить промокод?' })).not.toBeInTheDocument();
    });
    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledTimes(2);
    });
  });

  it('показывает ошибку удаления в секции и закрывает подтверждение', async () => {
    const user = userEvent.setup();
    const promo = makePromo({ id: 1, code: 'SUMMER10' });
    mockGet.mockResolvedValue([promo]);
    mockDelete.mockRejectedValue(new ApiError(404, 'Промокод не найден'));

    renderManager();
    await screen.findByText('SUMMER10');

    await user.click(screen.getByRole('button', { name: 'Удалить промокод SUMMER10' }));
    const confirm = await screen.findByRole('dialog', { name: 'Удалить промокод?' });
    await user.click(within(confirm).getByRole('button', { name: 'Удалить' }));

    await waitFor(() => {
      expect(mockDelete).toHaveBeenCalledWith('/owner/promos/1');
    });
    expect(await screen.findByText('Не удалось удалить промокод')).toBeInTheDocument();
    expect(screen.getAllByText('Промокод не найден').length).toBeGreaterThanOrEqual(1);
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Удалить промокод?' })).not.toBeInTheDocument();
    });
  });
});
