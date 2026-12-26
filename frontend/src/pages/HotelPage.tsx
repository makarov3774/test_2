import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowDown,
  Building2,
  CalendarCheck,
  MapPin,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { ApiError, getErrorMessage } from '../api/client';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { Price } from '../components/ui/Price';
import { RatingBadge } from '../components/ui/RatingBadge';
import { RatingSummary } from '../features/hotels/components/RatingSummary';
import { Skeleton } from '../components/ui/Skeleton';
import { Stars } from '../components/ui/Stars';
import { pluralize } from '../lib/utils';
import type { RoomType } from '../types/api';
import {
  AmenityList,
  BookingModal,
  FavoriteButton,
  getHotel,
  HotelGallery,
  hotelKeys,
  ReviewsSection,
  RoomTypeCard,
  StayDatesPanel,
} from '../features/hotels';
import { normalizeStay, parseGuests } from '../features/hotels/stay';
import '../features/hotels/hotels.css';

function HotelPageSkeleton() {
  return (
    <div className="page container hotel-page" aria-hidden="true">
      <Skeleton height={380} className="hotel-page__skeleton-gallery" />
      <div className="hotel-page__skeleton-head">
        <Skeleton width={120} height={18} />
        <Skeleton width="60%" height={34} />
        <Skeleton width="40%" height={18} />
      </div>
      <div className="hotel-layout">
        <div className="stack">
          <Skeleton height={110} />
          <Skeleton height={180} />
        </div>
        <Skeleton height={260} />
      </div>
    </div>
  );
}

