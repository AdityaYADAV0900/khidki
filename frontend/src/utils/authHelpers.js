/**
 * KHIDKI – Angithi Alert | Simulated Frontend Auth Helpers
 * ---------------------------------------------------------------------------
 * IMPORTANT: This is simulated frontend-only authentication for demo purposes.
 * It is NOT production-grade security. No real backend or password hashing
 * is used here.
 */

export const AUTH_STORAGE_KEY = 'khidki_demo_auth_session';
export const FAMILY_PROFILE_KEY = 'khidki_demo_family_profile';

export const ROLES = {
  ADMIN: 'ADMIN',
  ASHA_WORKER: 'ASHA WORKER',
  FAMILY: 'FAMILY'
};

export function getDashboardPathForRole(role) {
  if (role === ROLES.ADMIN) return '/dashboard';
  if (role === ROLES.ASHA_WORKER) return '/asha-dashboard';
  if (role === ROLES.FAMILY) return '/family-dashboard';
  return '/';
}

export function getInitials(name = '') {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('') || 'KH';
}
