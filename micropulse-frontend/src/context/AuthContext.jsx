import { createContext, useState, useEffect, useCallback, useContext } from 'react';
import { getMe } from '../api/auth';

// ── Create context ────────────────────────────────────────────
export const AuthContext = createContext(null);

// ── Provider ──────────────────────────────────────────────────
export function AuthProvider({ children }) {
  const [user,          setUser]          = useState(null);
  const [token,         setToken]         = useState(() => localStorage.getItem('token') || null);
  const [isLoading,     setIsLoading]     = useState(true);   // true while verifying token on mount
  const [isAuthenticated, setIsAuthenticated] = useState(false);

  // ── On mount — verify stored token ───────────────────────
  useEffect(() => {
    const initAuth = async () => {
      const storedToken = localStorage.getItem('token');
      if (!storedToken) {
        setIsLoading(false);
        return;
      }
      try {
        const userData = await getMe();   // uses token via axios interceptor
        setUser(userData);
        setToken(storedToken);
        setIsAuthenticated(true);
      } catch {
        // Token expired or invalid — clear everything
        localStorage.removeItem('token');
        localStorage.removeItem('user');
        setUser(null);
        setToken(null);
        setIsAuthenticated(false);
      } finally {
        setIsLoading(false);
      }
    };
    initAuth();
  }, []);

  // ── loginAction — call after successful login/register ───
  const loginAction = useCallback((accessToken, userData) => {
    localStorage.setItem('token', accessToken);
    localStorage.setItem('user', JSON.stringify(userData));
    setToken(accessToken);
    setUser(userData);
    setIsAuthenticated(true);
  }, []);

  // ── logout — clears everything, redirect to /login ───────
  // ✅ THIS is where logout lives. Import it via useContext(AuthContext).
  const logout = useCallback(() => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    setToken(null);
    setUser(null);
    setIsAuthenticated(false);
    // Hard redirect so all state is fully reset
    window.location.href = '/login';
  }, []);

  const value = {
    user,
    setUser,
    token,
    isLoading,
    isAuthenticated,
    loginAction,
    login: loginAction,   // alias so LoginPage/RegisterPage can call login()
    logout,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

// ── useAuth hook ──────────────────────────────────────────────
export function useAuth() {
  return useContext(AuthContext);
}
