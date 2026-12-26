export const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateEmail(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return 'Введите email';
  }
  if (!EMAIL_RE.test(trimmed)) {
    return 'Введите корректный email';
  }
  return null;
}

export function validateFullName(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return 'Введите имя и фамилию';
  }
  if (trimmed.length < 2) {
    return 'Имя должно содержать не менее 2 символов';
  }
  return null;
}

export function validateLoginPassword(value: string): string | null {
  if (!value) {
    return 'Введите пароль';
  }
  return null;
}

export function validateRegisterPassword(value: string): string | null {
  if (!value) {
    return 'Введите пароль';
  }
  if (value.length < 8) {
    return 'Пароль должен содержать не менее 8 символов';
  }
  return null;
}

export function validatePhone(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }
  if (!/^[+\d][\d\s().-]{4,19}$/.test(trimmed)) {
    return 'Введите корректный номер телефона';
  }
  return null;
}
