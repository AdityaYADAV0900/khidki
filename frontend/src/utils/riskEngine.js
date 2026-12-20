/**
 * Deterministic Frontend Rule Engine (Demo Only)
 * Does NOT perform medical diagnosis or actual CO detection.
 */
export function evaluateHouseholdRisk({
  fuelType,
  ventilation,
  sleepingArrangement,
  coAlarm,
  additionalInfo = ''
}) {
  const triggeredRules = [];
  const triggers = [];
  let category = 'SAFE / No reported risk factors';
  let badgeType = 'CRITICAL';
  let demoScore = 10;
  let explanation = '';
  let recommendedAction = '';

  const isCombustion = fuelType === 'Coal' || fuelType === 'Wood' || fuelType === 'LPG';
  const isSolidCombustion = fuelType === 'Coal' || fuelType === 'Wood';
  const textLower = additionalInfo.toLowerCase();
  const hasSymptomsText = /(dizzy|dizziness|headache|nausea|chakkar|sar dard|unconscious|breath)/.test(textLower);

  if (hasSymptomsText) {
    triggeredRules.push('RULE-DEMO-SYMPTOM-01: Physical symptoms mentioned in additional notes');
    triggers.push('Additional info');
  }

  if (isCombustion) {
    triggers.push(`Fuel Type: ${fuelType}`);
  }
  if (ventilation === 'Windows closed' || ventilation === 'Unknown') {
    triggers.push(`Ventilation: ${ventilation}`);
  }
  if (sleepingArrangement === 'People sleep in the same room as the burning device' || sleepingArrangement === 'Unknown') {
    triggers.push(`Sleeping: ${sleepingArrangement}`);
  }

  // 1. Critical conditions
  if (
    hasSymptomsText ||
    (isSolidCombustion && ventilation === 'Windows closed') ||
    (isCombustion && ventilation === 'Windows closed' && sleepingArrangement === 'People sleep in the same room as the burning device')
  ) {
    category = 'CRITICAL / High-risk combination reported';
    badgeType = 'CRITICAL';
    demoScore = hasSymptomsText ? 98 : 92;
    if (isSolidCombustion && ventilation === 'Windows closed') {
      triggeredRules.push('RULE-DEMO-CRIT-01: Indoor coal/wood combustion with closed windows');
    }
    if (sleepingArrangement === 'People sleep in the same room as the burning device') {
      triggeredRules.push('RULE-DEMO-CRIT-02: Occupants sleeping in same room as active burning device');
    }
    explanation =
      'Self-reported indoor combustion with closed ventilation and/or same-room sleeping creates a severe risk of carbon monoxide accumulation. Note: A CO alarm is a supplementary measure and never replaces safe ventilation or avoiding indoor combustion exposure.';
    recommendedAction =
      'Leave the building immediately for fresh air. Seek emergency medical help. Do not re-enter until authorities confirm it is safe.';
  } else if (
    ventilation === 'Unknown' ||
    sleepingArrangement === 'Unknown' ||
    coAlarm === 'Unknown'
  ) {
    // 2. Unknown answers must never be interpreted as safe
    if (isCombustion) {
      category = 'WARNING / Potential risk factors reported';
      badgeType = 'WARNING';
      demoScore = 64;
      triggeredRules.push('RULE-DEMO-WARN-01: Active combustion with unknown ventilation or sleeping details');
      explanation =
        'Indoor combustion is reported, and one or more safety conditions are Unknown. Unknown answers are never classified as safe.';
      recommendedAction =
        'Schedule an immediate ASHA worker follow-up call to verify ventilation and ensure the heating device is extinguished before sleeping.';
    } else {
      category = 'INCOMPLETE / Insufficient information';
      badgeType = 'INCOMPLETE';
      demoScore = 45;
      triggeredRules.push('RULE-DEMO-INC-01: Unknown responses provided; cannot confirm safe status');
      explanation =
        'One or more inputs were marked Unknown. Per KHIDKI safety policy, incomplete information is never treated as safe.';
      recommendedAction =
        'Re-contact the household or assign an ASHA worker to complete the safety questionnaire.';
    }
  } else if (
    isCombustion &&
    (sleepingArrangement === 'People sleep in the same room as the burning device' || coAlarm === 'Not present')
  ) {
    // 3. Warning conditions
    category = 'WARNING / Potential risk factors reported';
    badgeType = 'WARNING';
    demoScore = 58;
    triggeredRules.push('RULE-DEMO-WARN-02: Indoor combustion requires strict supervision and extinguishment before sleep');
    if (coAlarm === 'Not present') {
      triggeredRules.push('RULE-DEMO-SUPP-01: No certified CO alarm reported (supplementary safeguard missing)');
    }
    explanation =
      'Combustion fuel is in use. Even with windows open, sleeping in the same room as an active burning device poses a hazard if ventilation changes overnight.';
    recommendedAction =
      'Advise extinguishing the burning device completely outside before anyone sleeps, and schedule a routine ASHA check-in.';
  } else {
    // 4. Display-only preview — never certify a household as safe client-side
    category = 'UNVERIFIED / Pending backend assessment';
    badgeType = 'INCOMPLETE';
    demoScore = null;
    triggeredRules.push('RULE-DISPLAY-ONLY-UNVERIFIED: Authoritative classification requires backend deterministic risk_engine');
    explanation =
      'This UI preview cannot verify household safety or measure carbon monoxide. Authoritative safety classification is computed exclusively by the backend deterministic risk_engine.';
    recommendedAction =
      'Submit the check-in to the backend via Nami Live AI (/nami-console) for authoritative deterministic assessment.';
  }

  return {
    category,
    badgeType,
    demoScore,
    triggers,
    triggeredRules,
    explanation,
    recommendedAction
  };
}
