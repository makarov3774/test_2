import { AMENITIES } from '../../../lib/constants';
import { AmenityIcon } from '../../../lib/amenityIcons';
import { cn } from '../../../lib/utils';
import type { Amenity } from '../../../types/api';

export interface AmenityListProps {
  codes: string[];
  amenities?: Amenity[];
  max?: number;
  size?: 'sm' | 'md';
  className?: string;
}

const NAME_BY_CODE: Record<string, string> = Object.fromEntries(
  AMENITIES.map((item) => [item.code, item.name]),
);

export function getAmenityName(code: string, amenities?: Amenity[]): string {
  const fromApi = amenities?.find((item) => item.code === code);
  return fromApi?.name ?? NAME_BY_CODE[code] ?? code;
}

export function AmenityList({
  codes,
  amenities,
  max,
  size = 'md',
  className,
}: AmenityListProps) {
  const visible = max !== undefined ? codes.slice(0, max) : codes;
  if (visible.length === 0) {
    return null;
  }

  return (
    <ul
      className={cn(
        'amenity-list',
        size === 'sm' && 'amenity-list--sm',
        className,
      )}
      aria-label="Удобства"
    >
      {visible.map((code) => {
        const apiAmenity = amenities?.find((item) => item.code === code);
        return (
          <li key={code} className="amenity-chip">
            <AmenityIcon code={code} icon={apiAmenity?.icon} size={15} />
            <span>{getAmenityName(code, amenities)}</span>
          </li>
        );
      })}
    </ul>
  );
}
