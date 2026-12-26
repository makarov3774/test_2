import { BedDouble, Ruler, Users } from 'lucide-react';
import { Button } from '../../../components/ui/Button';
import { Badge } from '../../../components/ui/Badge';
import { Price } from '../../../components/ui/Price';
import { formatCurrency } from '../../../lib/format';
import { cn, pluralize } from '../../../lib/utils';
import type { RoomType } from '../../../types/api';
import { AmenityList } from './AmenityList';

export interface RoomTypeCardProps {
  room: RoomType;
  nights: number;
  guests: number;
  amenityNames?: Record<string, string>;
  onBook: (room: RoomType) => void;
  className?: string;
}

export function RoomTypeCard({
  room,
  nights,
  guests,
  onBook,
  className,
}: RoomTypeCardProps) {
  const requiredRooms = Math.max(1, Math.ceil(guests / Math.max(1, room.capacity)));
  const available = room.available_units;
  const canBook = available >= requiredRooms && available > 0;
  const hasAveragePrice =
    typeof room.average_price_per_night === 'number' &&
    Number.isFinite(room.average_price_per_night);
  const useAveragePrice = hasAveragePrice && nights > 0;
  const displayPrice = useAveragePrice ? room.average_price_per_night! : room.price_per_night;
  const hasSeasonalPrices = Boolean(room.has_seasonal_prices);
  const seasonalApplied = hasSeasonalPrices && useAveragePrice;
  const totalPrice =
    room.total_price ??
    (nights > 0 ? displayPrice * nights * requiredRooms : null);

  let availabilityHint: string | null = null;
  if (available <= 0) {
    availabilityHint = 'Нет свободных номеров на выбранные даты';
  } else if (!canBook) {
    availabilityHint = `Недостаточно номеров для размещения ${guests} ${pluralize(guests, ['гость', 'гостя', 'гостей'])} — свободно ${available}`;
  }

  return (
    <article
      className={cn('room-card', !canBook && 'room-card--unavailable', className)}
      aria-labelledby={`room-title-${room.id}`}
    >
      <div className="room-card__info">
        <div className="room-card__head">
          <div>
            <h3 id={`room-title-${room.id}`} className="room-card__title">
              {room.name}
            </h3>
            {room.description && <p className="room-card__description">{room.description}</p>}
          </div>
          {available > 0 ? (
            <Badge variant="success">
              Свободно {available} {pluralize(available, ['номер', 'номера', 'номеров'])}
            </Badge>
          ) : (
            <Badge variant="danger">Нет свободных номеров</Badge>
          )}
        </div>

        <ul className="room-card__features" aria-label="Характеристики номера">
          <li>
            <Users size={16} aria-hidden="true" />
            <span>До {room.capacity} {pluralize(room.capacity, ['гость', 'гостя', 'гостей'])}</span>
          </li>
          <li>
            <BedDouble size={16} aria-hidden="true" />
            <span>{room.beds}</span>
          </li>
          <li>
            <Ruler size={16} aria-hidden="true" />
            <span>{room.size_m2} м²</span>
          </li>
        </ul>

        {room.amenities.length > 0 && (
          <AmenityList codes={room.amenities} max={6} size="sm" className="room-card__amenities" />
        )}

        {availabilityHint && (
          <p className="room-card__hint" role="status">
            {availabilityHint}
          </p>
        )}
      </div>

      <div className="room-card__aside">
        <div className="room-card__price">
          <Price value={displayPrice} perNight />
          {hasSeasonalPrices && (
            <Badge
              variant={seasonalApplied ? 'accent' : 'neutral'}
              className="room-card__seasonal-badge"
            >
              {seasonalApplied ? 'Сезонные цены' : 'Есть сезонные цены'}
            </Badge>
          )}
          {seasonalApplied && displayPrice !== room.price_per_night && (
            <span className="room-card__base-price">
              Базовая: {formatCurrency(room.price_per_night)}
            </span>
          )}
        </div>
        {totalPrice !== null && nights > 0 && (
          <div className="room-card__total">
            <span>
              Итого за {nights} {pluralize(nights, ['ночь', 'ночи', 'ночей'])}
            </span>
            <strong>{formatCurrency(totalPrice)}</strong>
          </div>
        )}
        <Button
          variant="primary"
          block
          disabled={!canBook}
          onClick={() => onBook(room)}
          className="room-card__book"
        >
          Забронировать
        </Button>
      </div>
    </article>
  );
}
