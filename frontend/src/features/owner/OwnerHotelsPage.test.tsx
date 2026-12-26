import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import { get, post } from '../../api/client';
import type { HotelDetail, OwnerHotelSummary } from '../../types/api';
import { renderWithProviders } from '../../test/render';
import OwnerHotelsPage from '../../pages/owner/OwnerHotelsPage';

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

const hotelSummary: OwnerHotelSummary = {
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
  room_types_count: 4,
  total_units: 17,
  active_bookings_count: 2,
  created_at: '2026-12-01T08:00:00Z',
};

const createdHotel: HotelDetail = {
  id: 42,
  name: 'Новый отель',
  city: 'Казань',
  country: 'Россия',
  address: 'ул. Баумана, 1',
  stars: 5,
  rating: 0,
  reviews_count: 0,
  min_price: 0,
  primary_photo: 'https://example.com/1.jpg',
  amenity_codes: ['wifi'],
  is_favorite: false,
  available: true,
  description: '',
  photos: [{ id: 1, url: 'https://example.com/1.jpg', alt: '', position: 0 }],
  amenities: [{ id: 1, code: 'wifi', name: 'Wi-Fi', icon: 'Wifi' }],
  room_types: [],
};

function LocationProbe() {
  const location = useLocation();
  return <div data-testid="location-path">{location.pathname}</div>;
}

function renderHotelsPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/owner/hotels" element={<OwnerHotelsPage />} />
      <Route
        path="/owner/hotels/:id"
        element={
          <>
            <div>Страница редактирования</div>
            <LocationProbe />
          </>
        }
      />
    </Routes>,
    { route: '/owner/hotels' },
  );
}

describe('OwnerHotelsPage', () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockPost.mockReset();
    mockGet.mockImplementation((path) => {
      if (path === '/owner/hotels') {
        return Promise.resolve([hotelSummary]);
      }
      if (path === '/amenities') {
        return Promise.resolve([
          { id: 1, code: 'wifi', name: 'Wi-Fi', icon: 'Wifi' },
          { id: 2, code: 'breakfast', name: 'Завтрак', icon: 'Coffee' },
        ]);
      }
      return Promise.reject(new Error(`Unexpected GET ${path}`));
    });
  });

  it('показывает список отелей владельца и ведёт на страницу управления', async () => {
    const user = userEvent.setup();
    renderHotelsPage();

    expect(await screen.findByText('Гранд Аврора Москва')).toBeInTheDocument();
    expect(screen.getByText(/Москва, Россия/)).toBeInTheDocument();
    expect(screen.getByText('9,3')).toBeInTheDocument();
    expect(screen.getByText('12 500 ₽')).toBeInTheDocument();
    expect(screen.getByText('Категорий номеров')).toBeInTheDocument();
    expect(screen.getAllByText('4').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('17').length).toBeGreaterThanOrEqual(1);

    await user.click(screen.getByRole('button', { name: 'Управлять' }));
    expect(screen.getByTestId('location-path')).toHaveTextContent('/owner/hotels/1');
  });

  it('открывает форму добавления и валидирует обязательные поля', async () => {
    const user = userEvent.setup();
    renderHotelsPage();
    await screen.findByText('Гранд Аврора Москва');

    await user.click(screen.getByRole('button', { name: 'Добавить отель' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('Добавить отель')).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: 'Создать отель' }));

    expect(within(dialog).getByText('Укажите название отеля')).toBeInTheDocument();
    expect(within(dialog).getByText('Укажите город')).toBeInTheDocument();
    expect(within(dialog).getByText('Укажите адрес')).toBeInTheDocument();
    expect(within(dialog).getByText('Добавьте хотя бы одно фото')).toBeInTheDocument();
    expect(mockPost).not.toHaveBeenCalled();
  });

  it('создаёт отель через POST /owner/hotels и переходит на страницу редактирования', async () => {
    const user = userEvent.setup();
    mockPost.mockResolvedValue(createdHotel);
    renderHotelsPage();
    await screen.findByText('Гранд Аврора Москва');

    await user.click(screen.getByRole('button', { name: 'Добавить отель' }));
    const dialog = await screen.findByRole('dialog');

    await user.type(within(dialog).getByLabelText(/Название отеля/), 'Новый отель');
    await user.selectOptions(within(dialog).getByLabelText(/Звёздность/), '5');
    await user.type(within(dialog).getByLabelText(/Город/), 'Казань');
    await user.type(within(dialog).getByLabelText(/Адрес/), 'ул. Баумана, 1');
    await user.type(
      within(dialog).getByLabelText(/Ссылка на фото 1/),
      'https://example.com/1.jpg',
    );
    await user.click(within(dialog).getByLabelText('Wi-Fi'));
    await user.click(within(dialog).getByRole('button', { name: 'Создать отель' }));

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith('/owner/hotels', {
        name: 'Новый отель',
        description: '',
        city: 'Казань',
        country: 'Россия',
        address: 'ул. Баумана, 1',
        stars: 5,
        amenity_codes: ['wifi'],
        photos: [{ url: 'https://example.com/1.jpg', alt: '', position: 0 }],
      });
    });

    expect(await screen.findByTestId('location-path')).toHaveTextContent('/owner/hotels/42');
  });

  it('показывает EmptyState, если у владельца нет отелей', async () => {
    mockGet.mockImplementation((path) => {
      if (path === '/owner/hotels') {
        return Promise.resolve([]);
      }
      if (path === '/amenities') {
        return Promise.resolve([]);
      }
      return Promise.reject(new Error(`Unexpected GET ${path}`));
    });

    renderHotelsPage();
    expect(await screen.findByText('У вас пока нет отелей')).toBeInTheDocument();
    expect(
      screen.getAllByRole('button', { name: 'Добавить отель' }).length,
    ).toBeGreaterThanOrEqual(2);
  });

  it('показывает ошибку валидации URL фотографии', async () => {
    const user = userEvent.setup();
    renderHotelsPage();
    await screen.findByText('Гранд Аврора Москва');

    await user.click(screen.getByRole('button', { name: 'Добавить отель' }));
    const dialog = await screen.findByRole('dialog');

    await user.type(within(dialog).getByLabelText(/Название отеля/), 'Отель');
    await user.type(within(dialog).getByLabelText(/Город/), 'Сочи');
    await user.type(within(dialog).getByLabelText(/Адрес/), 'ул. Морская, 1');
    await user.type(within(dialog).getByLabelText(/Ссылка на фото 1/), 'not-a-url');
    await user.click(within(dialog).getByRole('button', { name: 'Создать отель' }));

    expect(
      within(dialog).getByText('Укажите корректную ссылку http:// или https://'),
    ).toBeInTheDocument();
    expect(mockPost).not.toHaveBeenCalled();
  });
});
