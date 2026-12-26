import { Link } from 'react-router-dom';
import {
  CalendarCheck,
  Hotel,
  ShieldCheck,
  Sparkles,
  type LucideIcon,
} from 'lucide-react';
import { Badge } from '../../components/ui/Badge';

export interface AuthBrandBenefit {
  icon: LucideIcon;
  text: string;
}

export interface AuthBrandPanelProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  benefits: AuthBrandBenefit[];
  quote: string;
  quoteAuthor: string;
}

export function AuthBrandPanel({
  eyebrow,
  title,
  subtitle,
  benefits,
  quote,
  quoteAuthor,
}: AuthBrandPanelProps) {
  return (
    <aside className="auth-brand" aria-label="О сервисе StayHub">
      <div className="auth-brand__orb auth-brand__orb--one" aria-hidden="true" />
      <div className="auth-brand__orb auth-brand__orb--two" aria-hidden="true" />

      <Link to="/" className="auth-brand__logo">
        <span className="auth-brand__mark" aria-hidden="true">
          <Hotel size={22} />
        </span>
        <span>
          Stay<span className="auth-brand__logo-accent">Hub</span>
        </span>
      </Link>

      <div className="auth-brand__body">
        <Badge variant="primary" className="auth-brand__eyebrow">
          <Sparkles size={13} aria-hidden="true" />
          {eyebrow}
        </Badge>
        <h2 className="auth-brand__title">{title}</h2>
        <p className="auth-brand__subtitle">{subtitle}</p>

        <ul className="auth-brand__benefits">
          {benefits.map(({ icon: Icon, text }) => (
            <li key={text} className="auth-brand__benefit">
              <span className="auth-brand__benefit-icon" aria-hidden="true">
                <Icon size={18} />
              </span>
              <span>{text}</span>
            </li>
          ))}
        </ul>
      </div>

      <blockquote className="auth-brand__quote">
        <p>«{quote}»</p>
        <footer>{quoteAuthor}</footer>
      </blockquote>
    </aside>
  );
}

export const LOGIN_BENEFITS: AuthBrandBenefit[] = [
  { icon: CalendarCheck, text: 'Бесплатная отмена бронирования' },
  { icon: ShieldCheck, text: 'Проверенные отели и честные отзывы' },
  { icon: Sparkles, text: 'Все поездки и брони — в одном кабинете' },
];

export const REGISTER_BENEFITS: AuthBrandBenefit[] = [
  { icon: CalendarCheck, text: 'Бронируйте номера за пару минут' },
  { icon: ShieldCheck, text: 'Управляйте отелями и категориями номеров' },
  { icon: Sparkles, text: 'Следите за отзывами и загрузкой' },
];
