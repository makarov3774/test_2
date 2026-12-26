import { useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  Building2,
  CalendarDays,
  Heart,
  Mail,
  Save,
  ShieldCheck,
} from 'lucide-react';
import { apiClient, getErrorMessage } from '../api/client';
import { AccountNav } from '../components/layout/AccountNav';
import { Alert } from '../components/ui/Alert';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { Field } from '../components/ui/Field';
import { Input } from '../components/ui/Input';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { User } from '../types/api';
import { formatDate } from '../lib/format';
import { getInitials } from '../lib/utils';
import { validateFullName, validatePhone } from '../features/auth/validation';
import '../features/bookings/bookings.css';

interface AccountFieldErrors {
  fullName?: string | null;
  phone?: string | null;
}

export default function AccountPage() {
  const { user, updateUser, isOwner } = useAuth();
  const toast = useToast();

  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [phone, setPhone] = useState(user?.phone ?? '');
  const [errors, setErrors] = useState<AccountFieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      setPhone(user.phone ?? '');
    }
  }, [user]);

  if (!user) {
    return null;
  }

  const roleLabel = user.role === 'owner' ? 'Владелец отеля' : 'Гость';
  const initials = getInitials(user.full_name) || 'SH';

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors: AccountFieldErrors = {
      fullName: validateFullName(fullName),
      phone: validatePhone(phone),
    };
    setErrors(nextErrors);
    setFormError(null);
    if (nextErrors.fullName || nextErrors.phone) {
      return;
    }

    setSaving(true);
    try {
      const updated = await apiClient.patch<User>('/users/me', {
        full_name: fullName.trim(),
        phone: phone.trim() || null,
      });
      updateUser(updated);
      setFullName(updated.full_name);
      setPhone(updated.phone ?? '');
      toast.success('Изменения сохранены');
    } catch (error) {
      setFormError(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="page container account-page">
      <div className="account-page__head">
        <span className="account-page__eyebrow">Кабинет</span>
        <h1 className="account-page__title">Личный кабинет</h1>
        <p className="account-page__subtitle">
          Управляйте личными данными, смотрите бронирования и сохраняйте любимые отели.
        </p>
      </div>

      <AccountNav />

      <div className="account-grid">
        <div className="account-main">
          <Card className="profile-card">
            <div className="profile-card__top">
              <div className="profile-card__avatar" aria-hidden="true">
                {initials}
              </div>
              <div className="profile-card__info">
                <div className="profile-card__name-row">
                  <h2 className="profile-card__name">{user.full_name}</h2>
                  <Badge variant={user.role === 'owner' ? 'primary' : 'neutral'} size="lg">
                    {roleLabel}
                  </Badge>
                </div>
                <p className="profile-card__email">
                  <Mail aria-hidden="true" />
                  <span>{user.email}</span>
                </p>
                <p className="profile-card__meta">
                  <CalendarDays aria-hidden="true" />
                  <span>На StayHub с {formatDate(user.created_at)}</span>
                </p>
              </div>
            </div>
          </Card>

          <Card className="profile-edit-card">
            <div className="card__header">
              <h2 className="card__title">Личные данные</h2>
              <p className="profile-edit-card__hint">
                Обновите имя и телефон — они помогут нам связаться с вами по бронированию.
              </p>
            </div>

            {formError && (
              <Alert variant="error" role="alert" className="bookings-action-error">
                {formError}
              </Alert>
            )}

            <form className="account-form" onSubmit={handleSubmit} noValidate>
              <Field label="Имя и фамилия" error={errors.fullName} required>
                <Input
                  name="full_name"
                  autoComplete="name"
                  value={fullName}
                  onChange={(event) => {
                    setFullName(event.target.value);
                    if (errors.fullName) {
                      setErrors((prev) => ({ ...prev, fullName: null }));
                    }
                    if (formError) {
                      setFormError(null);
                    }
                  }}
                />
              </Field>

              <div className="field-row">
                <Field label="Телефон (необязательно)" error={errors.phone}>
                  <Input
                    type="tel"
                    name="phone"
                    autoComplete="tel"
                    placeholder="+7 900 000-00-00"
                    value={phone}
                    onChange={(event) => {
                      setPhone(event.target.value);
                      if (errors.phone) {
                        setErrors((prev) => ({ ...prev, phone: null }));
                      }
                    }}
                  />
                </Field>

                <Field label="Email">
                  <Input
                    type="email"
                    name="email"
                    value={user.email}
                    readOnly
                    aria-readonly="true"
                  />
                </Field>
              </div>

              <Field label="Роль аккаунта">
                <Input name="role" value={roleLabel} readOnly aria-readonly="true" />
              </Field>

              <div className="account-form__actions">
                <Button
                  type="submit"
                  variant="primary"
                  icon={Save}
                  loading={saving}
                >
                  Сохранить изменения
                </Button>
              </div>
            </form>
          </Card>
        </div>

        <aside className="account-side">
          <Card className="quick-links-card">
            <h2 className="quick-links-card__title">Быстрые переходы</h2>
            <nav className="quick-links" aria-label="Быстрые ссылки кабинета">
              <Link to="/account/bookings" className="quick-link">
                <span className="quick-link__icon" aria-hidden="true">
                  <CalendarDays size={18} />
                </span>
                <span className="quick-link__text">
                  <span className="quick-link__title">Мои бронирования</span>
                  <span className="quick-link__desc">Предстоящие и прошлые поездки</span>
                </span>
              </Link>

              <Link to="/favorites" className="quick-link">
                <span className="quick-link__icon" aria-hidden="true">
                  <Heart size={18} />
                </span>
                <span className="quick-link__text">
                  <span className="quick-link__title">Избранное</span>
                  <span className="quick-link__desc">Отели, которые вы сохранили</span>
                </span>
              </Link>

              {isOwner && (
                <Link to="/owner" className="quick-link">
                  <span className="quick-link__icon" aria-hidden="true">
                    <Building2 size={18} />
                  </span>
                  <span className="quick-link__text">
                    <span className="quick-link__title">Панель владельца</span>
                    <span className="quick-link__desc">Отели, номера и статистика</span>
                  </span>
                </Link>
              )}
            </nav>
          </Card>

          <Card className="account-tip">
            <span className="account-tip__icon" aria-hidden="true">
              <ShieldCheck size={20} />
            </span>
            <h3 className="account-tip__title">Данные под защитой</h3>
            <p className="account-tip__text">
              Email и роль аккаунта нельзя изменить самостоятельно. Если нужна помощь, обратитесь
              в поддержку StayHub.
            </p>
          </Card>
        </aside>
      </div>
    </div>
  );
}
