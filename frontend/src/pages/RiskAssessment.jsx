import React, { useState } from 'react';
import { ShieldCheck, AlertTriangle } from 'lucide-react';
import DashboardLayout from '../components/layout/DashboardLayout';
import Button from '../components/common/Button';
import StatusBadge from '../components/common/StatusBadge';
import { evaluateHouseholdRisk } from '../utils/riskEngine';

export default function RiskAssessment() {
  const [form, setForm] = useState({
    householdId: 'HH-2401',
    fuelType: 'Coal',
    ventilation: 'Windows closed',
    sleepingArrangement: 'People sleep in the same room as the burning device',
    coAlarm: 'Not present',
    additionalInfo: ''
  });

  const [assessment, setAssessment] = useState(() => evaluateHouseholdRisk(form));

  const handleSubmit = (e) => {
    e.preventDefault();
    setAssessment(evaluateHouseholdRisk(form));
  };

  return (
    <DashboardLayout title="Household Risk Assessment" breadcrumb="Risk Assessment">
      <div className="mb-6">
        <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Household Risk Assessment</h1>
        <p className="text-sm text-muted">
          Evaluate self-reported household conditions using predefined safety rules. (Not a medical diagnosis or actual CO detection.)
        </p>
      </div>

      <div className="grid-2">
        <form className="card" onSubmit={handleSubmit}>
          <div className="card-header">
            <h2 className="card-title">Self-Reported Conditions (Demo Form)</h2>
          </div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div className="form-group">
              <label className="form-label">Household ID</label>
              <input
                type="text"
                className="form-control"
                value={form.householdId}
                onChange={(e) => setForm({ ...form, householdId: e.target.value })}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label">Fuel Type</label>
              <select className="form-control" value={form.fuelType} onChange={(e) => setForm({ ...form, fuelType: e.target.value })}>
                <option>Coal</option>
                <option>Wood</option>
                <option>LPG</option>
                <option>Electric heater</option>
                <option>None</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Ventilation</label>
              <select className="form-control" value={form.ventilation} onChange={(e) => setForm({ ...form, ventilation: e.target.value })}>
                <option>Windows open</option>
                <option>Windows closed</option>
                <option>Unknown</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Sleeping Arrangement</label>
              <select className="form-control" value={form.sleepingArrangement} onChange={(e) => setForm({ ...form, sleepingArrangement: e.target.value })}>
                <option>People sleep in the same room as the burning device</option>
                <option>Device switched off before sleeping</option>
                <option>Unknown</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">CO Alarm</label>
              <select className="form-control" value={form.coAlarm} onChange={(e) => setForm({ ...form, coAlarm: e.target.value })}>
                <option>Certified CO alarm present</option>
                <option>Not present</option>
                <option>Unknown</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Additional Information</label>
              <textarea
                rows={3}
                className="form-control"
                placeholder="Optional notes (e.g., symptoms, room size)..."
                value={form.additionalInfo}
                onChange={(e) => setForm({ ...form, additionalInfo: e.target.value })}
              />
            </div>

            <Button type="submit" variant="primary">
              <ShieldCheck size={16} />
              Evaluate Demo Risk
            </Button>
          </div>
        </form>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Rule Engine Result</h2>
              <p className="card-subtitle">Deterministic frontend evaluation for {form.householdId}</p>
            </div>
            <StatusBadge status={assessment.badgeType} />
          </div>

          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div className="kv-grid">
              <div className="kv-box">
                <div className="kv-label">Risk Category</div>
                <div className="kv-val">{assessment.category}</div>
              </div>
              <div className="kv-box">
                <div className="kv-label">Illustrative Demo Score</div>
                <div className="kv-val">{assessment.demoScore} / 100 (Demo Only)</div>
              </div>
            </div>

            <div>
              <div className="text-xs font-bold text-muted" style={{ textTransform: 'uppercase', marginBottom: '0.4rem' }}>
                Triggered Rules
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {assessment.triggeredRules.map((r) => (
                  <div key={r} className="text-xs font-mono" style={{ padding: '0.5rem 0.75rem', background: 'var(--color-surface-subtle)', borderRadius: '6px' }}>
                    {r}
                  </div>
                ))}
              </div>
            </div>

            <div className="kv-box">
              <div className="kv-label">Explanation</div>
              <div className="text-sm mt-2">{assessment.explanation}</div>
            </div>

            <div
              style={{
                padding: '0.95rem 1rem',
                borderRadius: '10px',
                backgroundColor: assessment.badgeType === 'CRITICAL' ? 'var(--color-critical-soft)' : 'var(--color-info-soft)',
                border: `1px solid ${assessment.badgeType === 'CRITICAL' ? 'var(--color-critical-border)' : 'var(--color-info-border)'}`,
                display: 'flex',
                gap: '0.65rem',
                alignItems: 'flex-start'
              }}
            >
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
              <div className="text-sm">
                <strong>Recommended Next Action (Static Demo Guidance):</strong>
                <div style={{ marginTop: '0.25rem' }}>{assessment.recommendedAction}</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
