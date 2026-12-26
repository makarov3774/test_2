import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowRight,
  CalendarCheck,
  Headphones,
  MapPin,
  ShieldCheck,
  Sparkles,
  Tag,
  Building2,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../api/client';
import { ErrorState } from '../components/ui/ErrorState';
import { EmptyState } from '../components/ui/EmptyState';
import { Skeleton } from '../components/ui/Skeleton';
import { POPULAR_CITIES } from '../lib/constants';
import { pluralize } from '../lib/utils';
import {
  getCities,
  hotelKeys,
  HotelCard,
  HotelGrid,
  HotelGridSkeleton,
  SearchBar,
  searchHotels,
  SmartImage,
} from '../features/hotels';
import '../features/hotels/hotels.css';

const HERO_BG =
  'https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1800&q=80';

const CITY_IMAGES: Record<string, string> = {
  Москва:
    'https://images.unsplash.com/photo-1520106212299-d99c443e4568?auto=format&fit=crop&w=800&q=80',
  'Санкт-Петербург':
    'https://images.unsplash.com/photo-1551882547-ff40c63fe5fa?auto=format&fit=crop&w=800&q=80',
  Сочи: 'https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=800&q=80',
  Казань:
    'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=800&q=80',
};

const FALLBACK_CITY_IMAGES = Object.values(CITY_IMAGES);

const ADVANTAGES = [
  {
    icon: Tag,
    title: 'Лучшие цены',
    text: 'Прямые цены от отелей и удобный поиск без скрытых комиссий.',
  },
  {
    icon: ShieldCheck,
    title: 'Проверенные отели',
    text: 'Реальные отзывы гостей и честные рейтинги помогут выбрать лучшее.',
  },
  {
    icon: CalendarCheck,
    title: 'Бесплатная отмена',
    text: 'Планы изменились? Отмените подтверждённое бронирование бесплатно.',
  },
  {
    icon: Headphones,
    title: 'Поддержка 24/7',
    text: 'Мы на связи в любое время, чтобы помочь с бронированием.',
  },
] as const;

