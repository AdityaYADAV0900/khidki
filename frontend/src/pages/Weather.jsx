import React from 'react';
import { Thermometer, ArrowDown, ArrowUp, CloudSnow, Droplets, Wind } from 'lucide-react';
import { ResponsiveContainer, LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import DashboardLayout from '../components/layout/DashboardLayout';
import StatCard from '../components/common/StatCard';
import { DEMO_WEATHER } from '../data/weather';
import { WARD_RISK_DATA } from '../data/dashboard';

export default function Weather() {
  return (
    <DashboardLayout title="Winter Weather Monitoring" breadcrumb="Weather Monitor">
      <div className="mb-6">
        <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Winter Weather Monitoring</h1>
        <p className="text-sm text-muted">
          View simulated cold-wave conditions and household preparedness indicators. (Fictional DEMO DATA — not real-time weather.)
        </p>
      </div>

      <section className="grid-3 mb-6">
        <StatCard label="Current Temp (Demo)" value={`${DEMO_WEATHER.currentTemp}°C`} tone="info" icon={Thermometer} comparison="Simulated evening reading" />
        <StatCard label="Minimum Temp (Demo)" value={`${DEMO_WEATHER.minTemp}°C`} tone="critical" icon={ArrowDown} comparison="Overnight low forecast" />
        <StatCard label="Maximum Temp (Demo)" value={`${DEMO_WEATHER.maxTemp}°C`} tone="warning" icon={ArrowUp} comparison="Daytime high forecast" />
        <StatCard label="Cold Wave Status" value="Active" tone="warning" icon={CloudSnow} comparison={DEMO_WEATHER.coldWaveStatus} />
        <StatCard label="Humidity (Demo)" value={`${DEMO_WEATHER.humidity}%`} tone="info" icon={Droplets} comparison="Simulated relative humidity" />
        <StatCard label="Wind Speed (Demo)" value={`${DEMO_WEATHER.windSpeed} km/h`} tone="safe" icon={Wind} comparison="Simulated surface wind" />
      </section>

      <section className="grid-2 mb-6">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">7-Day Temperature Trend (DEMO DATA)</h2>
              <p className="card-subtitle">Simulated daily min/max temperatures (°C)</p>
            </div>
          </div>
          <div className="card-body" style={{ height: '270px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={DEMO_WEATHER.sevenDayTrend}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="day" fontSize={12} />
                <YAxis fontSize={12} unit="°C" />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="max" name="Max °C" stroke="#F59E0B" strokeWidth={2.5} />
                <Line type="monotone" dataKey="min" name="Min °C" stroke="#2563EB" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Cold-Wave Alert History (DEMO DATA)</h2>
              <p className="card-subtitle">Simulated weekly advisory count</p>
            </div>
          </div>
          <div className="card-body" style={{ height: '270px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={DEMO_WEATHER.coldWaveHistory}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="week" fontSize={12} />
                <YAxis fontSize={12} />
                <Tooltip />
                <Bar dataKey="alerts" name="Cold-Wave Advisories" fill="#F59E0B" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      <section className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Ward-level Risk Map (Fictional Demo Coordinates)</h2>
              <p className="card-subtitle">Green: Lower risk · Orange: Warning · Red: Critical</p>
            </div>
          </div>
          <div className="card-body">
            <div style={{ height: '320px', borderRadius: '10px', overflow: 'hidden', border: '1px solid var(--border-color)' }}>
              <MapContainer center={[26.8467, 80.9462]} zoom={12} style={{ height: '100%', width: '100%' }}>
                <TileLayer
                  attribution="&copy; OpenStreetMap contributors"
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                {DEMO_WEATHER.wardMarkers.map((m) => (
                  <CircleMarker
                    key={m.ward}
                    center={[m.lat, m.lng]}
                    radius={12}
                    pathOptions={{ color: '#FFFFFF', weight: 2, fillColor: m.color, fillOpacity: 0.9 }}
                  >
                    <Popup>
                      <div style={{ fontSize: '12px', lineHeight: 1.4 }}>
                        <strong>{m.ward}</strong><br />
                        Risk: <b>{m.risk}</b><br />
                        {m.summary}<br />
                        <span style={{ color: '#64748B' }}>Fictional demo coordinates</span>
                      </div>
                    </Popup>
                  </CircleMarker>
                ))}
              </MapContainer>
            </div>
            <div className="flex gap-4 mt-4 text-xs">
              <span className="flex items-center gap-2"><span style={{ width: 10, height: 10, borderRadius: '50%', background: '#16A34A', display: 'inline-block' }} /> Lower Risk</span>
              <span className="flex items-center gap-2"><span style={{ width: 10, height: 10, borderRadius: '50%', background: '#F59E0B', display: 'inline-block' }} /> Warning</span>
              <span className="flex items-center gap-2"><span style={{ width: 10, height: 10, borderRadius: '50%', background: '#DC2626', display: 'inline-block' }} /> Critical</span>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Ward-wise Household Risk (DEMO DATA)</h2>
              <p className="card-subtitle">Preparedness comparison across wards</p>
            </div>
          </div>
          <div className="card-body" style={{ height: '340px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={WARD_RISK_DATA}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="ward" fontSize={12} />
                <YAxis fontSize={12} />
                <Tooltip />
                <Legend />
                <Bar dataKey="safe" name="Safe" fill="#16A34A" />
                <Bar dataKey="warning" name="Warning" fill="#F59E0B" />
                <Bar dataKey="critical" name="Critical" fill="#DC2626" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>
    </DashboardLayout>
  );
}
