import React from 'react';
import { ResponsiveContainer, PieChart, Pie, Cell, Tooltip, Legend } from 'recharts';

export default function RiskChart({ data }) {
  const total = data.reduce((acc, item) => acc + item.value, 0);

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Risk Distribution</h2>
          <p className="card-subtitle">Household breakdown (DEMO DATA)</p>
        </div>
      </div>
      <div className="card-body" style={{ height: '270px' }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="46%"
              innerRadius={56}
              outerRadius={82}
              paddingAngle={3}
            >
              {data.map((entry) => (
                <Cell key={entry.name} fill={entry.color} />
              ))}
            </Pie>
            <Tooltip
              formatter={(value) => [`${value} (${((value / total) * 100).toFixed(1)}%)`, 'Households']}
            />
            <Legend />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
