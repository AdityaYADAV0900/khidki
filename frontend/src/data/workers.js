// Fictional DEMO DATA for ASHA Workers
export const INITIAL_WORKERS = [
  {
    id: 'ASHA-101',
    name: 'Sunita Devi',
    ward: 'Ward 1 - Rampur North',
    assignedHouseholds: 52,
    completedVisits: 46,
    pendingVisits: 6,
    availability: 'Available',
    contact: '+91 90000 00101',
    recentActivity: [
      'Visited HH-2404 for routine winter check (Today, 18:40)',
      'Delivered ventilation safety leaflet in Rampur North (Yesterday)'
    ],
    pendingTasks: ['Follow up HH-2401 (Critical report)', 'Verify HH-2411 check-in']
  },
  {
    id: 'ASHA-102',
    name: 'Meena Kumari',
    ward: 'Ward 2 - Sitapur East',
    assignedHouseholds: 48,
    completedVisits: 41,
    pendingVisits: 7,
    availability: 'On Visit',
    contact: '+91 90000 00102',
    recentActivity: [
      'Resolved ALT-906 at HH-2410 (Today, 19:45)',
      'Completed 4 evening check-ins in Sitapur East'
    ],
    pendingTasks: ['Urgent follow-up at HH-2402']
  },
  {
    id: 'ASHA-103',
    name: 'Kavita Sharma',
    ward: 'Ward 3 - Keshavganj',
    assignedHouseholds: 45,
    completedVisits: 40,
    pendingVisits: 5,
    availability: 'Available',
    contact: '+91 90000 00103',
    recentActivity: [
      'Acknowledged ALT-903 for HH-2408 (Today, 19:55)'
    ],
    pendingTasks: ['Check ventilation at HH-2403', 'Confirm HH-2408 safety']
  },
  {
    id: 'ASHA-104',
    name: 'Rekha Yadav',
    ward: 'Ward 4 - Devipur',
    assignedHouseholds: 39,
    completedVisits: 34,
    pendingVisits: 5,
    availability: 'Available',
    contact: '+91 90000 00104',
    recentActivity: [
      'Logged safe status for HH-2409 (Today, 19:50)'
    ],
    pendingTasks: ['Call HH-2405 (Missed check-in)']
  },
  {
    id: 'ASHA-105',
    name: 'Priya Verma',
    ward: 'Ward 5 - Anandnagar',
    assignedHouseholds: 42,
    completedVisits: 39,
    pendingVisits: 3,
    availability: 'Off Duty',
    contact: '+91 90000 00105',
    recentActivity: [
      'Completed 6 household check-ins in Anandnagar'
    ],
    pendingTasks: ['Morning review scheduled for 08:00']
  }
];
