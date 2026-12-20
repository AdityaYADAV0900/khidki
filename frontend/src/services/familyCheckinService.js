/**
 * Backend-ready Daily Safety Check-in Service (DEMO implementation using localStorage).
 * Future FastAPI replacement: GET/POST/PUT /api/family/checkins
 */
const CHECKINS_KEY_PREFIX = 'khidki_demo_family_checkins_';

function storageKey(householdId) {
  return `${CHECKINS_KEY_PREFIX}${householdId || 'default'}`;
}

export function getTodayDateString() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function getFamilyCheckins(householdId) {
  try {
    const raw = window.localStorage.getItem(storageKey(householdId));
    if (raw) return JSON.parse(raw);
  } catch {
    // Ignore parse errors
  }
  return [];
}

export function getTodayCheckin(householdId) {
  const today = getTodayDateString();
  return getFamilyCheckins(householdId).find((item) => item.dateKey === today) || null;
}

export function saveFamilyCheckin(householdId, answers, evaluation, isUpdate = false) {
  const today = getTodayDateString();
  const nowIso = new Date().toISOString();
  const list = getFamilyCheckins(householdId);

  const entry = {
    id: `CHK-${Date.now().toString().slice(-6)}`,
    householdId,
    dateKey: today,
    submittedAt: nowIso,
    updatedAt: isUpdate ? nowIso : null,
    answers,
    evaluation
  };

  let next;
  if (isUpdate) {
    next = [entry, ...list.filter((item) => item.dateKey !== today)];
  } else {
    if (list.some((item) => item.dateKey === today)) {
      return { ok: false, duplicate: true, error: 'A check-in has already been submitted today.' };
    }
    next = [entry, ...list];
  }

  try {
    window.localStorage.setItem(storageKey(householdId), JSON.stringify(next));
    return { ok: true, entry, checkins: next };
  } catch {
    return { ok: false, error: 'Could not save check-in in browser demo storage.' };
  }
}
