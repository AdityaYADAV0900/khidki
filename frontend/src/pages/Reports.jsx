import React, { useState, useMemo } from 'react';
import { Download, CheckCircle2, AlertTriangle, Flame, Users, ClipboardCheck } from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from 'recharts';
import DashboardLayout from '../components/layout/DashboardLayout';
import StatCard from '../components/common/StatCard';
import Button from '../components/common/Button';
import { INITIAL_HOUSEHOLDS, WARDS } from '../data/households';
import { INITIAL_WORKERS } from '../data/workers';
import { RISK_DISTRIBUTION_DATA, WARD_RISK_DATA } from '../data/dashboard';
import { exportToCSV } from '../utils/exportCSV';

const MONTHLY_TREND = [
  { month: 'Oct', checkins: 1120 },
  { month: 'Nov', checkins: 1840 },
  { month: 'Dec', checkins: 2265 }
];

const FUEL_DISTRIBUTION = [
  { fuel: 'Coal', count: 680 },
  { fuel: 'Wood', count: 510 },
  { fuel: 'Electric', count: 620 },
  { fuel: 'LPG', count: 390 },
  { fuel: 'None', count: 250 }
];

export default function Reports() {
  const [dateRange, setDateRange] = useState('Last 30 Days (Demo)');
  const [wardFilter, setWardFilter] = useState('');
  const [riskFilter, setRiskFilter] = useState('');

  const filteredRows = useMemo(() => {
    return INITIAL_HOUSEHOLDS.filter((h) => {
      const matchWard = !wardFilter || h.ward === wardFilter;
      const matchRisk = !riskFilter || h.riskLevel === riskFilter;
      return matchWard && matchRisk;
    });
  }, [wardFilter, riskFilter]);

  const handleExport = () => {
    exportToCSV(
      'khidki-demo-report.csv',
      ['Demo Notice', 'Household ID', 'Head of Household', 'Ward', 'Fuel', 'Ventilation', 'Risk Level', 'Assigned ASHA'],
      filteredRows.map((h) => [
        'DEMO DATA',
        h.id,
        h.headName,
        h.ward,
        h.fuel,
        h.ventilation,
        h.riskLevel,
        h.assignedWorker
      ])
    );
  };

  return (
    <DashboardLayout title="Reports & Analytics" breadcrumb="Reports">
      <div className="flex justify-between items-center flex-wrap gap-4 mb-6">
        <div>
          <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Reports &amp; Analytics</h1>
          <p className="text-sm text-muted">Understand community check-in activity and reported household risk patterns (DEMO DATA).</p>
        </div>
        <Button variant="primary" onClick={handleExport}>
          <Download size={16} /> Export Demo CSV
        </Button>
      </div>

      <div className="card mb-6">
        <div className="card-body flex flex-wrap gap-3 items-center">
          <select className="form-control" style={{ width: 'auto' }} value={dateRange} onChange={(e) => setDateRange(e.target.value)}>
            <option>Last 7 Days (Demo)</option>
            <option>Last 30 Days (Demo)</option>
            <option>Winter Season (Demo)</option>
          </select>
          <select className="form-control" style={{ width: 'auto' }} value={wardFilter} onChange={(e) => setWardFilter(e.target.value)}>
            <option value="">All Wards</option>
            {WARDS.map((w) => <option key={w} value={w}>{w}</option>)}
          </select>
          <select className="form-control" style={{ width: 'auto' }} value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
            <option value="">All Risk Categories</option>
            {['SAFE', 'WARNING', 'CRITICAL', 'INCOMPLETE'].map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
          <span className="text-xs text-muted">Matching demo records for CSV: <strong>{filteredRows.length}</strong></span>
        </div>
      </div>

      <section className="grid-4 mb-6">
        <StatCard label="Total Check-ins (Demo)" value="2,265" tone="info" icon={ClipboardCheck} />
        <StatCard label="Completion Rate" value="92.4%" tone="safe" icon={CheckCircle2} />
        <StatCard label="Warning Reports" value="480" tone="warning" icon={AlertTriangle} />
        <StatCard label="Critical Reports" value="150" tone="critical" icon={Flame} />
      </section>

      <section className="grid-2 mb-6">
        <div className="card">
          <div className="card-header"><h2 className="card-title">Monthly Check-in Trend (Demo)</h2></div>
          <div className="card-body" style={{ height: '260px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={MONTHLY_TREND}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="month" fontSize={12} />
                <YAxis fontSize={12} />
                <Tooltip />
                <Line type="monotone" dataKey="checkins" name="Check-ins" stroke="#2563EB" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header"><h2 className="card-title">Risk Distribution (Demo)</h2></div>
          <div className="card-body" style={{ height: '260px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={RISK_DISTRIBUTION_DATA} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80}>
                  {RISK_DISTRIBUTION_DATA.map((e) => <Cell key={e.name} fill={e.color} />)}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      <section className="grid-3">
        <div className="card">
          <div className="card-header"><h2 className="card-title">Ward-wise Risk Comparison</h2></div>
          <div className="card-body" style={{ height: '250px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={WARD_RISK_DATA}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="ward" fontSize={11} />
                <YAxis fontSize={11} />
                <Tooltip />
                <Bar dataKey="safe" fill="#16A34A" />
                <Bar dataKey="warning" fill="#F59E0B" />
                <Bar dataKey="critical" fill="#DC2626" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header"><h2 className="card-title">Fuel Usage Distribution (Demo)</h2></div>
          <div className="card-body" style={{ height: '250px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={FUEL_DISTRIBUTION}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="fuel" fontSize={11} />
                <YAxis fontSize={11} />
                <Tooltip />
                <Bar dataKey="count" name="Households" fill="#101B33" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title"><Users size={16} /> ASHA Worker Performance</h2>
          </div>
          <div className="card-body" style={{ height: '250px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={INITIAL_WORKERS}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" fontSize={10} />
                <YAxis fontSize={11} />
                <Tooltip />
                <Bar dataKey="completedVisits" name="Completed Visits" fill="#16A34A" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>
    </DashboardLayout>
  );
}
