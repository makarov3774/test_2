import type {
  Amenity,
  Booking,
  City,
  HotelDetail,
  HotelSearchResponse,
  HotelSummary,
  Review,
  ReviewPage,
  RoomType,
} from '../../../types/api';

export const CHECK_IN = '2027-01-10';
export const CHECK_OUT = '2027-01-13';

export const cities: City[] = [
  { name: 'Москва', country: 'Россия', hotels_count: 42 },
  { name: 'Санкт-Петербург', country: 'Россия', hotels_count: 31 },
  { name: 'Сочи', country: 'Россия', hotels_count: 18 },
];

export const amenities: Amenity[] = [
  { id: 1, code: 'wifi', name: 'Wi-Fi', icon: 'Wifi' },
  { id: 2, code: 'breakfast', name: 'Завтрак', icon: 'Coffee' },
  { id: 3, code: 'pool', name: 'Бассейн', icon: 'Waves' },
];

export const hotel1: HotelSummary = {
  id: 1,
  name: 'Гранд Отель',
  city: 'Москва',
  country: 'Россия',
  address: 'ул. Тверская, 1',
  stars: 5,
  rating: 9.2,
  reviews_count: 120,
  min_price: 5000,
  primary_photo: 'https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=800&q=80',
  amenity_codes: ['wifi', 'breakfast', 'pool', 'spa'],
  is_favorite: false,
  available: true,
};

export const hotel2: HotelSummary = {
  id: 2,
  name: 'Уютный Дом',
  city: 'Санкт-Петербург',
  country: 'Россия',
  address: 'Невский пр., 10',
  stars: 4,
  rating: 8.4,
  reviews_count: 45,
  min_price: 3200,
  primary_photo: null,
  amenity_codes: ['wifi', 'breakfast'],
  is_favorite: true,
  available: true,
};

export const unavailableHotel: HotelSummary = {
  ...hotel2,
  id: 3,
  name: 'Занятый Отель',
  available: false,
};

export const roomStandard: RoomType = {
  id: 101,
  hotel_id: 1,
  name: 'Стандарт',
  description: 'Комфортный номер с двуспальной кроватью.',
  capacity: 2,
  beds: 'Двуспальная кровать',
  size_m2: 24,
  price_per_night: 5000,
  total_units: 5,
  amenities: ['wifi', 'breakfast'],
  available_units: 4,
  total_price: 15000,
};

export const roomLux: RoomType = {
  id: 102,
  hotel_id: 1,
  name: 'Люкс',
  description: 'Просторный номер с видом на город.',
  capacity: 3,
  beds: 'King-size кровать',
  size_m2: 48,
  price_per_night: 9000,
  total_units: 2,
  amenities: ['wifi', 'breakfast', 'pool'],
  available_units: 2,
  total_price: 27000,
};

export const roomUnavailable: RoomType = {
  ...roomStandard,
  id: 103,
  name: 'Эконом',
  available_units: 0,
  total_price: null,
};

export const hotelDetail: HotelDetail = {
  ...hotel1,
  description: 'Роскошный отель в центре Москвы с панорамным видом.',
  photos: [
    {
      id: 1,
      url: 'https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&q=80',
      alt: 'Фасад отеля',
      position: 0,
    },
    {
      id: 2,
      url: 'https://images.unsplash.com/photo-1551882547-ff40c63fe5fa?auto=format&fit=crop&w=800&q=80',
      alt: 'Номер отеля',
      position: 1,
    },
    {
      id: 3,
      url: 'https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=800&q=80',
      alt: 'Бассейн',
      position: 2,
    },
  ],
  amenities,
  room_types: [roomStandard, roomLux],
};

export const review1: Review = {
  id: 11,
  hotel_id: 1,
  user: { id: 5, full_name: 'Мария Иванова' },
  rating: 9.5,
  comment: 'Отличный отель, прекрасный сервис и завтрак.',
  created_at: '2026-12-20T10:00:00Z',
};

export const review2: Review = {
  id: 12,
  hotel_id: 1,
  user: { id: 6, full_name: 'Пётр Сидоров' },
  rating: 8.5,
  comment: 'Второй отзыв гостя о поездке.',
  created_at: '2026-12-18T10:00:00Z',
};

export const reviewPage: ReviewPage = {
  items: [review1],
  total: 1,
  page: 1,
  page_size: 5,
  pages: 1,
};

export const hotelSearchResponse = (
  items: HotelSummary[] = [hotel1, hotel2],
  overrides: Partial<HotelSearchResponse> = {},
): HotelSearchResponse => ({
  items,
  total: items.length,
  page: 1,
  page_size: 12,
  pages: 1,
  ...overrides,
});

export const bookingResponse: Booking = {
  id: 77,
  code: 'SH-123456',
  status: 'confirmed',
  hotel: {
    id: 1,
    name: 'Гранд Отель',
    city: 'Москва',
    address: 'ул. Тверская, 1',
    primary_photo: null,
  },
  room_type: {
    id: 101,
    name: 'Стандарт',
    capacity: 2,
    beds: 'Двуспальная кровать',
  },
  check_in: CHECK_IN,
  check_out: CHECK_OUT,
  nights: 3,
  guests: 3,
  rooms_count: 3,
  price_per_night: 5000,
  total_price: 45000,
  created_at: '2026-12-26T10:00:00Z',
  cancelled_at: null,
  review_id: null,
  can_review: false,
};

export function normalizeText(text: string | null | undefined): string {
  return (text ?? '').replace(/[\u00A0\u202F\u2009]/g, ' ').replace(/\s+/g, ' ').trim();
}
