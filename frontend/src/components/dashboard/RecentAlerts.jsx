import React from 'react';
import { useNavigate } from 'react-router-dom';
import StatusBadge from '../common/StatusBadge';
import Button from '../common/Button';

export default function RecentAlerts({ alerts }) {
  const navigate = useNavigate();

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Recent Simulated Alerts</h2>
          <p className="card-subtitle">Latest self-reported risk flags (DEMO DATA)</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => navigate('/alerts')}>
          View All Alerts
        </Button>
      </div>
      <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        {alerts.slice(0, 4).map((alert) => (
          <div
            key={alert.id}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '0.75rem',
              padding: '0.85rem 1rem',
              borderRadius: '10px',
              backgroundColor: 'var(--color-surface-subtle)',
              border: '1px solid var(--border-color)'
            }}
          >
            <div style={{ minWidth: 0, flex: 1 }}>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-mono font-bold text-sm">{alert.householdId}</span>
                <StatusBadge status={alert.severity} />
                <span className="text-xs text-muted">{alert.ward} · {alert.datetime}</span>
              </div>
              <div className="text-sm mt-2" style={{ marginTop: '0.35rem' }}>{alert.description}</div>
            </div>
            <Button variant="outline" size="sm" onClick={() => navigate('/alerts')}>
              View Details
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}
