import type { Location } from 'react-router-dom';
import type { Role } from '../../types/api';
import { getSafeRedirectPath } from '../../lib/utils';

interface AuthLocationState {
  from?: {
    pathname?: string;
    search?: string;
    hash?: string;
  };
}

/** Возвращает путь из state.from или query-параметра next (безопасно). */
export function getAuthRedirectTarget(
  location: Location,
  searchParams: URLSearchParams,
  fallback = '/',
): string {
  const state = location.state as AuthLocationState | null;
  const fromState = state?.from?.pathname
    ? `${state.from.pathname}${state.from.search ?? ''}${state.from.hash ?? ''}`
    : undefined;
  const next = searchParams.get('next') ?? fromState;
  return getSafeRedirectPath(next, fallback);
}

export function roleHomePath(role: Role | undefined | null): string {
  return role === 'owner' ? '/owner' : '/';
}
