import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { ApiError, deleteRequest, get, patch, post } from '../../api/client';
import { addDaysISO, todayISO } from '../../lib/format';
import type { HotelDetail, PromoCode, RoomBlock, RoomType, SeasonalPrice } from '../../types/api';
import { renderWithProviders } from '../../test/render';
import OwnerHotelEditPage from '../../pages/owner/OwnerHotelEditPage';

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
  has_seasonal_prices: true,
};

const hotelDetail: HotelDetail = {
  id: 1,
  name: 'Гранд Аврора Москва',
  city: 'Москва',
  country: 'Россия',
  address: 'ул. Тверская, 12',
  stars: 5,
  rating: 9.3,
  reviews_count: 3,
  min_price: 12500,
  primary_photo: 'https://example.com/hotel.jpg',
  amenity_codes: ['wifi'],
  is_favorite: false,
  available: true,
  description: 'Пятизвёздочный отель в центре Москвы',
  photos: [
    {
      id: 1,
      url: 'https://example.com/hotel.jpg',
      alt: 'Гранд Аврора Москва — фасад',
      position: 0,
    },
  ],
  amenities: [
    { id: 1, code: 'wifi', name: 'Wi-Fi', icon: 'Wifi' },
    { id: 2, code: 'breakfast', name: 'Завтрак', icon: 'Coffee' },
  ],
  room_types: [room],
};

const blocks: RoomBlock[] = [
  {
    id: 5,
    room_type_id: 1,
    start_date: '2027-01-10',
    end_date: '2027-01-15',
    quantity: 2,
    note: 'Ремонт на этаже',
    created_at: '2026-12-26T12:00:00Z',
  },
];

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

const promos: PromoCode[] = [
  {
    id: 3,
    hotel_id: 1,
    code: 'AUTUMN15',
    discount_type: 'percent',
    discount_value: 15,
    valid_from: addDaysISO(todayISO(), -1),
    valid_until: addDaysISO(todayISO(), 30),
    max_uses: 100,
    used_count: 2,
    is_active: true,
    created_at: '2026-12-20T10:00:00Z',
    updated_at: '2026-12-20T10:00:00Z',
  },
];

function renderEditPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/owner/hotels/:id" element={<OwnerHotelEditPage />} />
      <Route path="/owner/hotels" element={<div>Список отелей</div>} />
    </Routes>,
    { route: '/owner/hotels/1' },
  );
}

