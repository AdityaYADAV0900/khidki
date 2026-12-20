import { FAMILY_PROFILE_KEY } from '../utils/authHelpers';

/**
 * Backend-ready Family Profile Service (DEMO implementation using localStorage).
 * Future FastAPI replacement: GET/PUT /api/family/profile
 */
export function getFamilyProfile(fallbackUser = null) {
  try {
    const raw = window.localStorage.getItem(FAMILY_PROFILE_KEY);
    if (raw) {
      return JSON.parse(raw);
    }
  } catch {
    // Ignore storage errors
  }

  if (fallbackUser) {
    return {
      householdId: fallbackUser.id || 'HH-FAM-DEMO',
      fullName: fallbackUser.name || 'Registered Family',
      age: '',
      mobile: fallbackUser.email || '',
      autoCheckinTime: '20:30',
      location: fallbackUser.ward || 'Registered Area (Demo)',
      totalMembers: 1,
      familyMembers: [],
      emergencyContacts: [],
      registeredAt: new Date().toISOString()
    };
  }
  return null;
}

export function saveFamilyProfile(updatedProfile) {
  try {
    window.localStorage.setItem(FAMILY_PROFILE_KEY, JSON.stringify(updatedProfile));
    return { ok: true, data: updatedProfile };
  } catch {
    return { ok: false, error: 'Could not save profile to local demo storage.' };
  }
}
