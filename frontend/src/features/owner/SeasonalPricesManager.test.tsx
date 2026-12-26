import { useState } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApiError, deleteRequest, get, patch, post } from '../../api/client';
import type { RoomType, SeasonalPrice } from '../../types/api';
import { renderWithProviders } from '../../test/render';
import {
  SeasonalPricesManager,
  type SeasonalPricesManagerProps,
} from './SeasonalPricesManager';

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

const room: RoomType = {
  id: 1,
  hotel_id: 1,
  name: 'Стандарт',
  description: 'Уютный номер с двуспальной кроватью',
  capacity: 2,
  beds: '1 двуспальная кровать',
  size_m2: 24,
  price_per_night: 12500,
  total_units: 8,
  amenities: ['wifi'],
  available_units: 8,
  total_price: null,
};

const seasonalPrices: SeasonalPrice[] = [
  {
    id: 7,
    room_type_id: 1,
    start_date: '2027-01-01',
    end_date: '2027-01-10',
    price_per_night: 15000,
    label: 'Новогодние праздники',
    created_at: '2026-12-26T10:00:00Z',
    updated_at: '2026-12-26T10:00:00Z',
  },
];

function renderManager(overrides: Partial<SeasonalPricesManagerProps> = {}) {
  return renderWithProviders(
    <SeasonalPricesManager open onClose={vi.fn()} room={room} {...overrides} />,
  );
}

function ManagerHarness() {
  const [open, setOpen] = useState(true);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        Открыть панель
      </button>
      <SeasonalPricesManager open={open} onClose={() => setOpen(false)} room={room} />
    </>
  );
}

