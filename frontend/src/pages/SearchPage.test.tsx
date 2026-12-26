import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes, useLocation } from 'react-router-dom';
import SearchPage from './SearchPage';
import { apiClient, type QueryParams } from '../api/client';
import { renderWithProviders } from '../test/render';
import {
  amenities,
  cities,
  hotel1,
  hotel2,
  hotelSearchResponse,
} from '../features/hotels/__tests__/fixtures';
import type { HotelSearchResponse } from '../types/api';

vi.mock('../api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api/client')>();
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

let hotelsHandler: (query: QueryParams) => HotelSearchResponse | Promise<HotelSearchResponse>;

function hotelQueries(): QueryParams[] {
  return getMock.mock.calls
    .filter(([path]) => path === '/hotels')
    .map(([, query]) => (query ?? {}) as QueryParams);
}

function currentParams(): URLSearchParams {
  return new URLSearchParams(screen.getByTestId('location-search').textContent ?? '');
}

describe('SearchPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    hotelsHandler = (query) =>
      hotelSearchResponse([hotel1, hotel2], {
        total: 15,
        page: Number(query.page ?? 1),
        page_size: 12,
        pages: 2,
      });
    getMock.mockImplementation(async (path, query) => {
      if (path === '/amenities') {
        return amenities as never;
      }
      if (path === '/cities') {
        return cities as never;
      }
      if (path === '/auth/me') {
        return undefined as never;
      }
      if (path === '/hotels') {
        return (await hotelsHandler((query ?? {}) as QueryParams)) as never;
      }
      throw new Error(`Неожиданный GET ${path}`);
    });
  });

  it('показывает результаты и обновляет URL/запрос при выборе рейтинга и удобств, сбрасывая page', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <Routes>
        <Route
          path="/search"
          element={
            <>
              <SearchPage />
              <LocationProbe />
            </>
          }
        />
      </Routes>,
      { route: '/search?city=%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0&sort=price_asc&min_price=1000&page=3' },
    );

    expect(await screen.findByText('Гранд Отель')).toBeInTheDocument();
    expect(screen.getByText('Уютный Дом')).toBeInTheDocument();
    expect(screen.getByText('Найдено 15 отелей')).toBeInTheDocument();

    expect(hotelQueries()[0]).toEqual(
      expect.objectContaining({
        city: 'Москва',
        sort: 'price_asc',
        min_price: 1000,
        page: 3,
      }),
    );

    await user.click(screen.getByRole('radio', { name: '8+', hidden: true }));

    await waitFor(() => {
      expect(currentParams().get('min_rating')).toBe('8');
      expect(currentParams().get('page')).toBeNull();
    });
    expect(currentParams().get('city')).toBe('Москва');
    expect(currentParams().get('sort')).toBe('price_asc');

    await user.click(screen.getByRole('checkbox', { name: 'Wi-Fi', hidden: true }));
    await user.click(screen.getByRole('checkbox', { name: 'Завтрак', hidden: true }));

    await waitFor(() => {
      expect(currentParams().getAll('amenities')).toEqual(['wifi', 'breakfast']);
    });
    expect(currentParams().get('min_rating')).toBe('8');
    expect(currentParams().get('page')).toBeNull();

    await waitFor(() => {
      const lastQuery = hotelQueries().at(-1);
      expect(lastQuery).toEqual(
        expect.objectContaining({
          city: 'Москва',
          sort: 'price_asc',
          min_price: 1000,
          min_rating: 8,
          amenities: ['wifi', 'breakfast'],
          page: 1,
        }),
      );
    });
  });

  it('меняет сортировку через select, сохраняет фильтры и сбрасывает страницу', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <Routes>
        <Route
          path="/search"
          element={
            <>
              <SearchPage />
              <LocationProbe />
            </>
          }
        />
      </Routes>,
      { route: '/search?city=%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0&page=2&min_rating=8&amenities=pool' },
    );

    expect(await screen.findByText('Гранд Отель')).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('Сортировка'), 'price_asc');

    await waitFor(() => {
      expect(currentParams().get('sort')).toBe('price_asc');
      expect(currentParams().get('page')).toBeNull();
    });
    expect(currentParams().get('city')).toBe('Москва');
    expect(currentParams().get('min_rating')).toBe('8');
    expect(currentParams().getAll('amenities')).toEqual(['pool']);

    await waitFor(() => {
      expect(hotelQueries().at(-1)).toEqual(
        expect.objectContaining({
          city: 'Москва',
          min_rating: 8,
          amenities: ['pool'],
          sort: 'price_asc',
          page: 1,
        }),
      );
    });
  });

  it('показывает EmptyState «Ничего не найдено» и сбрасывает фильтры', async () => {
    hotelsHandler = (query) =>
      hotelSearchResponse([], {
        total: 0,
        page: Number(query.page ?? 1),
        page_size: 12,
        pages: 0,
      });
    const user = userEvent.setup();

    renderWithProviders(
      <Routes>
        <Route
          path="/search"
          element={
            <>
              <SearchPage />
              <LocationProbe />
            </>
          }
        />
      </Routes>,
      {
        route: '/search?city=%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0&min_price=1000&min_rating=9&amenities=wifi&page=2',
      },
    );

    expect(await screen.findByText('Ничего не найдено')).toBeInTheDocument();
    expect(screen.getByText('Найдено 0 отелей')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Сбросить фильтры' }));

    await waitFor(() => {
      expect(currentParams().get('min_price')).toBeNull();
      expect(currentParams().get('min_rating')).toBeNull();
      expect(currentParams().get('amenities')).toBeNull();
      expect(currentParams().get('page')).toBeNull();
    });
    expect(currentParams().get('city')).toBe('Москва');

    await waitFor(() => {
      const lastQuery = hotelQueries().at(-1);
      expect(lastQuery).toEqual(expect.objectContaining({ city: 'Москва', page: 1 }));
      expect(lastQuery?.min_price).toBeUndefined();
      expect(lastQuery?.min_rating).toBeUndefined();
      expect(lastQuery?.amenities).toBeUndefined();
    });
  });

  it('переключает страницы пагинации, сохраняя фильтры в URL и запросе', async () => {
    hotelsHandler = (query) =>
      hotelSearchResponse(query.page === 2 ? [hotel2] : [hotel1, hotel2], {
        total: 25,
        page: Number(query.page ?? 1),
        page_size: 12,
        pages: 3,
      });
    const user = userEvent.setup();

    renderWithProviders(
      <Routes>
        <Route
          path="/search"
          element={
            <>
              <SearchPage />
              <LocationProbe />
            </>
          }
        />
      </Routes>,
      { route: '/search?city=%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0&min_rating=8&amenities=wifi' },
    );

    expect(await screen.findByText('Гранд Отель')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Следующая страница' }));

    await waitFor(() => {
      expect(currentParams().get('page')).toBe('2');
    });
    expect(currentParams().get('city')).toBe('Москва');
    expect(currentParams().get('min_rating')).toBe('8');
    expect(currentParams().getAll('amenities')).toEqual(['wifi']);

    expect(await screen.findByText('Уютный Дом')).toBeInTheDocument();
    expect(screen.getByText('Найдено 25 отелей')).toBeInTheDocument();
    await waitFor(() => {
      expect(hotelQueries().at(-1)).toEqual(
        expect.objectContaining({
          city: 'Москва',
          min_rating: 8,
          amenities: ['wifi'],
          page: 2,
        }),
      );
    });
  });

  it('открывает мобильные фильтры в Modal и применяет удобства из него', async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <Routes>
        <Route
          path="/search"
          element={
            <>
              <SearchPage />
              <LocationProbe />
            </>
          }
        />
      </Routes>,
      { route: '/search' },
    );

    expect(await screen.findByText('Гранд Отель')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Фильтры' }));
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByText('Цена за ночь, ₽')).toBeInTheDocument();

    await user.click(within(dialog).getByRole('checkbox', { name: 'Wi-Fi' }));

    await waitFor(() => {
      expect(currentParams().getAll('amenities')).toEqual(['wifi']);
    });

    await user.click(within(dialog).getByRole('button', { name: 'Показать результаты' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});
