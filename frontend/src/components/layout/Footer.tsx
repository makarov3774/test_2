import { Link } from 'react-router-dom';
import { Hotel, Mail } from 'lucide-react';

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="container">
        <div className="footer__grid">
          <div>
            <Link to="/" className="logo" aria-label="StayHub — на главную">
              <span className="logo__mark" aria-hidden="true">
                <Hotel size={20} strokeWidth={2.2} />
              </span>
              <span>
                Stay<span className="logo__accent">Hub</span>
              </span>
            </Link>
            <p className="footer__brand-text">
              Помогаем находить проверенные отели по России: честные цены, понятные условия и
              бесплатная отмена бронирования.
            </p>
          </div>

          <div>
            <h2 className="footer__heading">Гостям</h2>
            <nav className="footer__links" aria-label="Разделы для гостей">
              <Link to="/search" className="footer__link">
                Поиск отелей
              </Link>
              <Link to="/favorites" className="footer__link">
                Избранное
              </Link>
              <Link to="/account/bookings" className="footer__link">
                Мои бронирования
              </Link>
            </nav>
          </div>

          <div>
            <h2 className="footer__heading">Владельцам</h2>
            <nav className="footer__links" aria-label="Разделы для владельцев">
              <Link to="/owner" className="footer__link">
                Кабинет владельца
              </Link>
              <Link to="/register" className="footer__link">
                Стать владельцем
              </Link>
            </nav>
          </div>

          <div>
            <h2 className="footer__heading">О сервисе</h2>
            <nav className="footer__links" aria-label="О сервисе">
              <Link to="/#destinations" className="footer__link">
                Популярные направления
              </Link>
              <Link to="/#why" className="footer__link">
                Почему StayHub
              </Link>
              <a href="mailto:hello@stayhub.ru" className="footer__link">
                <Mail size={15} aria-hidden="true" />
                Поддержка
              </a>
            </nav>
          </div>
        </div>

        <div className="footer__bottom">
          <span>© 2026 StayHub. Все права защищены.</span>
          <span>Цены указаны в рублях за номер в сутки.</span>
        </div>
      </div>
    </footer>
  );
}
