// Fictional DEMO DATA for Overview Dashboard
export const DASHBOARD_KPIS = [
  { id: 'total', label: 'Registered Households', value: '2,450', pct: '100%', comparison: '+42 enrolled this week (Demo)', tone: 'info', icon: 'home' },
  { id: 'safe', label: 'Safe Households', value: '1,820', pct: '74.3%', comparison: 'No risk factors reported', tone: 'safe', icon: 'shield-check' },
  { id: 'atRisk', label: 'At-Risk Households', value: '480', pct: '19.6%', comparison: 'Warning / partial ventilation', tone: 'warning', icon: 'alert-triangle' },
  { id: 'critical', label: 'Critical Alerts', value: '12', pct: '0.5%', comparison: 'High-risk combinations tonight', tone: 'critical', icon: 'flame' }
];

export const RISK_DISTRIBUTION_DATA = [
  { name: 'Safe', value: 1820, color: '#16A34A' },
  { name: 'Warning', value: 480, color: '#F59E0B' },
  { name: 'Critical', value: 150, color: '#DC2626' }
];

export const WEEKLY_CHECKIN_DATA = [
  { day: 'Mon', completed: 1980, missed: 310, escalated: 28 },
  { day: 'Tue', completed: 2040, missed: 260, escalated: 24 },
  { day: 'Wed', completed: 2110, missed: 220, escalated: 19 },
  { day: 'Thu', completed: 2090, missed: 245, escalated: 22 },
  { day: 'Fri', completed: 2180, missed: 190, escalated: 16 },
  { day: 'Sat', completed: 2210, missed: 175, escalated: 14 },
  { day: 'Sun', completed: 2265, missed: 140, escalated: 12 }
];

export const WARD_RISK_DATA = [
  { ward: 'Ward 1', safe: 410, warning: 95, critical: 18 },
  { ward: 'Ward 2', safe: 380, warning: 112, critical: 24 },
  { ward: 'Ward 3', safe: 350, warning: 88, critical: 14 },
  { ward: 'Ward 4', safe: 340, warning: 105, critical: 19 },
  { ward: 'Ward 5', safe: 340, warning: 80, critical: 12 }
];