describe('OwnerHotelEditPage', () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockPost.mockReset();
    mockPatch.mockReset();
    mockDelete.mockReset();

    mockGet.mockImplementation((path) => {
      if (path === '/owner/hotels/1') {
        return Promise.resolve(hotelDetail);
      }
      if (path === '/owner/hotels') {
        return Promise.resolve([]);
      }
      if (path === '/amenities') {
        return Promise.resolve(hotelDetail.amenities);
      }
      if (path === '/owner/rooms/1/blocks') {
        return Promise.resolve(blocks);
      }
      if (path === '/owner/rooms/1/seasonal-prices') {
        return Promise.resolve(seasonalPrices);
      }
      if (path === '/owner/hotels/1/promos') {
        return Promise.resolve(promos);
      }
      return Promise.reject(new Error(`Unexpected GET ${path}`));
    });
  });

  it('загружает отель, категории номеров и заполняет форму', async () => {
    renderEditPage();

    expect(await screen.findByRole('heading', { name: 'Гранд Аврора Москва' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Назад к отелям' })).toHaveAttribute(
      'href',
      '/owner/hotels',
    );
    expect(screen.getByDisplayValue('Гранд Аврора Москва')).toBeInTheDocument();
    expect(screen.getByDisplayValue('Пятизвёздочный отель в центре Москвы')).toBeInTheDocument();

    expect(screen.getByText('Категории номеров')).toBeInTheDocument();
    expect(screen.getByText('Стандарт')).toBeInTheDocument();
    expect(screen.getByText('Уютный номер с двуспальной кроватью')).toBeInTheDocument();
    expect(screen.getByText('1 двуспальная кровать')).toBeInTheDocument();
    expect(screen.getByText('24,0 м²')).toBeInTheDocument();
    expect(screen.getAllByText('12 500 ₽').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole('button', { name: 'Добавить категорию' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Доступность' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Сохранить изменения' })).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledWith('/owner/hotels/1');
  });

  it('показывает индикатор сезонных цен, открывает и закрывает менеджер сезонных цен', async () => {
    const user = userEvent.setup();
    renderEditPage();
    await screen.findByRole('heading', { name: 'Гранд Аврора Москва' });

    expect(screen.getByText('Есть сезонные цены')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Сезонные цены' })).toBeInTheDocument();
    expect(mockGet).not.toHaveBeenCalledWith('/owner/rooms/1/seasonal-prices');

    await user.click(screen.getByRole('button', { name: 'Сезонные цены' }));
    const dialog = await screen.findByRole('dialog', { name: 'Сезонные цены — Стандарт' });

    expect(mockGet).toHaveBeenCalledWith('/owner/rooms/1/seasonal-prices');
    expect(await within(dialog).findByText('1 янв. 2027 — 10 янв. 2027')).toBeInTheDocument();
    expect(within(dialog).getByText('15 000 ₽')).toBeInTheDocument();
    expect(within(dialog).getByText('Новогодние праздники')).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Закрыть окно' }));
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Сезонные цены — Стандарт' })).not.toBeInTheDocument();
    });
  });

  it('показывает секцию промокодов и открывает форму добавления промокода', async () => {
    const user = userEvent.setup();
    renderEditPage();
    await screen.findByRole('heading', { name: 'Гранд Аврора Москва' });

    expect(screen.getByRole('heading', { name: 'Промокоды' })).toBeInTheDocument();
    expect(
      screen.getByText(/Удаление промокода не изменяет уже оформленные брони/),
    ).toBeInTheDocument();
    expect(await screen.findByText('AUTUMN15')).toBeInTheDocument();
    expect(screen.getByText('15%')).toBeInTheDocument();
    expect(mockGet).toHaveBeenCalledWith('/owner/hotels/1/promos');

    await user.click(screen.getByRole('button', { name: 'Добавить промокод' }));
    const dialog = await screen.findByRole('dialog', { name: 'Добавить промокод' });
    expect(within(dialog).getByLabelText(/Код промокода/)).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Отмена' }));
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Добавить промокод' })).not.toBeInTheDocument();
    });
  });

  it('сохраняет изменения отеля через PATCH', async () => {
    const user = userEvent.setup();
    const updated = { ...hotelDetail, name: 'Гранд Аврора Обновлённая' };
    mockPatch.mockResolvedValue(updated);

    renderEditPage();
    await screen.findByRole('heading', { name: 'Гранд Аврора Москва' });

    const nameInput = screen.getByLabelText(/Название отеля/);
    await user.clear(nameInput);
    await user.type(nameInput, 'Гранд Аврора Обновлённая');
    await user.click(screen.getByRole('button', { name: 'Сохранить изменения' }));

    await waitFor(() => {
      expect(mockPatch).toHaveBeenCalledWith(
        '/owner/hotels/1',
        expect.objectContaining({
          name: 'Гранд Аврора Обновлённая',
          city: 'Москва',
        }),
      );
    });
  });

  it('добавляет категорию номера через POST /owner/hotels/1/rooms', async () => {
    const user = userEvent.setup();
    const createdRoom: RoomType = {
      id: 2,
      hotel_id: 1,
      name: 'Люкс',
      description: '',
      capacity: 4,
      beds: '2 двуспальные кровати',
      size_m2: 40,
      price_per_night: 25000,
      total_units: 3,
      amenities: ['wifi'],
      available_units: 3,
      total_price: null,
    };
    mockPost.mockResolvedValue(createdRoom);

    renderEditPage();
    await screen.findByRole('heading', { name: 'Гранд Аврора Москва' });

    await user.click(screen.getByRole('button', { name: 'Добавить категорию' }));
    const dialog = await screen.findByRole('dialog');

    await user.type(within(dialog).getByLabelText(/Название категории/), 'Люкс');
    await user.clear(within(dialog).getByLabelText(/Вместимость/));
    await user.type(within(dialog).getByLabelText(/Вместимость/), '4');
    await user.type(within(dialog).getByLabelText(/Кровати/), '2 двуспальные кровати');
    await user.type(within(dialog).getByLabelText(/Площадь/), '40');
    await user.type(within(dialog).getByLabelText(/Цена за ночь/), '25000');
    await user.clear(within(dialog).getByLabelText(/Всего номеров/));
    await user.type(within(dialog).getByLabelText(/Всего номеров/), '3');
    await user.click(within(dialog).getByLabelText('Wi-Fi'));

    await user.click(within(dialog).getByRole('button', { name: 'Создать категорию' }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith(
        '/owner/hotels/1/rooms',
        expect.objectContaining({
          name: 'Люкс',
          capacity: 4,
          beds: '2 двуспальные кровати',
          size_m2: 40,
          price_per_night: 25000,
          total_units: 3,
          amenities: ['wifi'],
        }),
      );
    });

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });
  });

  it('показывает валидацию формы категории номера', async () => {
    const user = userEvent.setup();
    renderEditPage();
    await screen.findByRole('heading', { name: 'Гранд Аврора Москва' });

    await user.click(screen.getByRole('button', { name: 'Добавить категорию' }));
    const dialog = await screen.findByRole('dialog');
    await user.click(within(dialog).getByRole('button', { name: 'Создать категорию' }));

    expect(within(dialog).getByText('Укажите название категории')).toBeInTheDocument();
    expect(within(dialog).getByText('Укажите цену больше 0')).toBeInTheDocument();
    expect(mockPost).not.toHaveBeenCalled();
  });

  it('создаёт блокировку дат и показывает 409 при нехватке номеров', async () => {
    const user = userEvent.setup();
    const today = todayISO();
    const tomorrow = addDaysISO(today, 1);
    const createdBlock: RoomBlock = {
      id: 6,
      room_type_id: 1,
      start_date: today,
      end_date: tomorrow,
      quantity: 2,
      note: 'Ремонт лифта',
      created_at: '2026-12-26T13:00:00Z',
    };
    mockPost.mockResolvedValueOnce(createdBlock).mockRejectedValueOnce(
      new ApiError(409, 'Недостаточно свободных номеров на выбранные даты'),
    );

    renderEditPage();
    await screen.findByRole('heading', { name: 'Гранд Аврора Москва' });

    await user.click(screen.getByRole('button', { name: 'Доступность' }));
    const dialog = await screen.findByRole('dialog', { name: /Блокировки дат/ });

    expect(await within(dialog).findByText('10.01.2027 — 15.01.2027')).toBeInTheDocument();
    expect(within(dialog).getByText('Ремонт на этаже')).toBeInTheDocument();
    expect(
      within(dialog).getByText(/Блокировка уменьшает количество доступных номеров/),
    ).toBeInTheDocument();

    fireEvent.change(within(dialog).getByLabelText(/Дата начала/), {
      target: { value: today },
    });
    fireEvent.change(within(dialog).getByLabelText(/Дата окончания/), {
      target: { value: tomorrow },
    });
    const quantityInput = within(dialog).getByLabelText(/Количество номеров/);
    await user.clear(quantityInput);
    await user.type(quantityInput, '2');
    await user.type(within(dialog).getByLabelText(/Заметка/), 'Ремонт лифта');
    await user.click(within(dialog).getByRole('button', { name: 'Заблокировать даты' }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith('/owner/rooms/1/blocks', {
        start_date: today,
        end_date: tomorrow,
        quantity: 2,
        note: 'Ремонт лифта',
      });
    });

    fireEvent.change(within(dialog).getByLabelText(/Дата начала/), {
      target: { value: today },
    });
    fireEvent.change(within(dialog).getByLabelText(/Дата окончания/), {
      target: { value: tomorrow },
    });
    await user.click(within(dialog).getByRole('button', { name: 'Заблокировать даты' }));

    expect(
      await within(dialog).findByText('Недостаточно доступных номеров для блокировки'),
    ).toBeInTheDocument();
  });

  it('удаляет блокировку после подтверждения', async () => {
    const user = userEvent.setup();
    mockDelete.mockResolvedValue(undefined);

    renderEditPage();
    await screen.findByRole('heading', { name: 'Гранд Аврора Москва' });

    await user.click(screen.getByRole('button', { name: 'Доступность' }));
    const dialog = await screen.findByRole('dialog', { name: /Блокировки дат/ });
    await within(dialog).findByText('10.01.2027 — 15.01.2027');

    await user.click(within(dialog).getByRole('button', { name: /Удалить блокировку/ }));
    const confirmDialog = await screen.findByRole('dialog', { name: 'Удалить блокировку?' });
    await user.click(within(confirmDialog).getByRole('button', { name: 'Удалить' }));

    await waitFor(() => {
      expect(mockDelete).toHaveBeenCalledWith('/owner/blocks/5');
    });
  });

  it('показывает detail 409 при удалении отеля с бронированиями', async () => {
    const user = userEvent.setup();
    mockDelete.mockRejectedValue(
      new ApiError(409, 'Нельзя удалить отель, по которому есть бронирования'),
    );

    renderEditPage();
    await screen.findByRole('heading', { name: 'Гранд Аврора Москва' });

    await user.click(screen.getByRole('button', { name: 'Удалить отель' }));
    const confirmDialog = await screen.findByRole('dialog', { name: 'Удалить отель?' });
    await user.click(within(confirmDialog).getByRole('button', { name: 'Удалить отель' }));

    const messages = await screen.findAllByText(
      'Нельзя удалить отель, по которому есть бронирования',
    );
    expect(messages.length).toBeGreaterThanOrEqual(1);
    expect(mockDelete).toHaveBeenCalledWith('/owner/hotels/1');
  });

  it('показывает состояние 404 для несуществующего отеля', async () => {
    mockGet.mockReset();
    mockGet.mockImplementation((path) => {
      if (path === '/owner/hotels/999') {
        return Promise.reject(new ApiError(404, 'Отель не найден'));
      }
      if (path === '/amenities') {
        return Promise.resolve([]);
      }
      return Promise.reject(new Error(`Unexpected GET ${path}`));
    });

    renderWithProviders(
      <Routes>
        <Route path="/owner/hotels/:id" element={<OwnerHotelEditPage />} />
      </Routes>,
      { route: '/owner/hotels/999' },
    );

    expect(await screen.findByText('Отель не найден')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Назад к отелям' })).toHaveAttribute(
      'href',
      '/owner/hotels',
    );
  });
});
