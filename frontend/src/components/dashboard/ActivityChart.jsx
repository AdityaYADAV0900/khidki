import React from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from 'recharts';

export default function ActivityChart({ data }) {
  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Weekly Check-in Activity</h2>
          <p className="card-subtitle">Completed, missed &amp; escalated (DEMO DATA)</p>
        </div>
      </div>
      <div className="card-body" style={{ height: '270px' }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
            <XAxis dataKey="day" fontSize={12} />
            <YAxis fontSize={12} />
            <Tooltip />
            <Legend />
            <Line type="monotone" dataKey="completed" name="Completed" stroke="#16A34A" strokeWidth={2.5} dot={{ r: 3 }} />
            <Line type="monotone" dataKey="missed" name="Missed" stroke="#F59E0B" strokeWidth={2} dot={{ r: 3 }} />
            <Line type="monotone" dataKey="escalated" name="Escalated" stroke="#DC2626" strokeWidth={2} dot={{ r: 3 }} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
