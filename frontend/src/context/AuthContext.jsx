import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { apiFetch, ApiError } from '../utils/api';

const AuthContext = createContext(null);

const DEFAULT_SERVICE_STATUS = {
  auth_configured: false,
  db_connected: false,
  email_configured: false,
  dev_token_echo: false,
  checked: false,
};

export function getSafeRedirectPath(rawPath, fallback = '/dashboard') {
  if (!rawPath || typeof rawPath !== 'string') return fallback;
  const trimmed = rawPath.trim();
  if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.includes('\\')) {
    return fallback;
  }
  if (trimmed === '/login' || trimmed === '/register') {
    return fallback;
  }
  return trimmed;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState('loading'); // 'loading' | 'authenticated' | 'unauthenticated'
  const [serviceStatus, setServiceStatus] = useState(DEFAULT_SERVICE_STATUS);
  const sessionEpochRef = useRef(0);

  const refreshAuthStatus = useCallback(async () => {
    try {
      const info = await apiFetch('/api/auth/status', { retryOnUnauthorized: false });
      setServiceStatus({
        auth_configured: Boolean(info.auth_configured),
        db_connected: Boolean(info.db_connected),
        email_configured: Boolean(info.email_configured),
        dev_token_echo: Boolean(info.dev_token_echo),
        checked: true,
      });
      return info;
    } catch {
      setServiceStatus({ ...DEFAULT_SERVICE_STATUS, checked: true });
      return null;
    }
  }, []);

  const restoreSession = useCallback(async () => {
    const epoch = sessionEpochRef.current;
    try {
      const me = await apiFetch('/api/auth/me', { retryOnUnauthorized: true });
      if (epoch !== sessionEpochRef.current) return null;
      setUser(me);
      setStatus('authenticated');
      return me;
    } catch (err) {
      if (epoch !== sessionEpochRef.current) return null;
      if (err instanceof ApiError && (err.status === 401 || err.status === 403 || err.status === 503)) {
        setUser(null);
        setStatus('unauthenticated');
        return null;
      }
      setUser(null);
      setStatus('unauthenticated');
      return null;
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      const info = await refreshAuthStatus();
      if (!active) return;
      if (info && info.auth_configured && info.db_connected) {
        await restoreSession();
      } else {
        setUser(null);
        setStatus('unauthenticated');
      }
    })();
    return () => {
      active = false;
    };
  }, [refreshAuthStatus, restoreSession]);

  const login = useCallback(async ({ email, password }) => {
    sessionEpochRef.current += 1;
    const epoch = sessionEpochRef.current;
    const data = await apiFetch('/api/auth/login', {
      method: 'POST',
      body: { email, password },
      retryOnUnauthorized: false,
    });
    if (epoch === sessionEpochRef.current) {
      setUser(data.user);
      setStatus('authenticated');
    }
    return data.user;
  }, []);

  const register = useCallback(async ({ fullName, email, password, confirmPassword, termsAccepted = true }) => {
    return apiFetch('/api/auth/register', {
      method: 'POST',
      body: {
        full_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
        terms_accepted: termsAccepted,
      },
      retryOnUnauthorized: false,
    });
  }, []);

  const logout = useCallback(async () => {
    sessionEpochRef.current += 1;
    try {
      await apiFetch('/api/auth/logout', { method: 'POST', retryOnUnauthorized: false });
    } catch {
      // Clear local session state even if network call fails.
    } finally {
      setUser(null);
      setStatus('unauthenticated');
    }
  }, []);

  const refreshSession = useCallback(async () => {
    const epoch = sessionEpochRef.current;
    try {
      const data = await apiFetch('/api/auth/refresh', {
        method: 'POST',
        retryOnUnauthorized: false,
      });
      if (epoch !== sessionEpochRef.current) return null;
      setUser(data.user);
      setStatus('authenticated');
      return data.user;
    } catch {
      if (epoch !== sessionEpochRef.current) return null;
      setUser(null);
      setStatus('unauthenticated');
      return null;
    }
  }, []);

  const verifyEmail = useCallback(async (token) => {
    return apiFetch('/api/auth/verify-email', {
      method: 'POST',
      body: { token },
      retryOnUnauthorized: false,
    });
  }, []);

  const resendVerification = useCallback(async (email) => {
    return apiFetch('/api/auth/resend-verification', {
      method: 'POST',
      body: { email },
      retryOnUnauthorized: false,
    });
  }, []);

  const forgotPassword = useCallback(async (email) => {
    return apiFetch('/api/auth/forgot-password', {
      method: 'POST',
      body: { email },
      retryOnUnauthorized: false,
    });
  }, []);

  const resetPassword = useCallback(async ({ token, newPassword, confirmPassword }) => {
    return apiFetch('/api/auth/reset-password', {
      method: 'POST',
      body: {
        token,
        new_password: newPassword,
        confirm_password: confirmPassword,
      },
      retryOnUnauthorized: false,
    });
  }, []);

  const updateProfile = useCallback(async (payload) => {
    const updated = await apiFetch('/api/auth/me', {
      method: 'PATCH',
      body: payload,
    });
    setUser(updated);
    return updated;
  }, []);

  const changePassword = useCallback(async ({ currentPassword, newPassword, confirmPassword }) => {
    const res = await apiFetch('/api/auth/change-password', {
      method: 'POST',
      body: {
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      },
    });
    // Server revokes all refresh sessions and clears auth cookies after password change.
    setUser(null);
    setStatus('unauthenticated');
    return res;
  }, []);

  const value = {
    user,
    status,
    isAuthenticated: status === 'authenticated' && Boolean(user),
    isAdmin: status === 'authenticated' && user?.role === 'admin',
    serviceStatus,
    login,
    register,
    logout,
    refreshSession,
    restoreSession,
    refreshAuthStatus,
    verifyEmail,
    resendVerification,
    forgotPassword,
    resetPassword,
    updateProfile,
    changePassword,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return ctx;
}
