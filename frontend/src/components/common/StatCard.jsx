import React from 'react';

export default function StatCard({ label, value, pct, comparison, tone = 'info', icon: Icon }) {
  const toneStyles = {
    safe: { bg: 'var(--color-safe-soft)', color: 'var(--color-safe)' },
    warning: { bg: 'var(--color-warning-soft)', color: 'var(--color-warning)' },
    critical: { bg: 'var(--color-critical-soft)', color: 'var(--color-critical)' },
    info: { bg: 'var(--color-info-soft)', color: 'var(--color-info)' }
  };
  const style = toneStyles[tone] || toneStyles.info;

  return (
    <article className="stat-card">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-muted">{label}</span>
        {Icon && (
          <div className="stat-icon" style={{ backgroundColor: style.bg, color: style.color }}>
            <Icon size={18} />
          </div>
        )}
      </div>
      <div className="flex items-center justify-between gap-2">
        <span className="stat-value">{value}</span>
        {pct && <span className="badge badge-neutral">{pct}</span>}
      </div>
      {comparison && <div className="text-xs text-muted">{comparison}</div>}
    </article>
  );
}
