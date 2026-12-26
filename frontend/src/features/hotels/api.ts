import { apiClient, type QueryParams } from '../../api/client';
import type {
  Amenity,
  Booking,
  BookingCreateRequest,
  City,
  FavoriteState,
  HotelDetail,
  HotelDetailParams,
  HotelSearchResponse,
  HotelSummary,
  PriceQuote,
  ReviewPage,
  SearchParams,
} from '../../types/api';

export const hotelKeys = {
  cities: ['cities'] as const,
  amenities: ['amenities'] as const,
  hotels: (params?: SearchParams) => ['hotels', params ?? {}] as const,
  hotel: (id: number, params?: HotelDetailParams) => ['hotel', id, params ?? {}] as const,
  reviews: (id: number) => ['reviews', id] as const,
  favorites: ['favorites'] as const,
  favoriteIds: ['favorite-ids'] as const,
  bookings: ['bookings'] as const,
};

export function getCities(): Promise<City[]> {
  return apiClient.get<City[]>('/cities');
}

export function getAmenities(): Promise<Amenity[]> {
  return apiClient.get<Amenity[]>('/amenities');
}

export function searchHotels(params: SearchParams): Promise<HotelSearchResponse> {
  const query: QueryParams = {
    city: params.city,
    check_in: params.check_in,
    check_out: params.check_out,
    guests: params.guests,
    min_price: params.min_price,
    max_price: params.max_price,
    min_rating: params.min_rating,
    amenities: params.amenities,
    sort: params.sort,
    page: params.page,
    page_size: params.page_size,
  };
  return apiClient.get<HotelSearchResponse>('/hotels', query);
}

export function getHotel(id: number, params: HotelDetailParams = {}): Promise<HotelDetail> {
  return apiClient.get<HotelDetail>(`/hotels/${id}`, {
    check_in: params.check_in,
    check_out: params.check_out,
    guests: params.guests,
  });
}

export function getHotelReviews(
  hotelId: number,
  page = 1,
  pageSize = 5,
): Promise<ReviewPage> {
  return apiClient.get<ReviewPage>(`/hotels/${hotelId}/reviews`, {
    page,
    page_size: pageSize,
  });
}

export function getFavorites(): Promise<HotelSummary[]> {
  return apiClient.get<HotelSummary[]>('/favorites');
}

export function getFavoriteIds(): Promise<number[]> {
  return apiClient.get<number[]>('/favorites/ids');
}

export function addFavorite(hotelId: number): Promise<FavoriteState> {
  return apiClient.post<FavoriteState>(`/hotels/${hotelId}/favorite`);
}

export function removeFavorite(hotelId: number): Promise<void> {
  return apiClient.delete<void>(`/hotels/${hotelId}/favorite`);
}

export function createBooking(payload: BookingCreateRequest): Promise<Booking> {
  return apiClient.post<Booking>('/bookings', payload);
}

export function getPriceQuote(
  roomTypeId: number,
  params: {
    check_in: string;
    check_out: string;
    rooms_count?: number;
    promo_code?: string | null;
  },
): Promise<PriceQuote> {
  const query: QueryParams = {
    check_in: params.check_in,
    check_out: params.check_out,
  };
  if (params.rooms_count !== undefined) {
    query.rooms_count = params.rooms_count;
  }
  const promoCode = params.promo_code?.trim();
  if (promoCode) {
    query.promo_code = promoCode;
  }
  return apiClient.get<PriceQuote>(`/rooms/${roomTypeId}/price-quote`, query);
}
