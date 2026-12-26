import { Link } from 'react-router-dom';
import { MapPin, WifiOff } from 'lucide-react';
import { Badge } from '../../../components/ui/Badge';
import { Price } from '../../../components/ui/Price';
import { Stars } from '../../../components/ui/Stars';
import { RatingBadge } from '../../../components/ui/RatingBadge';
import { cn } from '../../../lib/utils';
import type { HotelSummary } from '../../../types/api';
import { AmenityList } from './AmenityList';
import { FavoriteButton } from './FavoriteButton';
import { SmartImage } from './SmartImage';

export interface HotelCardProps {
  hotel: HotelSummary;
  /** Query-строка с датами/гостями, которую нужно сохранить в ссылке на отель. */
  searchQuery?: string;
  variant?: 'grid' | 'row';
  className?: string;
  onFavoriteChange?: (isFavorite: boolean) => void;
}

export function HotelCard({
  hotel,
  searchQuery,
  variant = 'grid',
  className,
  onFavoriteChange,
}: HotelCardProps) {
  const href = `/hotels/${hotel.id}${searchQuery ? `?${searchQuery}` : ''}`;
  const unavailable = !hotel.available;

  return (
    <article
      className={cn(
        'hotel-card',
        variant === 'row' ? 'hotel-card--row' : 'hotel-card--grid',
        unavailable && 'hotel-card--unavailable',
        className,
      )}
      data-testid={`hotel-card-${hotel.id}`}
    >
      <Link to={href} className="hotel-card__link" aria-label={`Открыть отель ${hotel.name}`}>
        <div className="hotel-card__media">
          <SmartImage
            src={hotel.primary_photo}
            alt={hotel.primary_photo ? `${hotel.name} — фото отеля` : `${hotel.name} — нет фото`}
            className="hotel-card__photo"
            loading="lazy"
          />
          {unavailable && (
            <Badge variant="danger" className="hotel-card__unavailable-badge" icon={WifiOff}>
              Нет мест на выбранные даты
            </Badge>
          )}
        </div>

        <div className="hotel-card__body">
          <div className="hotel-card__top">
            <div className="hotel-card__heading">
              <Stars rating={hotel.stars} size={14} />
              <h3 className="hotel-card__title">{hotel.name}</h3>
              <p className="hotel-card__location">
                <MapPin size={14} aria-hidden="true" />
                <span>
                  {hotel.city}
                  {hotel.address ? `, ${hotel.address}` : ''}
                </span>
              </p>
            </div>
            <div className="hotel-card__rating">
              <RatingBadge
                rating={hotel.rating}
                showLabel
                reviewsCount={hotel.reviews_count}
                size="sm"
              />
            </div>
          </div>

          <AmenityList
            codes={hotel.amenity_codes}
            max={variant === 'row' ? 4 : 3}
            className="hotel-card__amenities"
          />

          <div className="hotel-card__footer">
            <div className="hotel-card__price">
              <Price value={hotel.min_price} from perNight />
              {unavailable && (
                <span className="hotel-card__price-note">Цена без учёта доступности</span>
              )}
            </div>
            <span className="btn btn--primary btn--sm hotel-card__cta" aria-hidden="true">
              Подробнее
            </span>
          </div>
        </div>
      </Link>

      <div className="hotel-card__favorite">
        <FavoriteButton
          hotelId={hotel.id}
          initialFavorite={hotel.is_favorite}
          onChange={onFavoriteChange}
          variant="icon"
          size="md"
        />
      </div>
    </article>
  );
}
