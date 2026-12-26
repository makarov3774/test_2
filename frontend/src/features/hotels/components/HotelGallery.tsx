import { useEffect, useMemo, useState } from 'react';
import { ChevronLeft, ChevronRight, Images } from 'lucide-react';
import { Button } from '../../../components/ui/Button';
import { IconButton } from '../../../components/ui/IconButton';
import { Modal } from '../../../components/ui/Modal';
import { cn } from '../../../lib/utils';
import type { HotelPhoto } from '../../../types/api';
import { SmartImage } from './SmartImage';

export interface HotelGalleryProps {
  photos: HotelPhoto[];
  hotelName: string;
  className?: string;
}

export function HotelGallery({ photos, hotelName, className }: HotelGalleryProps) {
  const sortedPhotos = useMemo(
    () => [...photos].sort((a, b) => a.position - b.position || a.id - b.id),
    [photos],
  );
  const [modalOpen, setModalOpen] = useState(false);
  const [currentIndex, setCurrentIndex] = useState(0);

  useEffect(() => {
    if (currentIndex > sortedPhotos.length - 1) {
      setCurrentIndex(0);
    }
  }, [sortedPhotos.length, currentIndex]);

  const openAt = (index: number) => {
    setCurrentIndex(index);
    setModalOpen(true);
  };

  const goPrev = () => {
    setCurrentIndex((index) =>
      sortedPhotos.length > 0 ? (index - 1 + sortedPhotos.length) % sortedPhotos.length : 0,
    );
  };

  const goNext = () => {
    setCurrentIndex((index) =>
      sortedPhotos.length > 0 ? (index + 1) % sortedPhotos.length : 0,
    );
  };

  const currentPhoto = sortedPhotos[currentIndex];
  const altFor = (photo: HotelPhoto, index: number) =>
    photo.alt || `${hotelName} — фото ${index + 1}`;

  if (sortedPhotos.length === 0) {
    return (
      <div className={cn('hotel-gallery', 'hotel-gallery--empty', className)}>
        <SmartImage src={null} alt={`${hotelName} — нет фотографий`} className="hotel-gallery__single" />
      </div>
    );
  }

  const main = sortedPhotos[0];
  const thumbs = sortedPhotos.slice(1, 5);

  return (
    <div className={cn('hotel-gallery', className)}>
      <div className={cn('hotel-gallery__mosaic', thumbs.length === 0 && 'hotel-gallery__mosaic--single')}>
        <button
          type="button"
          className="hotel-gallery__main"
          onClick={() => openAt(0)}
          aria-label={`Открыть фото 1 из ${sortedPhotos.length}`}
        >
          <SmartImage
            src={main.url}
            alt={altFor(main, 0)}
            loading="eager"
            className="hotel-gallery__image"
          />
        </button>
        {thumbs.length > 0 && (
          <div className="hotel-gallery__thumbs">
            {thumbs.map((photo, index) => (
              <button
                key={photo.id}
                type="button"
                className="hotel-gallery__thumb"
                onClick={() => openAt(index + 1)}
                aria-label={`Открыть фото ${index + 2} из ${sortedPhotos.length}`}
              >
                <SmartImage
                  src={photo.url}
                  alt={altFor(photo, index + 1)}
                  className="hotel-gallery__image"
                />
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="hotel-gallery__strip" aria-label="Фотографии отеля">
        {sortedPhotos.map((photo, index) => (
          <button
            key={photo.id}
            type="button"
            className="hotel-gallery__strip-item"
            onClick={() => openAt(index)}
            aria-label={`Открыть фото ${index + 1} из ${sortedPhotos.length}`}
          >
            <SmartImage
              src={photo.url}
              alt={altFor(photo, index)}
              className="hotel-gallery__image"
            />
          </button>
        ))}
      </div>

      <Button
        variant="secondary"
        size="sm"
        icon={Images}
        className="hotel-gallery__all"
        onClick={() => openAt(0)}
      >
        Все фото ({sortedPhotos.length})
      </Button>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={`Фотографии отеля «${hotelName}»`}
        size="lg"
        className="hotel-gallery-modal"
      >
        {currentPhoto && (
          <div className="hotel-gallery-modal__body">
            <div className="hotel-gallery-modal__stage">
              <IconButton
                icon={ChevronLeft}
                label="Предыдущее фото"
                variant="secondary"
                onClick={goPrev}
                disabled={sortedPhotos.length <= 1}
              />
              <SmartImage
                src={currentPhoto.url}
                alt={altFor(currentPhoto, currentIndex)}
                loading="eager"
                className="hotel-gallery-modal__image"
              />
              <IconButton
                icon={ChevronRight}
                label="Следующее фото"
                variant="secondary"
                onClick={goNext}
                disabled={sortedPhotos.length <= 1}
              />
            </div>
            <span className="hotel-gallery-modal__counter">
              {currentIndex + 1} / {sortedPhotos.length}
            </span>
            <div className="hotel-gallery-modal__thumbs">
              {sortedPhotos.map((photo, index) => (
                <button
                  key={photo.id}
                  type="button"
                  className={cn(
                    'hotel-gallery-modal__thumb',
                    index === currentIndex && 'hotel-gallery-modal__thumb--active',
                  )}
                  onClick={() => setCurrentIndex(index)}
                  aria-label={`Фото ${index + 1}`}
                  aria-current={index === currentIndex ? 'true' : undefined}
                >
                  <SmartImage
                    src={photo.url}
                    alt={altFor(photo, index)}
                    className="hotel-gallery__image"
                  />
                </button>
              ))}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
