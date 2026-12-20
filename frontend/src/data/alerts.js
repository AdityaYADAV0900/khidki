// Fictional DEMO DATA for Live Safety Alerts
export const INITIAL_ALERTS = [
  {
    id: 'ALT-901',
    householdId: 'HH-2401',
    ward: 'Ward 1 - Rampur North',
    severity: 'Critical',
    description: 'Self-reported indoor coal angithi with closed windows and same-room sleeping.',
    datetime: '2026-12-17 20:42',
    assignedWorker: 'Sunita Devi',
    status: 'Pending'
  },
  {
    id: 'ALT-902',
    householdId: 'HH-2402',
    ward: 'Ward 2 - Sitapur East',
    severity: 'Critical',
    description: 'Self-reported coal burning in closed room. Follow-up visit requested.',
    datetime: '2026-12-17 20:35',
    assignedWorker: 'Meena Kumari',
    status: 'Pending'
  },
  {
    id: 'ALT-903',
    householdId: 'HH-2408',
    ward: 'Ward 3 - Keshavganj',
    severity: 'Critical',
    description: 'High-risk combination: indoor charcoal sigri with closed ventilation.',
    datetime: '2026-12-17 19:50',
    assignedWorker: 'Kavita Sharma',
    status: 'Acknowledged'
  },
  {
    id: 'ALT-904',
    householdId: 'HH-2403',
    ward: 'Ward 3 - Keshavganj',
    severity: 'Warning',
    description: 'Wood burning reported with unknown ventilation status.',
    datetime: '2026-12-17 20:20',
    assignedWorker: 'Kavita Sharma',
    status: 'Pending'
  },
  {
    id: 'ALT-905',
    householdId: 'HH-2406',
    ward: 'Ward 2 - Sitapur East',
    severity: 'Warning',
    description: 'Coal heating reported; advised extinguishing device before sleeping.',
    datetime: '2026-12-17 20:05',
    assignedWorker: 'Meena Kumari',
    status: 'Resolved'
  },
  {
    id: 'ALT-906',
    householdId: 'HH-2410',
    ward: 'Ward 2 - Sitapur East',
    severity: 'Critical',
    description: 'Indoor wood burning in closed room; ASHA worker verified window opened.',
    datetime: '2026-12-17 19:30',
    assignedWorker: 'Meena Kumari',
    status: 'Resolved'
  }
];
