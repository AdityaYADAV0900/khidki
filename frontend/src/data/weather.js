// Fictional DEMO DATA for Weather Monitor
export const DEMO_WEATHER = {
  currentTemp: 6,
  minTemp: 3,
  maxTemp: 14,
  coldWaveStatus: 'Cold Wave Advisory (DEMO)',
  humidity: 82,
  windSpeed: 9,
  lastUpdated: 'Demo Timestamp: Dec 17, 20:45 IST',
  bannerMessage: 'Cold wave conditions expected. Prioritize household safety check-ins tonight.',
  sevenDayTrend: [
    { day: 'Mon', min: 5, max: 16 },
    { day: 'Tue', min: 4, max: 15 },
    { day: 'Wed', min: 4, max: 14 },
    { day: 'Thu', min: 3, max: 14 },
    { day: 'Fri', min: 3, max: 13 },
    { day: 'Sat', min: 4, max: 15 },
    { day: 'Sun', min: 5, max: 17 }
  ],
  coldWaveHistory: [
    { week: 'Nov W4', alerts: 2 },
    { week: 'Dec W1', alerts: 4 },
    { week: 'Dec W2', alerts: 7 },
    { week: 'Dec W3', alerts: 9 }
  ],
  wardMarkers: [
    { ward: 'Ward 1 - Rampur North', lat: 26.862, lng: 80.931, risk: 'Critical', color: '#DC2626', households: 523, summary: '18 critical reports (Demo)' },
    { ward: 'Ward 2 - Sitapur East', lat: 26.851, lng: 80.968, risk: 'Critical', color: '#DC2626', households: 516, summary: '24 critical reports (Demo)' },
    { ward: 'Ward 3 - Keshavganj', lat: 26.835, lng: 80.952, risk: 'Warning', color: '#F59E0B', households: 452, summary: '88 warning reports (Demo)' },
    { ward: 'Ward 4 - Devipur', lat: 26.824, lng: 80.918, risk: 'Warning', color: '#F59E0B', households: 464, summary: '105 warning reports (Demo)' },
    { ward: 'Ward 5 - Anandnagar', lat: 26.844, lng: 80.985, risk: 'Safe', color: '#16A34A', households: 432, summary: 'Lower reported risk (Demo)' }
  ]
};