export default function HomePage() {
  const { isOwner } = useAuth();

  const citiesQuery = useQuery({
    queryKey: hotelKeys.cities,
    queryFn: getCities,
  });

  const popularQuery = useQuery({
    queryKey: hotelKeys.hotels({ sort: 'popular', page_size: 6 }),
    queryFn: () => searchHotels({ sort: 'popular', page_size: 6 }),
  });

  const quickCities =
    citiesQuery.data && citiesQuery.data.length > 0
      ? citiesQuery.data.slice(0, 6).map((city) => city.name)
      : POPULAR_CITIES;

  const cityImage = (name: string, index: number) =>
    CITY_IMAGES[name] ?? FALLBACK_CITY_IMAGES[index % FALLBACK_CITY_IMAGES.length];

  return (
    <div className="home-page">
      <section className="home-hero">
        <div
          className="home-hero__bg"
          style={{ backgroundImage: `url("${HERO_BG}")` }}
          aria-hidden="true"
        />
        <div className="home-hero__overlay" aria-hidden="true" />
        <div className="container home-hero__inner">
          <div className="home-hero__content">
            <span className="home-hero__eyebrow">
              <Sparkles size={15} aria-hidden="true" />
              Путешествия начинаются здесь
            </span>
            <h1 className="home-hero__title">
              Найдите идеальный отель для следующего путешествия
            </h1>
            <p className="home-hero__subtitle">
              Более тысячи проверенных отелей в популярных городах России. Сравнивайте цены,
              читайте отзывы и бронируйте за пару минут.
            </p>

            <SearchBar variant="hero" className="home-hero__search" />

            <div className="home-hero__chips" aria-label="Популярные города">
              <span className="home-hero__chips-label">Популярно:</span>
              {quickCities.map((cityName) => (
                <Link
                  key={cityName}
                  to={`/search?city=${encodeURIComponent(cityName)}`}
                  className="home-hero__chip"
                >
                  <MapPin size={14} aria-hidden="true" />
                  {cityName}
                </Link>
              ))}
            </div>
          </div>
        </div>
      </section>

      <div className="container home-sections">
        <section className="home-section" aria-labelledby="destinations-title">
          <div className="home-section__header">
            <div>
              <h2 id="destinations-title">Популярные направления</h2>
              <p className="home-section__subtitle">
                Города, куда чаще всего отправляются наши гости
              </p>
            </div>
          </div>

          {citiesQuery.isLoading && (
            <div className="destinations-grid" aria-hidden="true">
              {Array.from({ length: 4 }, (_, index) => (
                <Skeleton key={index} height={180} className="destination-card-skeleton" />
              ))}
            </div>
          )}

          {citiesQuery.isError && (
            <ErrorState
              title="Не удалось загрузить направления"
              message={getErrorMessage(citiesQuery.error)}
              onRetry={() => citiesQuery.refetch()}
            />
          )}

          {!citiesQuery.isLoading && !citiesQuery.isError && citiesQuery.data && (
            <div className="destinations-grid">
              {citiesQuery.data.map((city, index) => (
                <Link
                  key={`${city.name}-${city.country}`}
                  to={`/search?city=${encodeURIComponent(city.name)}`}
                  className="destination-card"
                  aria-label={`Отели в городе ${city.name}`}
                >
                  <SmartImage
                    src={cityImage(city.name, index)}
                    alt={city.name}
                    className="destination-card__image"
                  />
                  <span className="destination-card__overlay" aria-hidden="true" />
                  <span className="destination-card__content">
                    <strong className="destination-card__name">{city.name}</strong>
                    <span className="destination-card__meta">
                      {city.country} · {city.hotels_count}{' '}
                      {pluralize(city.hotels_count, ['отель', 'отеля', 'отелей'])}
                    </span>
                  </span>
                  <span className="destination-card__arrow" aria-hidden="true">
                    <ArrowRight size={18} />
                  </span>
                </Link>
              ))}
            </div>
          )}
        </section>

        <section className="home-section" aria-labelledby="popular-hotels-title">
          <div className="home-section__header">
            <div>
              <h2 id="popular-hotels-title">Популярные отели</h2>
              <p className="home-section__subtitle">
                Выбор путешественников с высокими оценками и отзывами
              </p>
            </div>
            <Link to="/search" className="home-section__link">
              Смотреть все отели
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
          </div>

          {popularQuery.isLoading && <HotelGridSkeleton count={6} />}

          {popularQuery.isError && (
            <ErrorState
              title="Не удалось загрузить отели"
              message={getErrorMessage(popularQuery.error)}
              onRetry={() => popularQuery.refetch()}
            />
          )}

          {!popularQuery.isLoading &&
            !popularQuery.isError &&
            popularQuery.data &&
            popularQuery.data.items.length === 0 && (
              <EmptyState
                icon={Building2}
                title="Пока нет отелей"
                description="Загляните позже — мы добавляем новые отели каждый день."
                action={
                  <Link to="/search" className="btn btn--primary">
                    Перейти к поиску
                  </Link>
                }
              />
            )}

          {!popularQuery.isLoading &&
            !popularQuery.isError &&
            popularQuery.data &&
            popularQuery.data.items.length > 0 && (
              <HotelGrid>
                {popularQuery.data.items.map((hotel) => (
                  <HotelCard key={hotel.id} hotel={hotel} />
                ))}
              </HotelGrid>
            )}
        </section>

        <section className="home-section" aria-labelledby="advantages-title">
          <div className="home-section__header">
            <div>
              <h2 id="advantages-title">Почему StayHub</h2>
              <p className="home-section__subtitle">
                Мы делаем поиск и бронирование отелей простым и надёжным
              </p>
            </div>
          </div>
          <div className="advantages-grid">
            {ADVANTAGES.map(({ icon: Icon, title, text }) => (
              <div key={title} className="advantage-card">
                <span className="advantage-card__icon" aria-hidden="true">
                  <Icon size={22} />
                </span>
                <h3 className="advantage-card__title">{title}</h3>
                <p className="advantage-card__text">{text}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="owner-cta" aria-labelledby="owner-cta-title">
          <div className="owner-cta__content">
            <span className="owner-cta__eyebrow">Для владельцев отелей</span>
            <h2 id="owner-cta-title" className="owner-cta__title">
              Разместите свой отель на StayHub
            </h2>
            <p className="owner-cta__text">
              Принимайте бронирования, управляйте категориями номеров и следите за загрузкой в
              удобном кабинете владельца.
            </p>
          </div>
          <Link to={isOwner ? '/owner' : '/register'} className="btn btn--accent btn--lg">
            {isOwner ? 'Перейти в кабинет' : 'Стать владельцем'}
            <ArrowRight className="btn__icon" aria-hidden="true" />
          </Link>
        </section>
      </div>
    </div>
  );
}
