import type { ValidationErrorItem } from '../types/api';

export const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? '/api/v1';
export const TOKEN_STORAGE_KEY = 'stayhub_token';

export type HttpMethod = 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';

export type QueryPrimitive = string | number | boolean | null | undefined;
export type QueryValue = QueryPrimitive | ReadonlyArray<QueryPrimitive>;
export type QueryParams = Record<string, QueryValue>;

export type ApiErrorDetail = string | ValidationErrorItem[] | null;

const DEFAULT_ERROR_MESSAGES: Record<number, string> = {
  0: 'Не удалось связаться с сервером. Проверьте подключение и попробуйте ещё раз.',
  401: 'Сессия истекла. Войдите снова.',
  403: 'Недостаточно прав для этого действия.',
  404: 'Запрашиваемая информация не найдена.',
  409: 'Не удалось выполнить действие из-за конфликта. Попробуйте ещё раз.',
  422: 'Проверьте правильность заполнения полей.',
  500: 'Ошибка сервера. Попробуйте ещё раз позже.',
};

export class ApiError extends Error {
  readonly status: number;
  readonly detail: ApiErrorDetail;

  constructor(status: number, detail: ApiErrorDetail = null, message?: string) {
    super(message ?? resolveApiErrorMessage(status, detail));
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    Object.setPrototypeOf(this, ApiError.prototype);
  }
}

/** Человекочитаемое сообщение для ошибки API по правилам DESIGN_SYSTEM §8.5. */
export function resolveApiErrorMessage(status: number, detail: ApiErrorDetail = null): string {
  if (typeof detail === 'string' && detail.trim().length > 0) {
    if (status === 422) {
      return detail;
    }
    return detail;
  }
  return DEFAULT_ERROR_MESSAGES[status] ?? 'Что-то пошло не так. Попробуйте ещё раз.';
}

/** Возвращает строку сообщения из любого брошенного значения (ApiError, Error, unknown). */
export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error && error.message.trim().length > 0) {
    return error.message;
  }
  return DEFAULT_ERROR_MESSAGES[0];
}

/* ===== Токен ===== */

function safeStorage(): Storage | null {
  try {
    if (typeof window === 'undefined' || !window.localStorage) {
      return null;
    }
    return window.localStorage;
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  try {
    return safeStorage()?.getItem(TOKEN_STORAGE_KEY) ?? null;
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  try {
    safeStorage()?.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    // localStorage может быть недоступен (приватный режим) — игнорируем.
  }
}

export function clearToken(): void {
  try {
    safeStorage()?.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // игнорируем
  }
}

/* ===== Query string ===== */

/**
 * Собирает query string. Массивы сериализуются как повторяющиеся параметры:
 * `?amenities=wifi&amenities=breakfast`. Пустые/undefined/null значения пропускаются.
 */
export function buildQueryString(params?: QueryParams | null): string {
  if (!params) {
    return '';
  }
  const search = new URLSearchParams();
  for (const [key, rawValue] of Object.entries(params)) {
    if (rawValue === undefined || rawValue === null) {
      continue;
    }
    const values = Array.isArray(rawValue) ? rawValue : [rawValue];
    for (const value of values) {
      if (value === undefined || value === null || value === '') {
        continue;
      }
      search.append(key, String(value));
    }
  }
  return search.toString();
}

/* ===== Запросы ===== */

export interface ApiRequestOptions {
  method?: HttpMethod;
  body?: unknown;
  /** Явный токен; null — запрос без Authorization. Если не задан, берётся из localStorage. */
  token?: string | null;
  signal?: AbortSignal;
  headers?: Record<string, string>;
}

export interface ApiRequestShortOptions {
  token?: string | null;
  signal?: AbortSignal;
  headers?: Record<string, string>;
}

function isAbortError(error: unknown): boolean {
  return (
    (error instanceof DOMException && error.name === 'AbortError') ||
    (error instanceof Error && error.name === 'AbortError')
  );
}

function extractDetail(payload: unknown): ApiErrorDetail {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = (payload as { detail?: unknown }).detail;
    if (typeof detail === 'string') {
      return detail;
    }
    if (Array.isArray(detail)) {
      return detail as ValidationErrorItem[];
    }
  }
  return null;
}

function resolveUrl(path: string): string {
  const base = API_BASE_URL.replace(/\/+$/, '');
  if (/^https?:\/\//i.test(path)) {
    return path;
  }
  return `${base}${path.startsWith('/') ? path : `/${path}`}`;
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, headers } = options;

  const authToken = options.token !== undefined ? options.token : getToken();

  const requestHeaders: Record<string, string> = {
    Accept: 'application/json',
    ...headers,
  };

  if (authToken) {
    requestHeaders.Authorization = `Bearer ${authToken}`;
  }

  let requestBody: BodyInit | undefined;
  if (body !== undefined) {
    if (typeof FormData !== 'undefined' && body instanceof FormData) {
      requestBody = body;
    } else if (typeof body === 'string') {
      requestBody = body;
      requestHeaders['Content-Type'] = requestHeaders['Content-Type'] ?? 'application/json';
    } else {
      requestBody = JSON.stringify(body);
      requestHeaders['Content-Type'] = requestHeaders['Content-Type'] ?? 'application/json';
    }
  }

  let response: Response;
  try {
    response = await fetch(resolveUrl(path), {
      method,
      headers: requestHeaders,
      body: requestBody,
      signal,
    });
  } catch (error) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new ApiError(0, null);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  let rawText = '';
  try {
    rawText = await response.text();
  } catch {
    rawText = '';
  }

  let parsed: unknown = undefined;
  if (rawText.length > 0) {
    try {
      parsed = JSON.parse(rawText);
    } catch {
      parsed = undefined;
    }
  }

  if (!response.ok) {
    const detail = extractDetail(parsed);
    if (detail === null && typeof rawText === 'string' && rawText.length > 0 && rawText.length < 300) {
      const trimmed = rawText.trim();
      if (trimmed && !trimmed.startsWith('<')) {
        throw new ApiError(response.status, trimmed);
      }
    }
    throw new ApiError(response.status, detail);
  }

  return parsed as T;
}

export function get<T>(
  path: string,
  query?: QueryParams | null,
  options: ApiRequestShortOptions = {},
): Promise<T> {
  const qs = buildQueryString(query);
  const url = qs ? `${path}${path.includes('?') ? '&' : '?'}${qs}` : path;
  return apiRequest<T>(url, { ...options, method: 'GET' });
}

export function post<T>(
  path: string,
  body?: unknown,
  options: ApiRequestShortOptions = {},
): Promise<T> {
  return apiRequest<T>(path, { ...options, method: 'POST', body });
}

export function patch<T>(
  path: string,
  body?: unknown,
  options: ApiRequestShortOptions = {},
): Promise<T> {
  return apiRequest<T>(path, { ...options, method: 'PATCH', body });
}

export function deleteRequest<T = void>(
  path: string,
  options: ApiRequestShortOptions = {},
): Promise<T> {
  return apiRequest<T>(path, { ...options, method: 'DELETE' });
}

export { deleteRequest as del };
export { deleteRequest as delete };

/** Удобный объект-клиент: apiClient.get/post/patch/delete. */
export const apiClient = {
  request: apiRequest,
  get,
  post,
  patch,
  delete: deleteRequest,
} as const;
