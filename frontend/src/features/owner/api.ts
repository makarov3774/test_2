import { deleteRequest, get, patch, post } from '../../api/client';
import type {
  Amenity,
  BookingStatus,
  HotelDetail,
  OwnerBooking,
  OwnerBookingPage,
  OwnerBookingUpdateRequest,
  OwnerHotelCreateRequest,
  OwnerHotelSummary,
  OwnerHotelUpdateRequest,
  OwnerStats,
  PromoCode,
  PromoCodeCreateRequest,
  PromoCodeUpdateRequest,
  RoomBlock,
  RoomBlockCreateRequest,
  RoomType,
  RoomTypeCreateRequest,
  RoomTypeUpdateRequest,
  SeasonalPrice,
  SeasonalPriceCreateRequest,
  SeasonalPriceUpdateRequest,
  StatsPeriod,
} from '../../types/api';

export const ownerKeys = {
  statsAll: ['owner-stats'] as const,
  stats: (period: StatsPeriod) => ['owner-stats', period] as const,
  hotels: ['owner-hotels'] as const,
  hotel: (id: number) => ['owner-hotel', id] as const,
  bookingsAll: ['owner-bookings'] as const,
  bookings: (params: {
    page: number;
    status?: BookingStatus;
    hotelId?: number;
    pageSize: number;
  }) => ['owner-bookings', params] as const,
  amenities: ['amenities'] as const,
  roomBlocks: (roomId: number) => ['room-blocks', roomId] as const,
  seasonalPrices: (roomId: number) => ['seasonal-prices', roomId] as const,
  promos: (hotelId: number) => ['promos', hotelId] as const,
};

export function fetchOwnerStats(period: StatsPeriod): Promise<OwnerStats> {
  return get<OwnerStats>('/owner/stats', { period });
}

export function fetchOwnerHotels(): Promise<OwnerHotelSummary[]> {
  return get<OwnerHotelSummary[]>('/owner/hotels');
}

export function fetchOwnerHotel(id: number): Promise<HotelDetail> {
  return get<HotelDetail>(`/owner/hotels/${id}`);
}

export function createOwnerHotel(payload: OwnerHotelCreateRequest): Promise<HotelDetail> {
  return post<HotelDetail>('/owner/hotels', payload);
}

export function updateOwnerHotel(
  id: number,
  payload: OwnerHotelUpdateRequest,
): Promise<HotelDetail> {
  return patch<HotelDetail>(`/owner/hotels/${id}`, payload);
}

export function removeOwnerHotel(id: number): Promise<void> {
  return deleteRequest<void>(`/owner/hotels/${id}`);
}

export function createOwnerRoom(
  hotelId: number,
  payload: RoomTypeCreateRequest,
): Promise<RoomType> {
  return post<RoomType>(`/owner/hotels/${hotelId}/rooms`, payload);
}

export function updateOwnerRoom(
  roomId: number,
  payload: RoomTypeUpdateRequest,
): Promise<RoomType> {
  return patch<RoomType>(`/owner/rooms/${roomId}`, payload);
}

export function removeOwnerRoom(roomId: number): Promise<void> {
  return deleteRequest<void>(`/owner/rooms/${roomId}`);
}

export function fetchRoomBlocks(roomId: number): Promise<RoomBlock[]> {
  return get<RoomBlock[]>(`/owner/rooms/${roomId}/blocks`);
}

export function createRoomBlock(
  roomId: number,
  payload: RoomBlockCreateRequest,
): Promise<RoomBlock> {
  return post<RoomBlock>(`/owner/rooms/${roomId}/blocks`, payload);
}

export function removeRoomBlock(blockId: number): Promise<void> {
  return deleteRequest<void>(`/owner/blocks/${blockId}`);
}

export interface OwnerBookingQuery {
  page: number;
  page_size: number;
  status?: BookingStatus;
  hotel_id?: number;
}

export function fetchOwnerBookings(params: OwnerBookingQuery): Promise<OwnerBookingPage> {
  return get<OwnerBookingPage>('/owner/bookings', {
    page: params.page,
    page_size: params.page_size,
    status: params.status,
    hotel_id: params.hotel_id,
  });
}

export function cancelOwnerBooking(
  id: number,
  payload: OwnerBookingUpdateRequest = { status: 'cancelled' },
): Promise<OwnerBooking> {
  return patch<OwnerBooking>(`/owner/bookings/${id}`, payload);
}

export function fetchAmenitiesCatalog(): Promise<Amenity[]> {
  return get<Amenity[]>('/amenities');
}

export function fetchSeasonalPrices(roomId: number): Promise<SeasonalPrice[]> {
  return get<SeasonalPrice[]>(`/owner/rooms/${roomId}/seasonal-prices`);
}

export function createSeasonalPrice(
  roomId: number,
  payload: SeasonalPriceCreateRequest,
): Promise<SeasonalPrice> {
  return post<SeasonalPrice>(`/owner/rooms/${roomId}/seasonal-prices`, payload);
}

export function updateSeasonalPrice(
  id: number,
  payload: SeasonalPriceUpdateRequest,
): Promise<SeasonalPrice> {
  return patch<SeasonalPrice>(`/owner/seasonal-prices/${id}`, payload);
}

export function removeSeasonalPrice(id: number): Promise<void> {
  return deleteRequest<void>(`/owner/seasonal-prices/${id}`);
}

export function fetchPromoCodes(hotelId: number): Promise<PromoCode[]> {
  return get<PromoCode[]>(`/owner/hotels/${hotelId}/promos`);
}

export function createPromoCode(
  hotelId: number,
  payload: PromoCodeCreateRequest,
): Promise<PromoCode> {
  return post<PromoCode>(`/owner/hotels/${hotelId}/promos`, payload);
}

export function updatePromoCode(
  id: number,
  payload: PromoCodeUpdateRequest,
): Promise<PromoCode> {
  return patch<PromoCode>(`/owner/promos/${id}`, payload);
}

export function removePromoCode(id: number): Promise<void> {
  return deleteRequest<void>(`/owner/promos/${id}`);
}
