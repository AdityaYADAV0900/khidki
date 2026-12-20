import React, { useState } from 'react';
import { Home, ShieldCheck, AlertTriangle, Flame } from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts';
import DashboardLayout from '../components/layout/DashboardLayout';
import StatCard from '../components/common/StatCard';
import RiskChart from '../components/dashboard/RiskChart';
import ActivityChart from '../components/dashboard/ActivityChart';
import RecentAlerts from '../components/dashboard/RecentAlerts';
import WeatherBanner from '../components/dashboard/WeatherBanner';
import {
  DASHBOARD_KPIS,
  RISK_DISTRIBUTION_DATA,
  WEEKLY_CHECKIN_DATA,
  WARD_RISK_DATA
} from '../data/dashboard';
import { INITIAL_ALERTS } from '../data/alerts';
import { DEMO_WEATHER } from '../data/weather';

const ICON_MAP = {
  home: Home,
  'shield-check': ShieldCheck,
  'alert-triangle': AlertTriangle,
  flame: Flame
};

export default function Dashboard() {
  const [dateRange, setDateRange] = useState('Tonight (Demo)');

  return (
    <DashboardLayout title="Winter Safety Overview" breadcrumb="Overview">
      <section className="flex justify-between items-center flex-wrap gap-4 mb-6">
        <div>
          <h1 style={{ fontSize: '1.55rem', fontWeight: 800 }}>Winter Safety Overview</h1>
          <p className="text-sm text-muted" style={{ marginTop: '0.2rem' }}>
            Monitor household safety, identify potential risks, and coordinate community protection.
          </p>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          <div className="text-xs text-muted">{DEMO_WEATHER.lastUpdated}</div>
          <select
            className="form-control"
            style={{ width: 'auto', height: '36px' }}
            value={dateRange}
            onChange={(e) => setDateRange(e.target.value)}
            aria-label="Select date range"
          >
            <option>Tonight (Demo)</option>
            <option>Last 7 Days (Demo)</option>
            <option>Last 30 Days (Demo)</option>
          </select>
        </div>
      </section>

      <WeatherBanner weather={DEMO_WEATHER} />

      <section className="grid-4 mb-6">
        {DASHBOARD_KPIS.map((kpi) => (
          <StatCard
            key={kpi.id}
            label={kpi.label}
            value={kpi.value}
            pct={kpi.pct}
            comparison={kpi.comparison}
            tone={kpi.tone}
            icon={ICON_MAP[kpi.icon]}
          />
        ))}
      </section>

      <section className="grid-2 mb-6">
        <RiskChart data={RISK_DISTRIBUTION_DATA} />
        <ActivityChart data={WEEKLY_CHECKIN_DATA} />
      </section>

      <section className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Ward-wise Safety Monitoring</h2>
              <p className="card-subtitle">Risk distribution across wards (DEMO DATA)</p>
            </div>
          </div>
          <div className="card-body" style={{ height: '300px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={WARD_RISK_DATA}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="ward" fontSize={12} />
                <YAxis fontSize={12} />
                <Tooltip />
                <Legend />
                <Bar dataKey="safe" name="Safe" stackId="a" fill="#16A34A" radius={[0, 0, 0, 0]} />
                <Bar dataKey="warning" name="Warning" stackId="a" fill="#F59E0B" />
                <Bar dataKey="critical" name="Critical" stackId="a" fill="#DC2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <RecentAlerts alerts={INITIAL_ALERTS} />
      </section>
    </DashboardLayout>
  );
}
