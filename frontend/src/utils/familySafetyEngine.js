/**
 * KHIDKI – Angithi Alert | Deterministic Family Safety Rule Engine (DEMO)
 * ---------------------------------------------------------------------------
 * IMPORTANT SAFETY RULE:
 * These categories represent self-reported household heating & ventilation
 * practices — NOT measured carbon monoxide (CO) levels and NOT medical
 * risk diagnoses. No LLM is used for classification.
 */

export const SAFETY_LEVELS = {
  LOW: 'Unverified — No High-Risk Pattern Reported (Backend Required)',
  MODERATE: 'Moderate Concern',
  HIGH: 'High-Priority Concern'
};

const SYMPTOM_KEYS = ['Headache', 'Dizziness', 'Nausea', 'Weakness'];

export function evaluateFamilyCheckin(answers) {
  const {
    usingAngithi,       // 'Yes' | 'No'
    location,           // 'Indoor' | 'Outdoor' | 'Not applicable'
    ventilation,        // 'Well ventilated' | 'Poorly ventilated' | 'Closed room' | 'Not applicable'
    sleepingSameRoom,   // 'Yes' | 'No'
    symptoms = [],      // array of strings: 'Headache' | 'Dizziness' | 'Nausea' | 'Weakness' | 'None'
    coAlarm             // 'Yes' | 'No' | 'Not sure'
  } = answers;

  const reportedSymptoms = (Array.isArray(symptoms) ? symptoms : []).filter((s) =>
    SYMPTOM_KEYS.includes(s)
  );
  const hasSymptoms = reportedSymptoms.length > 0;

  const reasons = [];
  const actions = [];
  let level = SAFETY_LEVELS.LOW;
  let emergencyAlert = false;

  // 1. Symptoms reported — immediate emergency warning
  if (hasSymptoms) {
    level = SAFETY_LEVELS.HIGH;
    emergencyAlert = true;
    reasons.push(
      `Reported symptoms: ${reportedSymptoms.join(', ')}. Symptoms near indoor heating may indicate possible CO exposure.`
    );
    actions.push(
      'Leave the building immediately and move everyone to fresh air outside.'
    );
    actions.push(
      'Seek emergency medical help right away. Do not re-enter until authorities confirm it is safe.'
    );
  }

  // 2. Indoor angithi combinations
  if (usingAngithi === 'Yes' && location === 'Indoor') {
    if (ventilation === 'Closed room' && sleepingSameRoom === 'Yes') {
      level = SAFETY_LEVELS.HIGH;
      reasons.push(
        'Indoor angithi used in a closed room where family members sleep — a high-priority exposure pattern.'
      );
      actions.push(
        'Never sleep in a closed room with a burning angithi. Move everyone to fresh air and safely extinguish outdoor fuel before sleeping.'
      );
    } else if (ventilation === 'Closed room' || ventilation === 'Poorly ventilated') {
      if (level !== SAFETY_LEVELS.HIGH) level = SAFETY_LEVELS.HIGH;
      reasons.push(
        `Indoor angithi reported with "${ventilation}" conditions, increasing potential indoor smoke/CO buildup.`
      );
      actions.push(
        'Stop using coal or charcoal inside poorly ventilated or closed rooms. Avoid staying inside to rely only on cracked windows.'
      );
    } else if (sleepingSameRoom === 'Yes') {
      if (level === SAFETY_LEVELS.LOW) level = SAFETY_LEVELS.MODERATE;
      reasons.push(
        'People sleep in the same room where an indoor angithi is burning.'
      );
      actions.push(
        'Fully extinguish the angithi safely outside before family members go to sleep.'
      );
    } else {
      if (level === SAFETY_LEVELS.LOW) level = SAFETY_LEVELS.MODERATE;
      reasons.push(
        'Indoor combustion heating (angithi) is reported as active today.'
      );
      actions.push(
        'Maintain strong continuous airflow and consider safer non-combustion warmth (extra blankets/warm clothing) overnight.'
      );
    }
  } else if (usingAngithi === 'Yes' && location === 'Outdoor') {
    if (level === SAFETY_LEVELS.LOW) level = SAFETY_LEVELS.LOW;
    reasons.push('Angithi is reported as used outdoors away from closed sleeping spaces.');
    actions.push('Keep outdoor burning well away from doors, windows, and vents so smoke does not drift indoors.');
  } else if (usingAngithi === 'No' && !hasSymptoms) {
    level = SAFETY_LEVELS.LOW;
    reasons.push('No angithi use was reported today (lower household heating concern).');
    actions.push('Continue keeping warm safely with layers, blankets, and routine nightly check-ins.');
  }

  // 3. CO alarm note (supplementary safeguard only)
  if (coAlarm === 'No' || coAlarm === 'Not sure') {
    reasons.push(
      coAlarm === 'No'
        ? 'No working carbon monoxide alarm reported (note: an alarm is a supplementary safeguard, not a substitute for safe heating).'
        : 'Carbon monoxide alarm status is marked "Not sure" — unknown answers are never treated as confirmed safe.'
    );
    actions.push('If using combustion appliances, consider a certified CO alarm alongside safe ventilation habits.');
    if (usingAngithi === 'Yes' && location === 'Indoor' && level === SAFETY_LEVELS.LOW) {
      level = SAFETY_LEVELS.MODERATE;
    }
  }

  if (reasons.length === 0) {
    reasons.push('Based on your submitted answers, no high-priority household heating practices were reported today.');
  }

  if (actions.length === 0) {
    actions.push('Submit your daily check-in tomorrow evening and follow cold-wave advisories.');
  }

  return {
    level,
    emergencyAlert,
    hasSymptoms,
    reportedSymptoms,
    reasons,
    actions,
    disclaimer:
      'This status reflects self-reported household practices only. It does NOT measure carbon monoxide levels and is NOT a medical diagnosis.'
  };
}
