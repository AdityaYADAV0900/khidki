import React from 'react';

export default function StatusBadge({ status }) {
  const normalized = String(status || 'UNKNOWN').toUpperCase();

  let cls = 'badge-neutral';
  if (normalized.includes('SAFE') || normalized === 'RESOLVED' || normalized === 'AVAILABLE' || normalized === 'COMPLETED') {
    cls = 'badge-safe';
  } else if (normalized.includes('WARNING') || normalized === 'PENDING' || normalized === 'ON VISIT') {
    cls = 'badge-warning';
  } else if (normalized.includes('CRITICAL') || normalized.includes('HIGH')) {
    cls = 'badge-critical';
  } else if (normalized === 'ACKNOWLEDGED') {
    cls = 'badge-info';
  }

  return <span className={`badge ${cls}`}>{status}</span>;
}
