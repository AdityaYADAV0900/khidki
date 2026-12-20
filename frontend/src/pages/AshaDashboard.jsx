import React, { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Flame,
  Home,
  CalendarCheck,
  Clock,
  CheckCircle2,
  Sun,
  Moon,
  AlertTriangle,
  MessageSquarePlus,
  Send,
  Snowflake
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../hooks/useTheme';
import Snowfall from '../components/landing/Snowfall';
import UserProfileDropdown from '../components/layout/UserProfileDropdown';
import StatCard from '../components/common/StatCard';
import StatusBadge from '../components/common/StatusBadge';
import SearchBar from '../components/common/SearchBar';
import Button from '../components/common/Button';
import Modal from '../components/common/Modal';
import { ASHA_ASSIGNED_HOUSEHOLDS } from '../data/ashaFieldData';

export default function AshaDashboard() {
  const { user } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [households, setHouseholds] = useState(ASHA_ASSIGNED_HOUSEHOLDS);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [noteTarget, setNoteTarget] = useState(null);
  const [noteDraft, setNoteDraft] = useState('');
  const [concernTarget, setConcernTarget] = useState(null);
  const [concernText, setConcernText] = useState('');

  const stats = useMemo(() => {
    const todays = households.filter((h) => h.scheduledToday).length;
    const pending = households.filter((h) => h.visitStatus === 'Pending' || h.visitStatus === 'In Progress').length;
    const completed = households.filter((h) => h.visitStatus === 'Completed').length;
    return {
      assigned: households.length,
      todays,
      pending,
      completed
    };
  }, [households]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return households.filter((h) => {
      const matchQ = !q || h.id.toLowerCase().includes(q) || h.headName.toLowerCase().includes(q) || h.address.toLowerCase().includes(q);
      const matchStatus = !statusFilter || h.visitStatus === statusFilter;
      return matchQ && matchStatus;
    });
  }, [households, search, statusFilter]);

  const handleStatusChange = (id, nextStatus) => {
    setHouseholds((prev) =>
      prev.map((h) => (h.id === id ? { ...h, visitStatus: nextStatus } : h))
    );
    toast.success(`Updated ${id} visit status to ${nextStatus} (Demo)`);
  };

  const openNoteModal = (hh) => {
    setNoteTarget(hh);
    setNoteDraft(hh.followUpNotes || '');
  };

  const handleSaveNote = () => {
    setHouseholds((prev) =>
      prev.map((h) => (h.id === noteTarget.id ? { ...h, followUpNotes: noteDraft } : h))
    );
    toast.success(`Saved follow-up note for ${noteTarget.id} (Demo)`);
    setNoteTarget(null);
  };

  const handleSubmitConcern = (e) => {
    e.preventDefault();
    if (!concernText.trim()) {
      toast.error('Please enter details of the concern.');
      return;
    }
    toast.success(`Simulated concern for ${concernTarget.id} logged for Coordinator review.`);
    setConcernTarget(null);
    setConcernText('');
  };

  return (
    <div style={{ minHeight: '100vh', backgroundColor: 'var(--color-bg)', color: 'var(--color-text)', display: 'flex', flexDirection: 'column' }}>
      {/* ASHA Field Topbar */}
      <header className="topbar">
        <div className="topbar-left">
          <div className="flex items-center gap-3">
            <div className="brand-icon" style={{ width: '36px', height: '36px' }}>
              <Flame size={19} />
            </div>
            <div>
              <div style={{ fontFamily: 'var(--font-display)', fontWeight: 800, fontSize: '1rem', lineHeight: 1.1 }}>
                KHIDKI · ASHA Field Portal
              </div>
              <div className="text-xs text-muted">{user?.ward || 'Ward 1 - Rampur North'}</div>
            </div>
          </div>
        </div>

        <div className="topbar-right">
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() => navigate('/asha-home')}
          >
            <Home size={14} />
            <span className="hide-sm">ASHA Home</span>
          </button>

          <button
            type="button"
            className="icon-btn"
            onClick={toggleTheme}
            aria-label="Toggle theme"
          >
            {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
          </button>

          <UserProfileDropdown variant="dashboard" />
        </div>
      </header>

      <main className="page-content page-enter">
        <div className="demo-strip" role="note">
          <div className="flex items-center gap-2">
            <span className="demo-pill">ASHA FIELD DEMO</span>
            <span>
              Viewing assigned households for <strong>{user?.name || 'Sunita Devi'}</strong> (DEMO DATA). No real alerts or SMS are sent.
            </span>
          </div>
          <span className="badge badge-warning">Role: {user?.role}</span>
        </div>

        <section className="asha-dash-banner">
          <div className="asha-aurora-glow" />
          <Snowfall density={32} speedScale={0.55} />
          <div className="asha-dash-banner-content">
            <div>
              <div className="flex items-center gap-2 text-xs font-semibold" style={{ color: '#7DD3FC', marginBottom: '0.35rem' }}>
                <Snowflake size={14} />
                <span>WINTER FIELD OPERATIONS · {user?.ward || 'Ward 1 - Rampur North'}</span>
              </div>
              <h1 style={{ fontSize: '1.55rem', fontWeight: 800, color: '#FFFFFF' }}>Field Follow-up Dashboard</h1>
              <p className="text-sm" style={{ color: '#BAE6FD', marginTop: '0.2rem' }}>
                Manage your assigned winter safety visits, record follow-up notes, and escalate urgent concerns to the coordinator.
              </p>
            </div>
            <span className="badge badge-info" style={{ background: 'rgba(56, 189, 248, 0.2)', color: '#E0F2FE', borderColor: 'rgba(125, 211, 252, 0.4)' }}>
              Active Winter Duty (Demo)
            </span>
          </div>
        </section>

        {/* 4 Field KPIs */}
        <section className="grid-4 mb-6 asha-dash-kpis">
          <StatCard label="Assigned Households (Demo)" value={stats.assigned} tone="info" icon={Home} comparison="Your assigned ward cluster" />
          <StatCard label="Today's Visits (Demo)" value={stats.todays} tone="warning" icon={CalendarCheck} comparison="Scheduled for today" />
          <StatCard label="Pending Follow-ups" value={stats.pending} tone="critical" icon={Clock} comparison="Awaiting visit completion" />
          <StatCard label="Completed Visits" value={stats.completed} tone="safe" icon={CheckCircle2} comparison="Logged as completed" />
        </section>

        {/* Assigned Households List */}
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Assigned Households ({filtered.length})</h2>
              <p className="card-subtitle">Update visit status, add field notes, or report an urgent concern (DEMO DATA)</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <SearchBar value={search} onChange={setSearch} placeholder="Search ID, name, or lane..." style={{ minWidth: '210px' }} />
              <select
                className="form-control"
                style={{ width: 'auto', height: '38px' }}
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                aria-label="Filter by visit status"
              >
                <option value="">All Visit Statuses</option>
                <option value="Pending">Pending</option>
                <option value="In Progress">In Progress</option>
                <option value="Completed">Completed</option>
              </select>
            </div>
          </div>

          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {filtered.length === 0 ? (
              <div className="text-muted text-sm" style={{ textAlign: 'center', padding: '2rem' }}>
                No assigned households match your filter.
              </div>
            ) : (
              filtered.map((hh) => (
                <article
                  key={hh.id}
                  className="asha-hh-card"
                >
                  <div className="flex justify-between items-center flex-wrap gap-3">
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono font-bold text-sm">{hh.id}</span>
                        <span className="font-bold text-base">{hh.headName}</span>
                        <StatusBadge status={hh.riskLevel} />
                        <StatusBadge status={hh.visitStatus} />
                      </div>
                      <div className="text-xs text-muted" style={{ marginTop: '0.25rem' }}>
                        {hh.address} · Family size: {hh.familySize} · Heating: <strong>{hh.fuel}</strong> · Ventilation: <strong>{hh.ventilation}</strong>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 flex-wrap">
                      <select
                        className="form-control"
                        style={{ width: 'auto', height: '34px', fontSize: '0.78rem' }}
                        value={hh.visitStatus}
                        onChange={(e) => handleStatusChange(hh.id, e.target.value)}
                        aria-label={`Visit status for ${hh.id}`}
                      >
                        <option value="Pending">Pending</option>
                        <option value="In Progress">In Progress</option>
                        <option value="Completed">Completed</option>
                      </select>

                      <Button variant="outline" size="sm" onClick={() => openNoteModal(hh)}>
                        <MessageSquarePlus size={14} />
                        <span>Follow-up Note</span>
                      </Button>

                      <Button
                        variant="danger"
                        size="sm"
                        onClick={() => {
                          setConcernTarget(hh);
                          setConcernText('');
                        }}
                      >
                        <AlertTriangle size={14} />
                        <span>Report Concern</span>
                      </Button>
                    </div>
                  </div>

                  <div className="text-xs text-secondary">
                    <strong>Safety Context:</strong> {hh.safetyNotes}
                  </div>

                  {hh.followUpNotes && (
                    <div
                      className="text-xs"
                      style={{
                        padding: '0.55rem 0.75rem',
                        borderRadius: '8px',
                        background: 'var(--color-surface)',
                        border: '1px solid var(--border-color)'
                      }}
                    >
                      <strong>ASHA Note:</strong> {hh.followUpNotes}
                    </div>
                  )}
                </article>
              ))
            )}
          </div>
        </section>
      </main>

      {/* Follow-up Note Modal */}
      <Modal
        isOpen={Boolean(noteTarget)}
        onClose={() => setNoteTarget(null)}
        title={noteTarget ? `Follow-up Note · ${noteTarget.headName}` : ''}
        subtitle={noteTarget ? `${noteTarget.id} · ${noteTarget.address}` : ''}
        footer={
          <>
            <Button variant="outline" onClick={() => setNoteTarget(null)}>Cancel</Button>
            <Button variant="primary" onClick={handleSaveNote}>Save Note</Button>
          </>
        }
      >
        <div className="form-group">
          <label className="form-label">Field Visit &amp; Ventilation Guidance Notes (Demo)</label>
          <textarea
            rows={4}
            className="form-control"
            placeholder="Record observations, ventilation status, or family guidance..."
            value={noteDraft}
            onChange={(e) => setNoteDraft(e.target.value)}
          />
        </div>
      </Modal>

      {/* Report Emergency Concern Modal */}
      <Modal
        isOpen={Boolean(concernTarget)}
        onClose={() => setConcernTarget(null)}
        title={concernTarget ? `Report Concern to Coordinator (${concernTarget.id})` : ''}
        subtitle="Simulated escalation demo — does not contact real emergency services"
      >
        <form onSubmit={handleSubmitConcern} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div className="form-group">
            <label className="form-label">Describe the Urgent Concern</label>
            <textarea
              rows={4}
              className="form-control"
              placeholder="e.g., Resident unreachable, indoor coal burning in closed sleeping room..."
              value={concernText}
              onChange={(e) => setConcernText(e.target.value)}
              required
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setConcernTarget(null)}>Cancel</Button>
            <Button type="submit" variant="danger">
              <Send size={14} />
              <span>Send Demo Escalation</span>
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
