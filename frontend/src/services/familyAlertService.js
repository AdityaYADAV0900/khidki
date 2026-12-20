/**
 * Backend-ready Family Alerts Service (DEMO implementation using localStorage).
 * Future FastAPI replacement: GET /api/family/alerts, PATCH /api/family/alerts/{id}/read
 */
const ALERTS_KEY_PREFIX = 'khidki_demo_family_alerts_';

function storageKey(householdId) {
  return `${ALERTS_KEY_PREFIX}${householdId || 'default'}`;
}

function getDefaultAlerts(autoCheckinTime = '20:30') {
  const now = Date.now();
  return [
    {
      id: 'FALT-101',
      category: 'Cold-wave advisory',
      title: 'Cold-Wave Advisory (DEMO)',
      description: 'Simulated overnight temperatures may drop sharply tonight. Keep warm safely using blankets and layered clothing.',
      timestamp: new Date(now - 2 * 3600 * 1000).toISOString(),
      read: false,
      severity: 'warning'
    },
    {
      id: 'FALT-102',
      category: 'Daily check-in reminder',
      title: `Daily Safety Check-in Scheduled (${autoCheckinTime})`,
      description: 'Please submit your evening heating & ventilation check-in. (Demo reminder — no real SMS/calls are sent.)',
      timestamp: new Date(now - 5 * 3600 * 1000).toISOString(),
      read: false,
      severity: 'info'
    },
    {
      id: 'FALT-103',
      category: 'Winter safety reminder',
      title: 'Never Sleep With Indoor Coal Burning',
      description: 'Always extinguish coal or charcoal devices outdoors before sleeping. Carbon monoxide has no smell or visible smoke.',
      timestamp: new Date(now - 26 * 3600 * 1000).toISOString(),
      read: true,
      severity: 'info'
    }
  ];
}

export function getFamilyAlerts(householdId, autoCheckinTime = '20:30') {
  try {
    const raw = window.localStorage.getItem(storageKey(householdId));
    if (raw) return JSON.parse(raw);
  } catch {
    // Ignore errors
  }
  const defaults = getDefaultAlerts(autoCheckinTime);
  try {
    window.localStorage.setItem(storageKey(householdId), JSON.stringify(defaults));
  } catch {
    // Ignore errors
  }
  return defaults;
}

export function markFamilyAlertRead(householdId, alertId) {
  const alerts = getFamilyAlerts(householdId);
  const next = alerts.map((a) => (a.id === alertId ? { ...a, read: true } : a));
  try {
    window.localStorage.setItem(storageKey(householdId), JSON.stringify(next));
  } catch {
    // Ignore errors
  }
  return next;
}

export function markAllFamilyAlertsRead(householdId) {
  const alerts = getFamilyAlerts(householdId);
  const next = alerts.map((a) => ({ ...a, read: true }));
  try {
    window.localStorage.setItem(storageKey(householdId), JSON.stringify(next));
  } catch {
    // Ignore errors
  }
  return next;
}

export function addFamilyAlert(householdId, alert) {
  const alerts = getFamilyAlerts(householdId);
  const newAlert = {
    id: `FALT-${Date.now().toString().slice(-6)}`,
    timestamp: new Date().toISOString(),
    read: false,
    ...alert
  };
  const next = [newAlert, ...alerts];
  try {
    window.localStorage.setItem(storageKey(householdId), JSON.stringify(next));
  } catch {
    // Ignore errors
  }
  return next;
}
