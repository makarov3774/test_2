import { useEffect, useState } from 'react';
import { Building2, ImageOff } from 'lucide-react';
import { cn } from '../../../lib/utils';

export interface SmartImageProps {
  src?: string | null;
  alt: string;
  className?: string;
  fallbackClassName?: string;
  loading?: 'lazy' | 'eager';
  icon?: 'hotel' | 'image';
}

/**
 * Изображение с безопасным fallback-градиентом при ошибке загрузки или отсутствии URL.
 */
export function SmartImage({
  src,
  alt,
  className,
  fallbackClassName,
  loading = 'lazy',
  icon = 'hotel',
}: SmartImageProps) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (!src || failed) {
    const Icon = icon === 'hotel' ? Building2 : ImageOff;
    return (
      <div
        className={cn('smart-image smart-image--fallback', fallbackClassName, className)}
        role="img"
        aria-label={alt}
      >
        <Icon size={30} aria-hidden="true" />
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      loading={loading}
      className={cn('smart-image', className)}
      onError={() => setFailed(true)}
    />
  );
}