describe('SeasonalPricesManager', () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockPost.mockReset();
    mockPatch.mockReset();
    mockDelete.mockReset();
  });

  it('загружает и отображает сезонные цены комнаты', async () => {
    mockGet.mockResolvedValue(seasonalPrices);

    renderManager();

    expect(
      await screen.findByRole('heading', { name: 'Сезонные цены — Стандарт' }),
    ).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledWith('/owner/rooms/1/seasonal-prices');

    expect(await screen.findByText('1 янв. 2027 — 10 янв. 2027')).toBeInTheDocument();
    expect(screen.getByText('15 000 ₽')).toBeInTheDocument();
    expect(screen.getByText('Новогодние праздники')).toBeInTheDocument();
    expect(
      screen.getByText('Цена действует на ночи с start_date по end_date − 1'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', {
        name: 'Редактировать сезонную цену 1 янв. 2027 — 10 янв. 2027',
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Удалить сезонную цену 1 янв. 2027 — 10 янв. 2027' }),
    ).toBeInTheDocument();
  });

  it('показывает пустое состояние, если сезонные цены не заданы', async () => {
    mockGet.mockResolvedValue([]);

    renderManager();

    expect(await screen.findByText('Сезонные цены не заданы')).toBeInTheDocument();
    expect(screen.getByText(/базовая цена категории/)).toBeInTheDocument();
  });

  it('показывает ошибку загрузки и повторяет запрос', async () => {
    const user = userEvent.setup();
    mockGet
      .mockRejectedValueOnce(new ApiError(500, 'Сервер временно недоступен'))
      .mockResolvedValueOnce(seasonalPrices);

    renderManager();

    expect(await screen.findByText('Сервер временно недоступен')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Повторить' }));

    expect(await screen.findByText('1 янв. 2027 — 10 янв. 2027')).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledTimes(2);
  });

  it('проверяет заполнение формы до отправки запроса', async () => {
    const user = userEvent.setup();
    mockGet.mockResolvedValue([]);

    renderManager();
    await screen.findByText('Сезонные цены не заданы');

    const submit = screen.getByRole('button', { name: 'Добавить период' });
    await user.click(submit);

    expect(screen.getByText('Укажите дату начала')).toBeInTheDocument();
    expect(screen.getByText('Укажите дату окончания')).toBeInTheDocument();
    expect(screen.getByText('Укажите цену не меньше 0')).toBeInTheDocument();
    expect(mockPost).not.toHaveBeenCalled();

    const startInput = screen.getByLabelText(/Дата начала/);
    const endInput = screen.getByLabelText(/Дата окончания/);
    const priceInput = screen.getByLabelText(/Цена за ночь/);

    fireEvent.change(startInput, { target: { value: '2027-01-10' } });
    fireEvent.change(endInput, { target: { value: '2027-01-05' } });
    fireEvent.change(priceInput, { target: { value: '1000' } });
    await user.click(submit);

    expect(
      await screen.findByText('Дата окончания должна быть позже даты начала'),
    ).toBeInTheDocument();
    expect(mockPost).not.toHaveBeenCalled();

    fireEvent.change(endInput, { target: { value: '2027-01-15' } });
    fireEvent.change(priceInput, { target: { value: '-5' } });
    await user.click(submit);

    expect(await screen.findByText('Укажите цену не меньше 0')).toBeInTheDocument();
    expect(mockPost).not.toHaveBeenCalled();
  });

  it('создаёт сезонную цену, обновляет список и очищает форму', async () => {
    const user = userEvent.setup();
    const created: SeasonalPrice = {
      id: 9,
      room_type_id: 1,
      start_date: '2027-02-01',
      end_date: '2027-02-10',
      price_per_night: 20000,
      label: 'Февральские скидки',
      created_at: '2026-12-26T11:00:00Z',
      updated_at: '2026-12-26T11:00:00Z',
    };
    mockGet.mockResolvedValueOnce([]).mockResolvedValue([created]);
    mockPost.mockResolvedValue(created);

    renderManager({ hotelId: 1 });
    await screen.findByText('Сезонные цены не заданы');

    const form = document.getElementById('owner-seasonal-price-form');
    expect(form).not.toBeNull();
    fireEvent.change(screen.getByLabelText(/Дата начала/), {
      target: { value: '2027-02-01' },
    });
    fireEvent.change(screen.getByLabelText(/Дата окончания/), {
      target: { value: '2027-02-10' },
    });
    fireEvent.change(screen.getByLabelText(/Цена за ночь/), { target: { value: '20000' } });
    fireEvent.change(screen.getByLabelText(/Название периода/), {
      target: { value: '  Февральские скидки  ' },
    });

    await user.click(screen.getByRole('button', { name: 'Добавить период' }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith('/owner/rooms/1/seasonal-prices', {
        start_date: '2027-02-01',
        end_date: '2027-02-10',
        price_per_night: 20000,
        label: 'Февральские скидки',
      });
    });

    expect(await screen.findByText('Сезонная цена добавлена')).toBeInTheDocument();
    expect(await screen.findByText('1 февр. 2027 — 10 февр. 2027')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByLabelText(/Дата начала/)).toHaveValue('');
      expect(screen.getByLabelText(/Дата окончания/)).toHaveValue('');
      expect(screen.getByLabelText(/Цена за ночь/)).toHaveValue(null);
      expect(screen.getByLabelText(/Название периода/)).toHaveValue('');
    });
  });

  it('допускает цену 0 и пустое название периода', async () => {
    const user = userEvent.setup();
    const created: SeasonalPrice = {
      id: 10,
      room_type_id: 1,
      start_date: '2027-03-01',
      end_date: '2027-03-05',
      price_per_night: 0,
      label: null,
      created_at: '2026-12-26T12:00:00Z',
      updated_at: '2026-12-26T12:00:00Z',
    };
    mockGet.mockResolvedValue([]);
    mockPost.mockResolvedValue(created);

    renderManager();
    await screen.findByText('Сезонные цены не заданы');

    fireEvent.change(screen.getByLabelText(/Дата начала/), {
      target: { value: '2027-03-01' },
    });
    fireEvent.change(screen.getByLabelText(/Дата окончания/), {
      target: { value: '2027-03-05' },
    });
    fireEvent.change(screen.getByLabelText(/Цена за ночь/), { target: { value: '0' } });
    await user.click(screen.getByRole('button', { name: 'Добавить период' }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith('/owner/rooms/1/seasonal-prices', {
        start_date: '2027-03-01',
        end_date: '2027-03-05',
        price_per_night: 0,
        label: null,
      });
    });
  });

  it('редактирует сезонную цену через PATCH и позволяет отменить правку', async () => {
    const user = userEvent.setup();
    const updated: SeasonalPrice = { ...seasonalPrices[0], price_per_night: 18000 };
    mockGet.mockResolvedValue(seasonalPrices);
    mockPatch.mockResolvedValue(updated);

    renderManager();
    await screen.findByText('1 янв. 2027 — 10 янв. 2027');

    const editButton = screen.getByRole('button', {
      name: 'Редактировать сезонную цену 1 янв. 2027 — 10 янв. 2027',
    });
    await user.click(editButton);

    expect(screen.getByRole('heading', { name: 'Редактировать период' })).toBeInTheDocument();
    expect(screen.getByLabelText(/Дата начала/)).toHaveValue('2027-01-01');
    expect(screen.getByLabelText(/Дата окончания/)).toHaveValue('2027-01-10');
    expect(screen.getByLabelText(/Цена за ночь/)).toHaveValue(15000);
    expect(screen.getByLabelText(/Название периода/)).toHaveValue('Новогодние праздники');

    const cancelButton = screen.getByRole('button', { name: 'Отмена' });
    expect(cancelButton).toHaveAttribute('type', 'button');
    await user.click(cancelButton);

    expect(screen.getByRole('heading', { name: 'Новый период' })).toBeInTheDocument();
    expect(screen.getByLabelText(/Дата начала/)).toHaveValue('');

    await user.click(editButton);
    fireEvent.change(screen.getByLabelText(/Цена за ночь/), { target: { value: '18000' } });
    await user.click(screen.getByRole('button', { name: 'Сохранить изменения' }));

    await waitFor(() => {
      expect(mockPatch).toHaveBeenCalledWith('/owner/seasonal-prices/7', {
        start_date: '2027-01-01',
        end_date: '2027-01-10',
        price_per_night: 18000,
        label: 'Новогодние праздники',
      });
    });
    expect(mockPost).not.toHaveBeenCalled();
    expect(await screen.findByText('Сезонная цена обновлена')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Новый период' })).toBeInTheDocument();
      expect(screen.getByLabelText(/Цена за ночь/)).toHaveValue(null);
    });
  });

  it('показывает detail ошибки 409 и понятное сообщение при создании', async () => {
    const user = userEvent.setup();
    mockGet.mockResolvedValue([]);
    mockPost
      .mockRejectedValueOnce(new ApiError(409, 'Период сезонной цены пересекается с существующим'))
      .mockRejectedValueOnce(new ApiError(409, null))
      .mockRejectedValueOnce(new ApiError(422, 'Дата начала не может быть в прошлом'));

    renderManager();
    await screen.findByText('Сезонные цены не заданы');

    fireEvent.change(screen.getByLabelText(/Дата начала/), {
      target: { value: '2027-03-01' },
    });
    fireEvent.change(screen.getByLabelText(/Дата окончания/), {
      target: { value: '2027-03-10' },
    });
    fireEvent.change(screen.getByLabelText(/Цена за ночь/), { target: { value: '10000' } });

    const submit = screen.getByRole('button', { name: 'Добавить период' });
    await user.click(submit);

    expect(
      await screen.findByText('Период сезонной цены пересекается с существующим'),
    ).toBeInTheDocument();

    await user.click(submit);
    expect(
      await screen.findByText('Период пересекается с существующей сезонной ценой'),
    ).toBeInTheDocument();

    await user.click(submit);
    expect(await screen.findByText('Дата начала не может быть в прошлом')).toBeInTheDocument();
  });

  it('удаляет сезонную цену после подтверждения', async () => {
    const user = userEvent.setup();
    mockGet.mockResolvedValue(seasonalPrices);
    mockDelete.mockResolvedValue(undefined);

    renderManager();
    await screen.findByText('1 янв. 2027 — 10 янв. 2027');

    await user.click(
      screen.getByRole('button', { name: 'Удалить сезонную цену 1 янв. 2027 — 10 янв. 2027' }),
    );

    const confirmDialog = await screen.findByRole('dialog', {
      name: 'Удалить сезонную цену?',
    });
    expect(
      within(confirmDialog).getByText(/1 янв\. 2027 — 10 янв\. 2027/),
    ).toBeInTheDocument();
    expect(within(confirmDialog).getByText(/базовая цена категории/)).toBeInTheDocument();

    await user.click(within(confirmDialog).getByRole('button', { name: 'Удалить' }));

    await waitFor(() => {
      expect(mockDelete).toHaveBeenCalledWith('/owner/seasonal-prices/7');
    });
    expect(await screen.findByText('Сезонная цена удалена')).toBeInTheDocument();
    await waitFor(() => {
      expect(
        screen.queryByRole('dialog', { name: 'Удалить сезонную цену?' }),
      ).not.toBeInTheDocument();
    });
  });

  it('сбрасывает форму при закрытии и повторном открытии панели', async () => {
    const user = userEvent.setup();
    mockGet.mockResolvedValue([]);

    renderWithProviders(<ManagerHarness />);
    await screen.findByText('Сезонные цены не заданы');

    fireEvent.change(screen.getByLabelText(/Дата начала/), {
      target: { value: '2027-04-01' },
    });
    fireEvent.change(screen.getByLabelText(/Цена за ночь/), { target: { value: '9000' } });
    expect(screen.getByLabelText(/Дата начала/)).toHaveValue('2027-04-01');

    await user.click(screen.getByRole('button', { name: 'Закрыть' }));
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: 'Открыть панель' }));
    await screen.findByRole('dialog', { name: 'Сезонные цены — Стандарт' });

    expect(screen.getByLabelText(/Дата начала/)).toHaveValue('');
    expect(screen.getByLabelText(/Цена за ночь/)).toHaveValue(null);
    expect(screen.getByRole('heading', { name: 'Новый период' })).toBeInTheDocument();
  });

  it('возвращает null, если комната не выбрана', () => {
    const { container } = renderWithProviders(
      <SeasonalPricesManager open onClose={vi.fn()} room={null} />,
    );
    expect(container).toBeEmptyDOMElement();
    expect(mockGet).not.toHaveBeenCalled();
  });
});
