import { useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { Hotel, LogIn, Sparkles } from 'lucide-react';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { Field } from '../components/ui/Field';
import { Input } from '../components/ui/Input';
import { ApiError, getErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { AuthBrandPanel, LOGIN_BENEFITS } from '../features/auth/AuthBrandPanel';
import { PasswordInput } from '../features/auth/PasswordInput';
import { getAuthRedirectTarget, roleHomePath } from '../features/auth/redirect';
import { validateEmail, validateLoginPassword } from '../features/auth/validation';
import '../features/auth/auth.css';

interface LoginFieldErrors {
  email?: string | null;
  password?: string | null;
}

const DEMO_ACCOUNTS = {
  guest: { email: 'guest@stayhub.ru', password: 'Guest123!' },
  owner: { email: 'owner@stayhub.ru', password: 'Owner123!' },
} as const;

function resolveLoginError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) {
      if (typeof error.detail === 'string' && error.detail.trim()) {
        return error.detail;
      }
      return 'Неверный email или пароль. Проверьте данные и попробуйте ещё раз.';
    }
    return getErrorMessage(error);
  }
  return getErrorMessage(error);
}

export default function LoginPage() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<LoginFieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated) {
    return <Navigate to={getAuthRedirectTarget(location, searchParams, '/')} replace />;
  }

  const fillDemo = (account: keyof typeof DEMO_ACCOUNTS) => {
    setEmail(DEMO_ACCOUNTS[account].email);
    setPassword(DEMO_ACCOUNTS[account].password);
    setErrors({});
    setFormError(null);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextErrors: LoginFieldErrors = {
      email: validateEmail(email),
      password: validateLoginPassword(password),
    };
    setErrors(nextErrors);
    setFormError(null);
    if (nextErrors.email || nextErrors.password) {
      return;
    }

    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      const target = getAuthRedirectTarget(location, searchParams, roleHomePath(user.role));
      setSubmitting(false);
      navigate(target, { replace: true });
    } catch (error) {
      setFormError(resolveLoginError(error));
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page container">
      <div className="auth-split">
        <AuthBrandPanel
          eyebrow="Добро пожаловать"
          title="Найдите идеальный отель для поездки"
          subtitle="Войдите в личный кабинет, чтобы управлять бронированиями, оставлять отзывы и возвращаться к любимым отелям."
          benefits={LOGIN_BENEFITS}
          quote="Всё понятно за пару минут: выбрал даты, забронировал номер и получил подтверждение."
          quoteAuthor="Мария, путешественница"
        />

        <section className="auth-panel" aria-labelledby="login-title">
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
              <h1 id="login-title" className="auth-panel__title">
                Вход в StayHub
              </h1>
              <p className="auth-panel__subtitle">
                Рады видеть вас снова. Введите email и пароль от аккаунта.
              </p>
            </div>

            {formError && (
              <Alert variant="error" role="alert">
                {formError}
              </Alert>
            )}

            <form className="auth-form" onSubmit={handleSubmit} noValidate>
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

              <Field label="Пароль" error={errors.password} required>
                <PasswordInput
                  name="password"
                  autoComplete="current-password"
                  placeholder="Введите пароль"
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

              <Button
                type="submit"
                variant="primary"
                size="lg"
                block
                loading={submitting}
                icon={LogIn}
              >
                Войти
              </Button>
            </form>

            <div className="auth-demo">
              <div className="auth-demo__title">
                <Sparkles size={15} aria-hidden="true" />
                Демо-доступ
              </div>
              <p className="auth-demo__hint">
                Нажмите на роль, чтобы подставить демо-данные в форму.
              </p>
              <div className="auth-demo__buttons">
                <Button
                  variant="secondary"
                  size="sm"
                  className="auth-demo__btn"
                  onClick={() => fillDemo('guest')}
                >
                  <span className="auth-demo__role">Гость</span>
                  <span className="auth-demo__cred">guest@stayhub.ru / Guest123!</span>
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  className="auth-demo__btn"
                  onClick={() => fillDemo('owner')}
                >
                  <span className="auth-demo__role">Владелец</span>
                  <span className="auth-demo__cred">owner@stayhub.ru / Owner123!</span>
                </Button>
              </div>
            </div>

            <p className="auth-form__footer-link">
              Нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
