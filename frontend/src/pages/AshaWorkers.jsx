import React, { useState, useMemo } from 'react';
import toast from 'react-hot-toast';
import DashboardLayout from '../components/layout/DashboardLayout';
import SearchBar from '../components/common/SearchBar';
import StatusBadge from '../components/common/StatusBadge';
import Button from '../components/common/Button';
import Modal from '../components/common/Modal';
import { INITIAL_WORKERS } from '../data/workers';
import { WARDS, INITIAL_HOUSEHOLDS } from '../data/households';

export default function AshaWorkers() {
  const [workers, setWorkers] = useState(INITIAL_WORKERS);
  const [search, setSearch] = useState('');
  const [wardFilter, setWardFilter] = useState('');
  const [profileWorker, setProfileWorker] = useState(null);
  const [assignWorker, setAssignWorker] = useState(null);
  const [selectedHH, setSelectedHH] = useState(INITIAL_HOUSEHOLDS[0].id);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return workers.filter((w) => {
      const matchQ = !q || w.name.toLowerCase().includes(q) || w.id.toLowerCase().includes(q);
      const matchWard = !wardFilter || w.ward === wardFilter;
      return matchQ && matchWard;
    });
  }, [workers, search, wardFilter]);

  const handleAssignHousehold = () => {
    setWorkers((prev) =>
      prev.map((w) =>
        w.id === assignWorker.id
          ? {
              ...w,
              assignedHouseholds: w.assignedHouseholds + 1,
              pendingVisits: w.pendingVisits + 1,
              pendingTasks: [`Visit ${selectedHH} (Demo assigned)`, ...w.pendingTasks]
            }
          : w
      )
    );
    toast.success(`Assigned ${selectedHH} to ${assignWorker.name} (Demo)`);
    setAssignWorker(null);
  };

  const handleCompleteVisit = (workerId) => {
    setWorkers((prev) =>
      prev.map((w) =>
        w.id === workerId && w.pendingVisits > 0
          ? { ...w, completedVisits: w.completedVisits + 1, pendingVisits: w.pendingVisits - 1 }
          : w
      )
    );
    toast.success('Updated demo visit status');
  };

  return (
    <DashboardLayout title="Community Health Workers" breadcrumb="ASHA Workers">
      <div className="mb-6">
        <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Community Health Workers</h1>
        <p className="text-sm text-muted">Coordinate household safety follow-ups with assigned community workers (Fictional Demo Data).</p>
      </div>

      <div className="card mb-6">
        <div className="card-body flex flex-wrap gap-3 items-center">
          <SearchBar value={search} onChange={setSearch} placeholder="Search worker name or ID..." style={{ flex: 1, minWidth: '220px' }} />
          <select className="form-control" style={{ width: 'auto' }} value={wardFilter} onChange={(e) => setWardFilter(e.target.value)}>
            <option value="">All Wards</option>
            {WARDS.map((w) => <option key={w} value={w}>{w}</option>)}
          </select>
        </div>
      </div>

      <div className="grid-3">
        {filtered.map((w) => {
          const initials = w.name.split(' ').map((n) => n[0]).join('');
          return (
            <article key={w.id} className="card">
              <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
                <div className="flex justify-between items-center">
                  <div className="flex items-center gap-3">
                    <div className="avatar-circle" style={{ width: '42px', height: '42px' }}>{initials}</div>
                    <div>
                      <div className="font-bold text-sm">{w.name}</div>
                      <div className="text-xs font-mono text-muted">{w.id}</div>
                    </div>
                  </div>
                  <StatusBadge status={w.availability} />
                </div>

                <div className="text-xs text-secondary">{w.ward} · <span className="font-mono">{w.contact}</span></div>

                <div className="kv-grid">
                  <div className="kv-box"><div className="kv-label">Assigned</div><div className="kv-val">{w.assignedHouseholds}</div></div>
                  <div className="kv-box"><div className="kv-label">Completed</div><div className="kv-val">{w.completedVisits}</div></div>
                  <div className="kv-box"><div className="kv-label">Pending Visits</div><div className="kv-val">{w.pendingVisits}</div></div>
                  <div className="kv-box"><div className="kv-label">Completion</div><div className="kv-val">{Math.round((w.completedVisits / Math.max(1, w.completedVisits + w.pendingVisits)) * 100)}%</div></div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" size="sm" onClick={() => setProfileWorker(w)}>View Profile</Button>
                  <Button variant="outline" size="sm" onClick={() => setAssignWorker(w)}>Assign Household</Button>
                  {w.pendingVisits > 0 && (
                    <Button variant="safe" size="sm" onClick={() => handleCompleteVisit(w.id)}>+1 Visit Done</Button>
                  )}
                </div>
              </div>
            </article>
          );
        })}
      </div>

      <Modal
        isOpen={Boolean(profileWorker)}
        onClose={() => setProfileWorker(null)}
        title={profileWorker ? profileWorker.name : ''}
        subtitle={profileWorker ? `${profileWorker.id} · ${profileWorker.ward}` : ''}
        footer={<Button variant="primary" onClick={() => setProfileWorker(null)}>Close</Button>}
      >
        {profileWorker && (
          <>
            <div className="kv-grid">
              <div className="kv-box"><div className="kv-label">Availability</div><div className="kv-val"><StatusBadge status={profileWorker.availability} /></div></div>
              <div className="kv-box"><div className="kv-label">Contact (Fake)</div><div className="kv-val font-mono">{profileWorker.contact}</div></div>
              <div className="kv-box"><div className="kv-label">Assigned Households</div><div className="kv-val">{profileWorker.assignedHouseholds}</div></div>
              <div className="kv-box">
                <div className="kv-label">Visit Completion</div>
                <div className="kv-val">{Math.round((profileWorker.completedVisits / Math.max(1, profileWorker.completedVisits + profileWorker.pendingVisits)) * 100)}%</div>
              </div>
            </div>

            <div>
              <div className="text-xs font-bold text-muted" style={{ textTransform: 'uppercase', marginBottom: '0.4rem' }}>Pending Tasks</div>
              {profileWorker.pendingTasks.map((t) => (
                <div key={t} className="text-xs" style={{ padding: '0.45rem 0.7rem', border: '1px solid var(--border-color)', borderRadius: '6px', marginBottom: '0.35rem' }}>{t}</div>
              ))}
            </div>

            <div>
              <div className="text-xs font-bold text-muted" style={{ textTransform: 'uppercase', marginBottom: '0.4rem' }}>Recent Activity</div>
              {profileWorker.recentActivity.map((a) => (
                <div key={a} className="text-xs" style={{ padding: '0.45rem 0.7rem', background: 'var(--color-surface-subtle)', borderRadius: '6px', marginBottom: '0.35rem' }}>{a}</div>
              ))}
            </div>
          </>
        )}
      </Modal>

      <Modal
        isOpen={Boolean(assignWorker)}
        onClose={() => setAssignWorker(null)}
        title={assignWorker ? `Assign Household to ${assignWorker.name}` : ''}
        footer={
          <>
            <Button variant="outline" onClick={() => setAssignWorker(null)}>Cancel</Button>
            <Button variant="primary" onClick={handleAssignHousehold}>Assign</Button>
          </>
        }
      >
        <div className="form-group">
          <label className="form-label">Select Household (Demo)</label>
          <select className="form-control" value={selectedHH} onChange={(e) => setSelectedHH(e.target.value)}>
            {INITIAL_HOUSEHOLDS.map((h) => (
              <option key={h.id} value={h.id}>{h.id} — {h.headName} ({h.ward})</option>
            ))}
          </select>
        </div>
      </Modal>
    </DashboardLayout>
  );
}
