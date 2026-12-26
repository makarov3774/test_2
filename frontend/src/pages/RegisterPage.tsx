import { useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { Building2, Compass, Hotel, UserPlus } from 'lucide-react';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { Field } from '../components/ui/Field';
import { Input } from '../components/ui/Input';
import { ApiError, getErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { Role } from '../types/api';
import { cn } from '../lib/utils';
import { AuthBrandPanel, REGISTER_BENEFITS } from '../features/auth/AuthBrandPanel';
import { PasswordInput } from '../features/auth/PasswordInput';
import { getAuthRedirectTarget } from '../features/auth/redirect';
import {
  validateEmail,
  validateFullName,
  validatePhone,
  validateRegisterPassword,
} from '../features/auth/validation';
import '../features/auth/auth.css';

interface RegisterFieldErrors {
  fullName?: string | null;
  email?: string | null;
  phone?: string | null;
  password?: string | null;
  confirmPassword?: string | null;
}

const ROLE_OPTIONS: Array<{
  value: Role;
  title: string;
  description: string;
  icon: typeof Compass;
}> = [
  {
    value: 'guest',
    title: 'Я путешествую',
    description: 'Бронируйте отели и оставляйте отзывы',
    icon: Compass,
  },
  {
    value: 'owner',
    title: 'Я владелец отеля',
    description: 'Управляйте отелями, номерами и бронированиями',
    icon: Building2,
  },
];

function resolveRegisterError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 409) {
      if (typeof error.detail === 'string' && error.detail.trim()) {
        return error.detail;
      }
      return 'Пользователь с таким email уже зарегистрирован. Войдите или используйте другой email.';
    }
    return getErrorMessage(error);
  }
  return getErrorMessage(error);
}

export default function RegisterPage() {
  const { register, isAuthenticated, user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [role, setRole] = useState<Role>('guest');
  const [errors, setErrors] = useState<RegisterFieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated) {
    const target =
      user?.role === 'owner' ? '/owner' : getAuthRedirectTarget(location, searchParams, '/');
    return <Navigate to={target} replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors: RegisterFieldErrors = {
      fullName: validateFullName(fullName),
      email: validateEmail(email),
      phone: validatePhone(phone),
      password: validateRegisterPassword(password),
      confirmPassword: !confirmPassword
        ? 'Повторите пароль'
        : password !== confirmPassword
          ? 'Пароли не совпадают'
          : null,
    };
    setErrors(nextErrors);
    setFormError(null);
    if (Object.values(nextErrors).some(Boolean)) {
      return;
    }

    setSubmitting(true);
    try {
      const registered = await register({
        email: email.trim(),
        password,
        full_name: fullName.trim(),
        phone: phone.trim() || undefined,
        role: role === 'guest' ? undefined : role,
      });
      const target =
        registered.role === 'owner'
          ? '/owner'
          : getAuthRedirectTarget(location, searchParams, '/');
      toast.success('Добро пожаловать в StayHub!');
      setSubmitting(false);
      navigate(target, { replace: true });
    } catch (error) {
      setFormError(resolveRegisterError(error));
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page container">
      <div className="auth-split">
        <AuthBrandPanel
          eyebrow="Регистрация"
          title="Присоединяйтесь к StayHub"
          subtitle="Создайте аккаунт путешественника или владельца отеля — и управляйте поездками и бронированиями в одном месте."
          benefits={REGISTER_BENEFITS}
          quote="Добавила отель за вечер и сразу получила первые бронирования от гостей."
          quoteAuthor="Анна, владелица отеля"
        />

        <section className="auth-panel" aria-labelledby="register-title">
          <div className="auth-panel__inner">
            <Link to="/" className="auth-panel__mobile-logo">
              <span className="auth-panel__logo-mark" aria-hidden="true">
                <Hotel size={19} />
              </span>
              <span>
                Stay<span className="auth-panel__logo-accent">Hub</span>
              </span>
            </Link>

            <div className="auth-panel__heading">
              <h1 id="register-title" className="auth-panel__title">
                Регистрация в StayHub
              </h1>
              <p className="auth-panel__subtitle">
                Заполните данные — это займёт меньше минуты.
              </p>
            </div>

            {formError && (
              <Alert variant="error" role="alert">
                {formError}
              </Alert>
            )}

            <form className="auth-form" onSubmit={handleSubmit} noValidate>
              <Field label="Имя и фамилия" error={errors.fullName} required>
                <Input
                  name="full_name"
                  autoComplete="name"
                  placeholder="Иван Петров"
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
                <Field label="Email" error={errors.email} required>
                  <Input
                    type="email"
                    name="email"
                    autoComplete="email"
                    placeholder="name@example.ru"
                    value={email}
                    onChange={(event) => {
                      setEmail(event.target.value);
                      if (errors.email) {
                        setErrors((prev) => ({ ...prev, email: null }));
                      }
                      if (formError) {
                        setFormError(null);
                      }
                    }}
                  />
                </Field>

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
              </div>

              <div className="field-row">
                <Field label="Пароль" error={errors.password} hint="Не менее 8 символов" required>
                  <PasswordInput
                    name="password"
                    autoComplete="new-password"
                    placeholder="Придумайте пароль"
                    value={password}
                    onChange={(event) => {
                      setPassword(event.target.value);
                      if (errors.password) {
                        setErrors((prev) => ({ ...prev, password: null }));
                      }
                      if (formError) {
                        setFormError(null);
                      }
                    }}
                  />
                </Field>

                <Field label="Подтверждение пароля" error={errors.confirmPassword} required>
                  <PasswordInput
                    name="confirm_password"
                    autoComplete="new-password"
                    placeholder="Повторите пароль"
                    value={confirmPassword}
                    onChange={(event) => {
                      setConfirmPassword(event.target.value);
                      if (errors.confirmPassword) {
                        setErrors((prev) => ({ ...prev, confirmPassword: null }));
                      }
                      if (formError) {
                        setFormError(null);
                      }
                    }}
                  />
                </Field>
              </div>

              <fieldset className="auth-roles">
                <legend className="field__label">Кто вы?</legend>
                <div className="auth-roles__grid">
                  {ROLE_OPTIONS.map(({ value, title, description, icon: Icon }) => {
                    const selected = role === value;
                    return (
                      <label
                        key={value}
                        className={cn('auth-role', selected && 'auth-role--selected')}
                      >
                        <input
                          type="radio"
                          name="role"
                          value={value}
                          className="auth-role__input"
                          checked={selected}
                          onChange={() => setRole(value)}
                        />
                        <span className="auth-role__content">
                          <span className="auth-role__title">
                            <Icon size={16} className="auth-role__icon" aria-hidden="true" />
                            {title}
                          </span>
                          <span className="auth-role__desc">{description}</span>
                        </span>
                      </label>
                    );
                  })}
                </div>
              </fieldset>

              <Button
                type="submit"
                variant="primary"
                size="lg"
                block
                loading={submitting}
                icon={UserPlus}
              >
                Зарегистрироваться
              </Button>
            </form>

            <p className="auth-form__footer-link">
              Уже есть аккаунт? <Link to="/login">Войти</Link>
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
