import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import {
  ApiError,
  clearToken,
  get as apiGet,
  getToken,
  post as apiPost,
  setToken as persistToken,
} from '../api/client';
import type { AuthResponse, LoginRequest, RegisterRequest, User } from '../types/api';

export const AUTH_USER_STORAGE_KEY = 'stayhub_user';

export interface AuthContextValue {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  isOwner: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (payload: RegisterRequest) => Promise<User>;
  logout: () => void;
  /** Обновляет пользователя в контексте после PATCH /users/me. */
  updateUser: (user: User) => void;
  /** Перезапрашивает GET /auth/me; при 401 очищает сессию и возвращает null. */
  refreshUser: () => Promise<User | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function isAbortError(error: unknown): boolean {
  return (
    (error instanceof DOMException && error.name === 'AbortError') ||
    (error instanceof Error && error.name === 'AbortError')
  );
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTokenState] = useState<string | null>(() => getToken());
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(getToken()));

  useEffect(() => {
    const initialToken = getToken();
    if (!initialToken) {
      setIsLoading(false);
      return;
    }

    let cancelled = false;
    const controller = new AbortController();

    apiGet<User>('/auth/me', undefined, { token: initialToken, signal: controller.signal })
      .then((me) => {
        if (!cancelled) {
          setUser(me);
          setTokenState(initialToken);
        }
      })
      .catch((error: unknown) => {
        if (cancelled || isAbortError(error)) {
          return;
        }
        clearToken();
        setTokenState(null);
        setUser(null);
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, []);

  const applyAuthResponse = useCallback((response: AuthResponse): User => {
    persistToken(response.access_token);
    setTokenState(response.access_token);
    setUser(response.user);
    setIsLoading(false);
    return response.user;
  }, []);

  const login = useCallback(
    async (email: string, password: string): Promise<User> => {
      const payload: LoginRequest = { email, password };
      const response = await apiPost<AuthResponse>('/auth/login', payload, { token: null });
      return applyAuthResponse(response);
    },
    [applyAuthResponse],
  );

  const register = useCallback(
    async (payload: RegisterRequest): Promise<User> => {
      const response = await apiPost<AuthResponse>('/auth/register', payload, { token: null });
      return applyAuthResponse(response);
    },
    [applyAuthResponse],
  );

  const logout = useCallback(() => {
    clearToken();
    setTokenState(null);
    setUser(null);
  }, []);

  const updateUser = useCallback((nextUser: User) => {
    setUser(nextUser);
  }, []);

  const refreshUser = useCallback(async (): Promise<User | null> => {
    const currentToken = getToken();
    if (!currentToken) {
      setTokenState(null);
      setUser(null);
      return null;
    }
    try {
      const me = await apiGet<User>('/auth/me', undefined, { token: currentToken });
      setTokenState(currentToken);
      setUser(me);
      return me;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        clearToken();
        setTokenState(null);
        setUser(null);
      }
      return null;
    }
  }, []);

  const isAuthenticated = Boolean(user && token);
  const isOwner = user?.role === 'owner';

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isLoading,
      isAuthenticated,
      isOwner,
      login,
      register,
      logout,
      updateUser,
      refreshUser,
    }),
    [user, token, isLoading, isAuthenticated, isOwner, login, register, logout, updateUser, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth должен использоваться внутри AuthProvider');
  }
  return context;
}
