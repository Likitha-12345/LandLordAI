import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import {
  loginUser,
  registerUser,
  logoutUser,
  getCurrentMockUser,
  updateUserLanguage,
} from '../services/authService';
import { setAppLanguage, normalizeAppLanguage } from '../i18n';
import {
  USE_MOCK_API,
  setUnauthorizedHandler,
  clearAccessToken,
} from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => (USE_MOCK_API ? getCurrentMockUser() : null));
  const [loading, setLoading] = useState(false);

  const handleUnauthorized = useCallback(() => {
    clearAccessToken();
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(handleUnauthorized);
    return () => setUnauthorizedHandler(null);
  }, [handleUnauthorized]);

  const login = useCallback(async (credentials) => {
    setLoading(true);
    try {
      const data = await loginUser(credentials);
      const userObj = data?.user || {
        name: credentials.email.split('@')[0],
        email: credentials.email,
      };
      setUser(userObj);
      if (userObj?.preferred_language) {
        setAppLanguage(userObj.preferred_language);
      }
      return data;
    } finally {
      setLoading(false);
    }
  }, []);

  const register = useCallback(async (payload) => {
    setLoading(true);
    try {
      return await registerUser(payload);
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    setLoading(true);
    try {
      await logoutUser();
    } finally {
      setUser(null);
      setLoading(false);
    }
  }, []);

  const changeLanguage = useCallback(
    async (langCode) => {
      const normalized = setAppLanguage(langCode);
      setUser((prev) => (prev ? { ...prev, preferred_language: normalized } : prev));
      if (user) {
        try {
          await updateUserLanguage(normalized);
        } catch {
          // Non-blocking: UI already switched and saved to localStorage
        }
      }
      return normalized;
    },
    [user]
  );

  const value = {
    user,
    isAuthenticated: Boolean(user),
    loading,
    login,
    register,
    logout,
    changeLanguage,
    preferredLanguage: normalizeAppLanguage(user?.preferred_language || localStorage.getItem('landlordai_lang') || 'en'),
    isMockMode: USE_MOCK_API,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider');
  }
  return ctx;
}
