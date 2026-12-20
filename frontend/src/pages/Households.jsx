import React, { useState, useMemo, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Home, CheckCircle2, Clock, AlertTriangle, RotateCcw } from 'lucide-react';
import toast from 'react-hot-toast';
import DashboardLayout from '../components/layout/DashboardLayout';
import StatCard from '../components/common/StatCard';
import SearchBar from '../components/common/SearchBar';
import StatusBadge from '../components/common/StatusBadge';
import Button from '../components/common/Button';
import Modal from '../components/common/Modal';
import { INITIAL_HOUSEHOLDS, WARDS } from '../data/households';
import { INITIAL_WORKERS } from '../data/workers';

export default function Households() {
  const [searchParams] = useSearchParams();
  const [households, setHouseholds] = useState(INITIAL_HOUSEHOLDS);
  const [search, setSearch] = useState(searchParams.get('q') || '');
  const [wardFilter, setWardFilter] = useState('');
  const [fuelFilter, setFuelFilter] = useState('');
  const [riskFilter, setRiskFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [selectedHH, setSelectedHH] = useState(null);
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState({ fuel: '', ventilation: '', assignedWorker: '' });

  useEffect(() => {
    const q = searchParams.get('q');
    if (q) setSearch(q);
  }, [searchParams]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return households.filter((h) => {
      const matchQ = !q || h.id.toLowerCase().includes(q) || h.headName.toLowerCase().includes(q);
      const matchWard = !wardFilter || h.ward === wardFilter;
      const matchFuel = !fuelFilter || h.fuel === fuelFilter;
      const matchRisk = !riskFilter || h.riskLevel === riskFilter;
      const matchStatus = !statusFilter || h.checkinStatus === statusFilter;
      return matchQ && matchWard && matchFuel && matchRisk && matchStatus;
    });
  }, [households, search, wardFilter, fuelFilter, riskFilter, statusFilter]);

  const summary = useMemo(() => {
    const completed = households.filter((h) => h.checkinStatus === 'Completed').length;
    const pending = households.filter((h) => h.checkinStatus !== 'Completed').length;
    const atRisk = households.filter((h) => h.riskLevel === 'CRITICAL' || h.riskLevel === 'WARNING').length;
    return { total: households.length, completed, pending, atRisk };
  }, [households]);

  const openDetails = (hh) => {
    setSelectedHH(hh);
    setEditMode(false);
    setEditForm({ fuel: hh.fuel, ventilation: hh.ventilation, assignedWorker: hh.assignedWorker });
  };

  const handleSaveEdit = () => {
    setHouseholds((prev) =>
      prev.map((h) =>
        h.id === selectedHH.id
          ? { ...h, fuel: editForm.fuel, ventilation: editForm.ventilation, assignedWorker: editForm.assignedWorker }
          : h
      )
    );
    setSelectedHH((prev) => ({ ...prev, ...editForm }));
    setEditMode(false);
    toast.success(`Updated demo record for ${selectedHH.id}`);
  };

  const resetFilters = () => {
    setSearch('');
    setWardFilter('');
    setFuelFilter('');
    setRiskFilter('');
    setStatusFilter('');
  };

  return (
    <DashboardLayout title="Household Monitoring" breadcrumb="Households">
      <div className="mb-6">
        <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Household Monitoring</h1>
        <p className="text-sm text-muted">Monitor household check-in status and self-reported heating conditions.</p>
      </div>

      <section className="grid-4 mb-6">
        <StatCard label="Total Households (Demo)" value={summary.total} tone="info" icon={Home} />
        <StatCard label="Completed Check-ins" value={summary.completed} tone="safe" icon={CheckCircle2} />
        <StatCard label="Pending Check-ins" value={summary.pending} tone="warning" icon={Clock} />
        <StatCard label="At-Risk Households" value={summary.atRisk} tone="critical" icon={AlertTriangle} />
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Household Registry (Fictional Demo Data)</h2>
            <p className="card-subtitle">Showing {filtered.length} of {households.length} households</p>
          </div>
          <Button variant="outline" size="sm" onClick={resetFilters}>
            <RotateCcw size={14} />
            Reset Filters
          </Button>
        </div>

        <div className="card-body">
          <div className="flex flex-wrap gap-2 mb-4">
            <SearchBar
              value={search}
              onChange={setSearch}
              placeholder="Search ID or head of household..."
              style={{ minWidth: '220px', flex: 1 }}
            />
            <select className="form-control" style={{ width: 'auto' }} value={wardFilter} onChange={(e) => setWardFilter(e.target.value)}>
              <option value="">All Wards</option>
              {WARDS.map((w) => <option key={w} value={w}>{w}</option>)}
            </select>
            <select className="form-control" style={{ width: 'auto' }} value={fuelFilter} onChange={(e) => setFuelFilter(e.target.value)}>
              <option value="">All Fuels</option>
              {['Coal', 'Wood', 'LPG', 'Electric heater', 'None'].map((f) => <option key={f} value={f}>{f}</option>)}
            </select>
            <select className="form-control" style={{ width: 'auto' }} value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
              <option value="">All Risk Levels</option>
              {['SAFE', 'WARNING', 'CRITICAL', 'INCOMPLETE'].map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
            <select className="form-control" style={{ width: 'auto' }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Check-in Status</option>
              <option value="Completed">Completed</option>
              <option value="Pending">Pending</option>
            </select>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Household ID</th>
                  <th>Head of Household</th>
                  <th>Ward</th>
                  <th>Contact Number</th>
                  <th>Heating Fuel</th>
                  <th>Ventilation</th>
                  <th>Last Check-in</th>
                  <th>Risk Level</th>
                  <th>Assigned ASHA</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.length === 0 ? (
                  <tr>
                    <td colSpan={10} style={{ textAlign: 'center', padding: '2rem' }} className="text-muted">
                      No households match the selected filters.
                    </td>
                  </tr>
                ) : (
                  filtered.map((h) => (
                    <tr key={h.id} className="clickable" onClick={() => openDetails(h)}>
                      <td className="font-mono font-bold">{h.id}</td>
                      <td className="font-semibold">{h.headName}</td>
                      <td>{h.ward}</td>
                      <td className="text-xs font-mono">{h.contact}</td>
                      <td>{h.fuel}</td>
                      <td>{h.ventilation}</td>
                      <td className="text-xs text-muted">{h.lastCheckin}</td>
                      <td><StatusBadge status={h.riskLevel} /></td>
                      <td>{h.assignedWorker}</td>
                      <td>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            openDetails(h);
                          }}
                        >
                          Details
                        </Button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <Modal
        isOpen={Boolean(selectedHH)}
        onClose={() => setSelectedHH(null)}
        title={selectedHH ? `${selectedHH.headName} (${selectedHH.id})` : ''}
        subtitle={selectedHH ? `${selectedHH.ward} · Fictional Demo Record` : ''}
        footer={
          selectedHH && (
            <>
              {editMode ? (
                <>
                  <Button variant="outline" onClick={() => setEditMode(false)}>Cancel</Button>
                  <Button variant="primary" onClick={handleSaveEdit}>Save Changes</Button>
                </>
              ) : (
                <>
                  <Button variant="outline" onClick={() => setEditMode(true)}>Edit Record</Button>
                  <Button variant="primary" onClick={() => setSelectedHH(null)}>Close</Button>
                </>
              )}
            </>
          )
        }
      >
        {selectedHH && (
          <>
            <div className="flex items-center justify-between">
              <StatusBadge status={selectedHH.riskLevel} />
              <span className="text-xs text-muted">Family Size: {selectedHH.familySize} members</span>
            </div>

            {editMode ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                <div className="form-group">
                  <label className="form-label">Heating Fuel</label>
                  <select className="form-control" value={editForm.fuel} onChange={(e) => setEditForm({ ...editForm, fuel: e.target.value })}>
                    {['Coal', 'Wood', 'LPG', 'Electric heater', 'None'].map((f) => <option key={f}>{f}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Ventilation Status</label>
                  <select className="form-control" value={editForm.ventilation} onChange={(e) => setEditForm({ ...editForm, ventilation: e.target.value })}>
                    {['Open', 'Closed', 'Unknown'].map((v) => <option key={v}>{v}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Assigned ASHA Worker</label>
                  <select className="form-control" value={editForm.assignedWorker} onChange={(e) => setEditForm({ ...editForm, assignedWorker: e.target.value })}>
                    {INITIAL_WORKERS.map((w) => <option key={w.id} value={w.name}>{w.name}</option>)}
                  </select>
                </div>
              </div>
            ) : (
              <>
                <div className="kv-grid">
                  <div className="kv-box">
                    <div className="kv-label">Heating Fuel</div>
                    <div className="kv-val">{selectedHH.fuel}</div>
                  </div>
                  <div className="kv-box">
                    <div className="kv-label">Ventilation Response</div>
                    <div className="kv-val">{selectedHH.ventilation}</div>
                  </div>
                  <div className="kv-box">
                    <div className="kv-label">Assigned Worker</div>
                    <div className="kv-val">{selectedHH.assignedWorker}</div>
                  </div>
                  <div className="kv-box">
                    <div className="kv-label">Contact (Demo)</div>
                    <div className="kv-val font-mono">{selectedHH.contact}</div>
                  </div>
                </div>

                <div className="kv-box">
                  <div className="kv-label">Risk Assessment Explanation</div>
                  <div className="text-sm mt-2">{selectedHH.explanation}</div>
                </div>

                <div>
                  <div className="text-xs font-bold text-muted" style={{ textTransform: 'uppercase', marginBottom: '0.4rem' }}>
                    Self-Reported Risk Factors
                  </div>
                  {selectedHH.riskFactors.length === 0 ? (
                    <span className="text-xs text-muted">None reported</span>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {selectedHH.riskFactors.map((rf) => <span key={rf} className="badge badge-warning">{rf}</span>)}
                    </div>
                  )}
                </div>

                <div>
                  <div className="text-xs font-bold text-muted" style={{ textTransform: 'uppercase', marginBottom: '0.4rem' }}>
                    Check-in History
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    {selectedHH.history.map((item) => (
                      <div key={item} className="text-xs" style={{ padding: '0.5rem 0.7rem', border: '1px solid var(--border-color)', borderRadius: '6px' }}>
                        {item}
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </>
        )}
      </Modal>
    </DashboardLayout>
  );
}
