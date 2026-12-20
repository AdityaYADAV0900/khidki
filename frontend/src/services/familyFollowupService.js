/**
 * Backend-ready Family ASHA Follow-up Service (DEMO implementation).
 * IMPORTANT: Exposes ONLY this family's own follow-up status.
 * Never exposes private ASHA notes or other families' records.
 * Future FastAPI replacement: GET /api/family/followup
 */
const FOLLOWUP_KEY_PREFIX = 'khidki_demo_family_followup_';

export const FOLLOWUP_STATUSES = [
  'No Follow-up Assigned',
  'Follow-up Assigned',
  'Contact Pending',
  'Contacted',
  'Visit Scheduled',
  'Visit Completed'
];

export function getFamilyFollowup(householdId, latestSafetyLevel = null) {
  try {
    const raw = window.localStorage.getItem(`${FOLLOWUP_KEY_PREFIX}${householdId || 'default'}`);
    if (raw) {
      return JSON.parse(raw);
    }
  } catch {
    // Ignore errors
  }

  if (latestSafetyLevel === 'High-Priority Concern') {
    return {
      status: 'Follow-up Assigned',
      workerName: 'Sunita Devi (DEMO Assignment)',
      scheduledDate: 'Pending confirmation',
      instructions:
        'A community health worker follow-up has been flagged in demo mode due to your reported household heating conditions. If anyone feels unwell, leave the building immediately for fresh air and seek emergency medical help.'
    };
  }

  if (latestSafetyLevel === 'Moderate Concern') {
    return {
      status: 'Contact Pending',
      workerName: 'Sunita Devi (DEMO Assignment)',
      scheduledDate: null,
      instructions:
        'Routine check-in call recommended to review safer overnight heating practices.'
    };
  }

  return {
    status: 'No Follow-up Assigned',
    workerName: null,
    scheduledDate: null,
    instructions:
      'No community follow-up is currently assigned. Continue submitting your evening safety check-ins.'
  };
}

export function saveFamilyFollowup(householdId, followup) {
  try {
    window.localStorage.setItem(
      `${FOLLOWUP_KEY_PREFIX}${householdId || 'default'}`,
      JSON.stringify(followup)
    );
  } catch {
    // Ignore errors
  }
  return followup;
}
