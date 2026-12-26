/**
 * TypeScript-типы StayHub API.
 * Зеркало docs/API_CONTRACT.md. Не менять вручную feature-агентами.
 */

/* ===== Перечисления ===== */

export type Role = 'guest' | 'owner';
export type UserRole = Role;
export type BookingStatus = 'confirmed' | 'cancelled';
export type HotelSort = 'popular' | 'price_asc' | 'price_desc' | 'rating_desc';
export type StatsPeriod = 30 | 90 | 365;

/* ===== Общие контейнеры ===== */

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ValidationErrorItem {
  type?: string;
  loc: Array<string | number>;
  msg: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}

/* ===== Пользователи и авторизация ===== */

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: Role;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: 'bearer';
  user: User;
}

/** Синоним AuthResponse из контракта. */
export type TokenResponse = AuthResponse;

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
  phone?: string | null;
  role?: Role;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface ProfileUpdateRequest {
  full_name?: string;
  phone?: string | null;
}

/** Синоним ProfileUpdateRequest (имя из API_CONTRACT.md). */
export type UserUpdateRequest = ProfileUpdateRequest;

/* ===== Справочники ===== */

export interface Amenity {
  id: number;
  code: string;
  name: string;
  icon: string;
}

export interface City {
  name: string;
  country: string;
  hotels_count: number;
}

/* ===== Отели ===== */

export interface HotelPhoto {
  id: number;
  url: string;
  alt: string;
  position: number;
}

/** Синоним HotelPhoto (имя из API_CONTRACT.md). */
export type Photo = HotelPhoto;

export interface RoomType {
  id: number;
  hotel_id: number;
  name: string;
  description: string;
  capacity: number;
  beds: string;
  size_m2: number;
  price_per_night: number;
  total_units: number;
  amenities: string[];
  available_units: number;
  total_price: number | null;
}

/** Синоним RoomType (имя из API_CONTRACT.md). */
export type RoomTypeOut = RoomType;

export interface HotelSummary {
  id: number;
  name: string;
  city: string;
  country: string;
  address: string;
  stars: number;
  rating: number;
  reviews_count: number;
  min_price: number;
  primary_photo: string | null;
  amenity_codes: string[];
  is_favorite: boolean;
  available: boolean;
}

export interface HotelDetail extends HotelSummary {
  description: string;
  photos: HotelPhoto[];
  amenities: Amenity[];
  room_types: RoomType[];
}

export type HotelSearchResponse = Paginated<HotelSummary>;

/* ===== Отзывы ===== */

export interface Review {
  id: number;
  hotel_id: number;
  user: {
    id: number;
    full_name: string;
  };
  rating: number;
  comment: string;
  created_at: string;
}

export type ReviewPage = Paginated<Review>;

/* ===== Избранное ===== */

export interface FavoriteState {
  hotel_id: number;
  is_favorite: boolean;
}

/* ===== Бронирования ===== */

export interface BookingHotelBrief {
  id: number;
  name: string;
  city: string;
  address: string;
  primary_photo: string | null;
}

export interface BookingRoomTypeBrief {
  id: number;
  name: string;
  capacity: number;
  beds: string;
}

export interface Booking {
  id: number;
  code: string;
  status: BookingStatus;
  hotel: BookingHotelBrief;
  room_type: BookingRoomTypeBrief;
  check_in: string;
  check_out: string;
  nights: number;
  guests: number;
  rooms_count: number;
  price_per_night: number;
  total_price: number;
  created_at: string;
  cancelled_at: string | null;
  review_id: number | null;
  can_review: boolean;
}

export interface OwnerBookingGuest {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
}

export interface OwnerBooking extends Booking {
  hotel_id: number;
  room_type_id: number;
  guest: OwnerBookingGuest;
}

export type OwnerBookingPage = Paginated<OwnerBooking>;

/* ===== Кабинет владельца ===== */

export interface OwnerHotelSummary {
  id: number;
  name: string;
  city: string;
  country: string;
  address: string;
  stars: number;
  rating: number;
  reviews_count: number;
  min_price: number;
  primary_photo: string | null;
  room_types_count: number;
  total_units: number;
  active_bookings_count: number;
  created_at: string;
}

export interface RoomBlock {
  id: number;
  room_type_id: number;
  start_date: string;
  end_date: string;
  quantity: number;
  note: string | null;
  created_at: string;
}

export interface RevenueByDay {
  date: string;
  revenue: number;
}

export interface BookingsByStatus {
  status: BookingStatus;
  count: number;
}

export interface OccupancyByHotel {
  hotel_id: number;
  hotel_name: string;
  occupancy_rate: number;
  revenue: number;
  bookings_count: number;
}

export interface TopRoom {
  room_id: number;
  room_name: string;
  hotel_name: string;
  bookings_count: number;
  revenue: number;
}

export interface OwnerStats {
  period_days: number;
  from_date: string;
  to_date: string;
  total_revenue: number;
  revenue_this_month: number;
  bookings_count: number;
  active_bookings_count: number;
  cancelled_bookings_count: number;
  occupancy_rate: number;
  average_rating: number;
  hotels_count: number;
  rooms_count: number;
  revenue_by_day: RevenueByDay[];
  bookings_by_status: BookingsByStatus[];
  occupancy_by_hotel: OccupancyByHotel[];
  top_rooms: TopRoom[];
}

/* ===== Request-типы ===== */

export interface PhotoInput {
  url: string;
  alt?: string;
  position?: number;
}

export interface HotelCreateRequest {
  name: string;
  city: string;
  country?: string;
  address: string;
  stars: number;
  description?: string;
  amenity_codes?: string[];
  photos?: PhotoInput[];
}

export type HotelUpdateRequest = Partial<HotelCreateRequest>;

/** Синоним HotelCreateRequest (имя из API_CONTRACT.md). */
export type OwnerHotelCreateRequest = HotelCreateRequest;

/** Синоним HotelUpdateRequest (имя из API_CONTRACT.md). */
export type OwnerHotelUpdateRequest = HotelUpdateRequest;

export interface RoomTypeCreateRequest {
  name: string;
  description?: string;
  capacity: number;
  beds: string;
  size_m2: number;
  price_per_night: number;
  total_units: number;
  amenities?: string[];
}

export type RoomTypeUpdateRequest = Partial<RoomTypeCreateRequest>;

export interface RoomBlockCreateRequest {
  start_date: string;
  end_date: string;
  quantity: number;
  note?: string | null;
}

export interface BookingCreateRequest {
  room_type_id: number;
  check_in: string;
  check_out: string;
  guests: number;
  rooms_count?: number;
}

export interface ReviewCreateRequest {
  booking_id: number;
  rating: number;
  comment: string;
}

export interface OwnerBookingUpdateRequest {
  status: 'cancelled';
}

/* ===== Query-параметры ===== */

export interface SearchParams {
  city?: string;
  check_in?: string;
  check_out?: string;
  guests?: number;
  min_price?: number;
  max_price?: number;
  min_rating?: number;
  amenities?: string[];
  sort?: HotelSort;
  page?: number;
  page_size?: number;
}

export interface HotelDetailParams {
  check_in?: string;
  check_out?: string;
  guests?: number;
}

export interface ReviewListParams {
  page?: number;
  page_size?: number;
}

export interface BookingListParams {
  status?: BookingStatus;
}

export interface OwnerBookingListParams {
  hotel_id?: number;
  status?: BookingStatus;
  page?: number;
  page_size?: number;
}

export interface RoomBlockListParams {
  from_date?: string;
  to_date?: string;
}

export interface OwnerStatsParams {
  period?: StatsPeriod;
}