export default function HotelPage() {
  const { id } = useParams<{ id: string }>();
  const hotelId = Number(id);
  const isValidId = Number.isInteger(hotelId) && hotelId > 0;

  const [searchParams, setSearchParams] = useSearchParams();
  const roomsRef = useRef<HTMLDivElement>(null);
  const [selectedRoom, setSelectedRoom] = useState<RoomType | null>(null);

  const stay = useMemo(
    () =>
      normalizeStay({
        check_in: searchParams.get('check_in'),
        check_out: searchParams.get('check_out'),
        guests: parseGuests(searchParams.get('guests'), 2),
      }),
    [searchParams],
  );

  const hotelQuery = useQuery({
    queryKey: hotelKeys.hotel(hotelId, {
      check_in: stay.check_in,
      check_out: stay.check_out,
      guests: stay.guests,
    }),
    queryFn: () =>
      getHotel(hotelId, {
        check_in: stay.check_in,
        check_out: stay.check_out,
        guests: stay.guests,
      }),
    enabled: isValidId,
  });

  useEffect(() => {
    setSelectedRoom(null);
  }, [hotelId]);

  if (!isValidId) {
    return (
      <div className="page container">
        <EmptyState
          icon={Building2}
          title="Отель не найден"
          description="Возможно, ссылка устарела или отель был удалён."
          action={
            <Link to="/search" className="btn btn--primary">
              К поиску отелей
            </Link>
          }
        />
      </div>
    );
  }

  if (hotelQuery.isLoading) {
    return <HotelPageSkeleton />;
  }

  if (hotelQuery.isError) {
    const isNotFound = hotelQuery.error instanceof ApiError && hotelQuery.error.status === 404;
    return (
      <div className="page container">
        {isNotFound ? (
          <EmptyState
            icon={Building2}
            title="Отель не найден"
            description="Возможно, ссылка устарела или отель был удалён."
            action={
              <Link to="/search" className="btn btn--primary">
                К поиску отелей
              </Link>
            }
          />
        ) : (
          <ErrorState
            title="Не удалось загрузить отель"
            message={getErrorMessage(hotelQuery.error)}
            onRetry={() => hotelQuery.refetch()}
          />
        )}
      </div>
    );
  }

  if (!hotelQuery.data) {
    return null;
  }

  const hotel = hotelQuery.data;
  const nights = Math.max(
    1,
    Math.round(
      (new Date(`${stay.check_out}T00:00:00Z`).getTime() -
        new Date(`${stay.check_in}T00:00:00Z`).getTime()) /
        86_400_000,
    ),
  );

  const handleStayChange = (next: {
    checkIn: string;
    checkOut: string;
    guests: number;
  }) => {
    const params = new URLSearchParams(searchParams);
    params.set('check_in', next.checkIn);
    params.set('check_out', next.checkOut);
    params.set('guests', String(next.guests));
    setSearchParams(params, { replace: true });
  };

  const scrollToRooms = () => {
    roomsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div className="page container hotel-page">
      <HotelGallery photos={hotel.photos} hotelName={hotel.name} />

      <header className="hotel-header">
        <div className="hotel-header__main">
          <div className="hotel-header__badges">
            <Stars rating={hotel.stars} size={16} />
            <Badge variant="neutral">{hotel.city}</Badge>
          </div>
          <h1 className="hotel-header__title">{hotel.name}</h1>
          <p className="hotel-header__address">
            <MapPin size={16} aria-hidden="true" />
            <span>
              {hotel.country}, {hotel.city}, {hotel.address}
            </span>
          </p>
        </div>

        <div className="hotel-header__side">
          <a href="#reviews" className="hotel-header__rating" aria-label="Перейти к отзывам">
            <RatingBadge
              rating={hotel.rating}
              showLabel
              reviewsCount={hotel.reviews_count}
            />
          </a>
          <FavoriteButton
            hotelId={hotel.id}
            initialFavorite={hotel.is_favorite}
            variant="button"
          />
        </div>
      </header>

      <div className="hotel-layout">
        <div className="hotel-content">
          {hotel.description && (
            <section className="hotel-section" aria-labelledby="hotel-description-title">
              <h2 id="hotel-description-title" className="hotel-section__title">
                Описание
              </h2>
              <p className="hotel-description">{hotel.description}</p>
            </section>
          )}

          {hotel.amenities.length > 0 && (
            <section className="hotel-section" aria-labelledby="hotel-amenities-title">
              <h2 id="hotel-amenities-title" className="hotel-section__title">
                Удобства
              </h2>
              <AmenityList
                codes={hotel.amenities.map((amenity) => amenity.code)}
                amenities={hotel.amenities}
                className="hotel-amenities"
              />
            </section>
          )}

          <section
            id="rooms"
            ref={roomsRef}
            className="hotel-section hotel-rooms"
            aria-labelledby="hotel-rooms-title"
          >
            <div className="hotel-section__header">
              <h2 id="hotel-rooms-title" className="hotel-section__title">
                Выберите номер
              </h2>
            </div>
            <div className="hotel-rooms__dates">
              <StayDatesPanel
                checkIn={stay.check_in}
                checkOut={stay.check_out}
                guests={stay.guests}
                onChange={handleStayChange}
                idPrefix="hotel-stay"
              />
            </div>

            {hotel.room_types.length === 0 ? (
              <EmptyState
                icon={Building2}
                title="Нет доступных номеров"
                description="В этом отеле пока не добавлены категории номеров."
              />
            ) : (
              <div className="room-list">
                {hotel.room_types.map((room) => (
                  <RoomTypeCard
                    key={room.id}
                    room={room}
                    nights={nights}
                    guests={stay.guests}
                    onBook={(selected) => setSelectedRoom(selected)}
                  />
                ))}
              </div>
            )}
          </section>

          <ReviewsSection hotelId={hotel.id} />
        </div>

        <aside className="hotel-aside" aria-label="Бронирование">
          <div className="hotel-booking-card">
            <div className="hotel-booking-card__price">
              <span className="hotel-booking-card__price-label">Цены от</span>
              <Price value={hotel.min_price} from perNight size="lg" />
            </div>

            {hotel.rating > 0 && (
              <RatingSummary
                rating={hotel.rating}
                reviewsCount={hotel.reviews_count}
              />
            )}

            <StayDatesPanel
              checkIn={stay.check_in}
              checkOut={stay.check_out}
              guests={stay.guests}
              onChange={handleStayChange}
              idPrefix="hotel-aside-stay"
              className="hotel-booking-card__dates"
            />

            <Button variant="primary" size="lg" block onClick={scrollToRooms}>
              <ArrowDown className="btn__icon" aria-hidden="true" />
              К комнатам
            </Button>

            <ul className="hotel-booking-card__perks">
              <li>
                <CalendarCheck size={16} aria-hidden="true" />
                <span>Бесплатная отмена</span>
              </li>
              <li>
                <ShieldCheck size={16} aria-hidden="true" />
                <span>Безопасное бронирование</span>
              </li>
              <li>
                <Sparkles size={16} aria-hidden="true" />
                <span>{nights} {pluralize(nights, ['ночь', 'ночи', 'ночей'])} проживания</span>
              </li>
            </ul>
          </div>
        </aside>
      </div>

      {selectedRoom && (
        <BookingModal
          key={selectedRoom.id}
          open
          onClose={() => setSelectedRoom(null)}
          hotel={hotel}
          room={selectedRoom}
          checkIn={stay.check_in}
          checkOut={stay.check_out}
          guests={stay.guests}
        />
      )}
    </div>
  );
}
