import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { AUTH_STORAGE_KEY, FAMILY_PROFILE_KEY, ROLES, getDashboardPathForRole } from '../utils/authHelpers';

/**
 * Simulated Frontend Authentication Context (DEMO ONLY)
 * NOT production-grade security. Session state is persisted in localStorage
 * for frontend prototype demonstration across page refreshes.
 */
const DEMO_ACCOUNTS = [
  {
    id: 'USR-ADMIN-01',
    email: 'admin@khidki.demo',
    username: 'admin',
    secret: 'Admin@123',
    name: 'Dr. Aarav Sharma',
    role: ROLES.ADMIN,
    ward: 'All Wards (Command Centre)',
    designation: 'District Winter Safety Administrator'
  },
  {
    id: 'USR-ASHA-101',
    email: 'asha@khidki.demo',
    username: 'asha',
    secret: 'Asha@123',
    name: 'Sunita Devi',
    role: ROLES.ASHA_WORKER,
    ward: 'Ward 1 - Rampur North',
    designation: 'Community ASHA Worker (DEMO)'
  }
];

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = window.localStorage.getItem(AUTH_STORAGE_KEY) || window.sessionStorage.getItem(AUTH_STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });

  useEffect(() => {
    const syncStorage = (e) => {
      if (e.key === AUTH_STORAGE_KEY) {
        setUser(e.newValue ? JSON.parse(e.newValue) : null);
      }
    };
    window.addEventListener('storage', syncStorage);
    return () => window.removeEventListener('storage', syncStorage);
  }, []);

  const login = useCallback(async (identifier, password, rememberMe = true) => {
    // Simulated async delay for realistic login loading state
    await new Promise((resolve) => setTimeout(resolve, 650));

    const cleanId = String(identifier || '').trim().toLowerCase();
    const cleanDigits = cleanId.replace(/\D/g, '');
    let matched = DEMO_ACCOUNTS.find(
      (acc) => (acc.email.toLowerCase() === cleanId || acc.username.toLowerCase() === cleanId) && acc.secret === password
    );

    if (!matched) {
      // Check locally registered demo family account (DEMO ONLY)
      try {
        const rawFamily = window.localStorage.getItem(FAMILY_PROFILE_KEY);
        if (rawFamily) {
          const fam = JSON.parse(rawFamily);
          const famEmail = String(fam.email || '').trim().toLowerCase();
          const famMobile = String(fam.mobile || '').trim().toLowerCase();
          const famDigits = famMobile.replace(/\D/g, '');
          const famId = String(fam.householdId || '').trim().toLowerCase();
          const matchesId =
            (famEmail && cleanId === famEmail) ||
            cleanId === famMobile ||
            (cleanDigits.length >= 10 && famDigits && famDigits.endsWith(cleanDigits.slice(-10))) ||
            cleanId === famId;
          const matchesSecret = fam.demoPassword && fam.demoPassword === password;
          if (matchesId && matchesSecret) {
            matched = {
              id: fam.householdId,
              email: fam.email || fam.mobile,
              name: fam.fullName,
              role: ROLES.FAMILY,
              ward: fam.location,
              designation: 'Registered Family Household (DEMO)'
            };
          }
        }
      } catch {
        // Ignore storage read error
      }
    }

    if (!matched) {
      return { ok: false, error: 'Invalid email/username or password. Please check your demo credentials.' };
    }

    const sessionUser = {
      id: matched.id,
      email: matched.email,
      name: matched.name,
      role: matched.role,
      ward: matched.ward,
      designation: matched.designation,
      isDemo: true
    };

    try {
      if (rememberMe) {
        window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(sessionUser));
        window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
      } else {
        window.sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(sessionUser));
        window.localStorage.removeItem(AUTH_STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors
    }

    setUser(sessionUser);
    return { ok: true, user: sessionUser, redirectTo: getDashboardPathForRole(sessionUser.role) };
  }, []);

  const registerFamily = useCallback(async (profile) => {
    await new Promise((resolve) => setTimeout(resolve, 450));

    const familyRecord = {
      ...profile,
      householdId: `HH-FAM-${Math.floor(1000 + Math.random() * 9000)}`,
      registeredAt: new Date().toISOString()
    };

    const sessionUser = {
      id: familyRecord.householdId,
      email: familyRecord.email || familyRecord.mobile,
      name: familyRecord.fullName,
      role: ROLES.FAMILY,
      ward: familyRecord.location,
      designation: 'Registered Family Household (DEMO)',
      isDemo: true
    };

    try {
      window.localStorage.setItem(FAMILY_PROFILE_KEY, JSON.stringify(familyRecord));
      window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(sessionUser));
    } catch {
      // Ignore storage errors in demo mode
    }

    setUser(sessionUser);
    return { ok: true, user: sessionUser, familyRecord, redirectTo: '/family-dashboard' };
  }, []);

  const logout = useCallback(() => {
    try {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
      window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        login,
        registerFamily,
        logout,
        getDashboardPathForRole
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider');
  }
  return ctx;
}
