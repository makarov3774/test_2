import type { ReactElement, ReactNode } from 'react';
import { render, type RenderOptions, type RenderResult } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '../context/AuthContext';
import { ThemeProvider } from '../context/ThemeContext';
import { ToastProvider } from '../context/ToastContext';
import type { User } from '../types/api';

export interface TestRenderOptions extends Omit<RenderOptions, 'wrapper'> {
  /** Начальный маршрут MemoryRouter. */
  route?: string;
}

export function createTestQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
        staleTime: 0,
      },
      mutations: {
        retry: false,
      },
    },
  });
}

/**
 * Рендерит UI внутри всех провайдеров приложения (QueryClient, Theme, Toast, Auth, MemoryRouter).
 */
export function renderWithProviders(
  ui: ReactElement,
  { route = '/', ...options }: TestRenderOptions = {},
): RenderResult & { queryClient: QueryClient } {
  const queryClient = createTestQueryClient();

  function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <ToastProvider>
            <AuthProvider>
              <MemoryRouter
                initialEntries={[route]}
                future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
              >
                {children}
              </MemoryRouter>
            </AuthProvider>
          </ToastProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );
  }

  return {
    queryClient,
    ...render(ui, { wrapper: Wrapper, ...options }),
  };
}

/** Минимальный ответ fetch для моков API. */
export function jsonResponse(data: unknown, status = 200): Response {
  const body = status === 204 ? '' : JSON.stringify(data);
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => body,
    json: async () => data,
    headers: {
      get: (name: string) => (name.toLowerCase() === 'content-type' ? 'application/json' : null),
    },
  } as unknown as Response;
}

export const guestUser: User = {
  id: 1,
  email: 'guest@stayhub.ru',
  full_name: 'Иван Петров',
  phone: '+7 900 123-45-67',
  role: 'guest',
  created_at: '2026-12-26T10:30:00Z',
};

export const ownerUser: User = {
  id: 2,
  email: 'owner@stayhub.ru',
  full_name: 'Анна Смирнова',
  phone: null,
  role: 'owner',
  created_at: '2026-12-01T08:00:00Z',
};
