import React, { useState, useMemo } from 'react';
import toast from 'react-hot-toast';
import DashboardLayout from '../components/layout/DashboardLayout';
import SearchBar from '../components/common/SearchBar';
import StatusBadge from '../components/common/StatusBadge';
import Button from '../components/common/Button';
import Modal from '../components/common/Modal';
import { INITIAL_ALERTS } from '../data/alerts';
import { INITIAL_WORKERS } from '../data/workers';

export default function Alerts() {
  const [alerts, setAlerts] = useState(INITIAL_ALERTS);
  const [severityFilter, setSeverityFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [detailAlert, setDetailAlert] = useState(null);
  const [assignTarget, setAssignTarget] = useState(null);
  const [selectedWorker, setSelectedWorker] = useState(INITIAL_WORKERS[0].name);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return alerts.filter((a) => {
      const matchSev =
        severityFilter === 'All' ||
        (severityFilter === 'Resolved' ? a.status === 'Resolved' : a.severity === severityFilter && a.status !== 'Resolved');
      const matchStatus = !statusFilter || a.status === statusFilter;
      const matchQ =
        !q ||
        a.id.toLowerCase().includes(q) ||
        a.householdId.toLowerCase().includes(q) ||
        a.ward.toLowerCase().includes(q);
      return matchSev && matchStatus && matchQ;
    });
  }, [alerts, severityFilter, statusFilter, search]);

  const updateAlertStatus = (id, status) => {
    setAlerts((prev) => prev.map((a) => (a.id === id ? { ...a, status } : a)));
    toast.success(`Simulated alert ${id} marked as ${status}`);
  };

  const handleAssignWorker = () => {
    setAlerts((prev) =>
      prev.map((a) => (a.id === assignTarget.id ? { ...a, assignedWorker: selectedWorker } : a))
    );
    toast.success(`Assigned ${selectedWorker} to ${assignTarget.id} (Demo)`);
    setAssignTarget(null);
  };

  return (
    <DashboardLayout title="Live Safety Alerts" breadcrumb="Live Alerts">
      <div className="mb-6">
        <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Live Safety Alerts</h1>
        <p className="text-sm text-muted">
          Review household risk reports and coordinate appropriate follow-up. (Simulated alerts, not real emergency notifications.)
        </p>
      </div>

      <div className="flex flex-wrap gap-2 mb-4">
        {['All', 'Critical', 'Warning', 'Resolved'].map((cat) => (
          <Button
            key={cat}
            variant={severityFilter === cat ? 'primary' : 'outline'}
            size="sm"
            onClick={() => setSeverityFilter(cat)}
          >
            {cat}
          </Button>
        ))}
      </div>

      <div className="card mb-6">
        <div className="card-body flex flex-wrap gap-3 items-center">
          <SearchBar value={search} onChange={setSearch} placeholder="Search Alert ID, Household ID, or Ward..." style={{ flex: 1, minWidth: '220px' }} />
          <select className="form-control" style={{ width: 'auto' }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="Pending">Pending</option>
            <option value="Acknowledged">Acknowledged</option>
            <option value="Resolved">Resolved</option>
          </select>
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {filtered.length === 0 ? (
          <div className="card card-body text-muted" style={{ textAlign: 'center', padding: '2.5rem' }}>
            No simulated alerts match your filters.
          </div>
        ) : (
          filtered.map((a) => (
            <div key={a.id} className="card">
              <div className="card-body flex justify-between items-center flex-wrap gap-4">
                <div style={{ flex: 1, minWidth: '240px' }}>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono font-bold text-sm">{a.id}</span>
                    <span className="font-mono text-sm text-secondary">· {a.householdId}</span>
                    <StatusBadge status={a.severity} />
                    <StatusBadge status={a.status} />
                  </div>
                  <p className="text-sm mt-2">{a.description}</p>
                  <div className="text-xs text-muted mt-2">
                    {a.ward} · {a.datetime} · Assigned ASHA: <strong>{a.assignedWorker}</strong>
                  </div>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                  {a.status === 'Pending' && (
                    <Button variant="outline" size="sm" onClick={() => updateAlertStatus(a.id, 'Acknowledged')}>
                      Acknowledge
                    </Button>
                  )}
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setAssignTarget(a);
                      setSelectedWorker(a.assignedWorker);
                    }}
                  >
                    Assign ASHA
                  </Button>
                  {a.status !== 'Resolved' && (
                    <Button variant="safe" size="sm" onClick={() => updateAlertStatus(a.id, 'Resolved')}>
                      Mark Resolved
                    </Button>
                  )}
                  <Button variant="ghost" size="sm" onClick={() => setDetailAlert(a)}>
                    Details
                  </Button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      <Modal
        isOpen={Boolean(detailAlert)}
        onClose={() => setDetailAlert(null)}
        title={detailAlert ? `Alert ${detailAlert.id}` : ''}
        subtitle={detailAlert ? `Household ${detailAlert.householdId} · Simulated Alert` : ''}
        footer={<Button variant="primary" onClick={() => setDetailAlert(null)}>Close</Button>}
      >
        {detailAlert && (
          <div className="kv-grid">
            <div className="kv-box"><div className="kv-label">Ward</div><div className="kv-val">{detailAlert.ward}</div></div>
            <div className="kv-box"><div className="kv-label">Date &amp; Time</div><div className="kv-val">{detailAlert.datetime}</div></div>
            <div className="kv-box"><div className="kv-label">Severity</div><div className="kv-val"><StatusBadge status={detailAlert.severity} /></div></div>
            <div className="kv-box"><div className="kv-label">Status</div><div className="kv-val"><StatusBadge status={detailAlert.status} /></div></div>
            <div className="kv-box" style={{ gridColumn: '1 / -1' }}>
              <div className="kv-label">Description</div>
              <div className="text-sm mt-2">{detailAlert.description}</div>
            </div>
          </div>
        )}
      </Modal>

      <Modal
        isOpen={Boolean(assignTarget)}
        onClose={() => setAssignTarget(null)}
        title={assignTarget ? `Assign ASHA Worker (${assignTarget.id})` : ''}
        footer={
          <>
            <Button variant="outline" onClick={() => setAssignTarget(null)}>Cancel</Button>
            <Button variant="primary" onClick={handleAssignWorker}>Confirm Assignment</Button>
          </>
        }
      >
        <div className="form-group">
          <label className="form-label">Select Community Health Worker (Demo)</label>
          <select className="form-control" value={selectedWorker} onChange={(e) => setSelectedWorker(e.target.value)}>
            {INITIAL_WORKERS.map((w) => (
              <option key={w.id} value={w.name}>{w.name} — {w.ward} ({w.availability})</option>
            ))}
          </select>
        </div>
      </Modal>
    </DashboardLayout>
  );
}
