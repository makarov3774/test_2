import {
  Car,
  Coffee,
  Dumbbell,
  Laptop,
  PawPrint,
  Plane,
  ShieldCheck,
  Sparkles,
  Utensils,
  Users,
  WashingMachine,
  Waves,
  Wifi,
  Wind,
  Wine,
  type LucideIcon,
} from 'lucide-react';
import type { CSSProperties } from 'react';
import { cn } from './utils';

/** Маппинг кода удобства → иконка lucide-react. */
export const AMENITY_ICONS: Record<string, LucideIcon> = {
  wifi: Wifi,
  breakfast: Coffee,
  parking: Car,
  pool: Waves,
  spa: Sparkles,
  gym: Dumbbell,
  air_conditioning: Wind,
  restaurant: Utensils,
  bar: Wine,
  pet_friendly: PawPrint,
  airport_shuttle: Plane,
  family_rooms: Users,
  workspace: Laptop,
  laundry: WashingMachine,
  security: ShieldCheck,
};

export const AMENITY_FALLBACK_ICON: LucideIcon = ShieldCheck;

/** Возвращает иконку для кода удобства; при неизвестном коде — fallback (или иконка по имени). */
export function getAmenityIcon(code: string, iconName?: string): LucideIcon {
  const direct = AMENITY_ICONS[code];
  if (direct) {
    return direct;
  }
  if (iconName) {
    const byName = ICONS_BY_NAME[iconName];
    if (byName) {
      return byName;
    }
  }
  return AMENITY_FALLBACK_ICON;
}

const ICONS_BY_NAME: Record<string, LucideIcon> = {
  Wifi,
  Coffee,
  Car,
  Waves,
  Sparkles,
  Dumbbell,
  Wind,
  Utensils,
  Wine,
  PawPrint,
  Plane,
  Users,
  Laptop,
  WashingMachine,
  ShieldCheck,
};

export interface AmenityIconProps {
  code: string;
  /** Имя иконки из API (поле `icon`), используется как запасной вариант. */
  icon?: string;
  size?: number;
  className?: string;
  style?: CSSProperties;
  title?: string;
}

/** Иконка удобства по коду (декоративная либо с доступным названием через title). */
export function AmenityIcon({ code, icon, size = 16, className, style, title }: AmenityIconProps) {
  const Icon = getAmenityIcon(code, icon);
  return (
    <Icon
      aria-hidden={title ? undefined : true}
      aria-label={title}
      role={title ? 'img' : undefined}
      size={size}
      className={cn('amenity-icon', className)}
      style={style}
      strokeWidth={2}
    />
  );
}
