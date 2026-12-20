import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Menu, Search, Bell, Sun, Moon, Calendar, Home } from 'lucide-react';
import { INITIAL_ALERTS } from '../../data/alerts';
import { formatDisplayDate } from '../../utils/formatDate';
import UserProfileDropdown from './UserProfileDropdown';

export default function Navbar({ title, breadcrumb, theme, toggleTheme, onOpenMobile }) {
  const [searchQuery, setSearchQuery] = useState('');
  const [notifOpen, setNotifOpen] = useState(false);
  const notifRef = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    const handleOutside = (e) => {
      if (notifRef.current && !notifRef.current.contains(e.target)) setNotifOpen(false);
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const handleSearch = (e) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      navigate(`/households?q=${encodeURIComponent(searchQuery.trim())}`);
      setSearchQuery('');
    }
  };

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="icon-btn mobile-only-btn"
          onClick={onOpenMobile}
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </button>
        <div style={{ minWidth: 0, overflow: 'hidden' }}>
          <div
            className="text-xs text-muted"
            style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}
          >
            KHIDKI / {breadcrumb || title}
          </div>
          <div
            className="topbar-title"
            style={{ fontWeight: 700, fontSize: '1.02rem', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}
          >
            {title}
          </div>
        </div>
      </div>

      <div className="topbar-right">
        <button
          type="button"
          className="btn btn-outline btn-sm"
          onClick={() => navigate('/')}
          title="Return to Landing Home"
          aria-label="Return to Home Page"
        >
          <Home size={14} />
          <span className="hide-sm">Home</span>
        </button>

        <form onSubmit={handleSearch} className="hide-sm" style={{ position: 'relative', width: '220px' }}>
          <Search
            size={15}
            style={{
              position: 'absolute',
              left: '0.7rem',
              top: '50%',
              transform: 'translateY(-50%)',
              color: 'var(--color-text-muted)',
              pointerEvents: 'none'
            }}
          />
          <input
            type="search"
            className="form-control"
            style={{ height: '36px', paddingLeft: '2.1rem', fontSize: '0.8rem' }}
            placeholder="Search household ID..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="Global search"
          />
        </form>

        <div
          className="hide-sm flex items-center gap-2 text-xs text-secondary"
          style={{
            padding: '0.38rem 0.7rem',
            borderRadius: '999px',
            backgroundColor: 'var(--color-surface-subtle)',
            border: '1px solid var(--border-color)'
          }}
        >
          <Calendar size={13} />
          <span>{formatDisplayDate()}</span>
        </div>

        <button
          type="button"
          className="icon-btn"
          onClick={toggleTheme}
          aria-label="Toggle theme"
          title="Toggle light/dark mode"
        >
          {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
        </button>

        <div ref={notifRef} style={{ position: 'relative' }}>
          <button
            type="button"
            className="icon-btn"
            onClick={() => setNotifOpen((o) => !o)}
            aria-label="Notifications"
          >
            <Bell size={17} />
            <span
              style={{
                position: 'absolute',
                top: '6px',
                right: '7px',
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                backgroundColor: 'var(--color-critical)'
              }}
            />
          </button>

          {notifOpen && (
            <div className="dropdown-menu">
              <div
                style={{
                  padding: '0.75rem 1rem',
                  borderBottom: '1px solid var(--border-color)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontSize: '0.82rem',
                  fontWeight: 700
                }}
              >
                <span>Simulated Alerts (Demo)</span>
                <button
                  type="button"
                  style={{ color: 'var(--color-accent)', fontSize: '0.76rem' }}
                  onClick={() => {
                    setNotifOpen(false);
                    navigate('/alerts');
                  }}
                >
                  View all
                </button>
              </div>
              <div style={{ maxHeight: '280px', overflowY: 'auto' }}>
                {INITIAL_ALERTS.slice(0, 4).map((a) => (
                  <div
                    key={a.id}
                    onClick={() => {
                      setNotifOpen(false);
                      navigate('/alerts');
                    }}
                    style={{
                      padding: '0.75rem 1rem',
                      borderBottom: '1px solid var(--border-color)',
                      cursor: 'pointer',
                      fontSize: '0.78rem'
                    }}
                  >
                    <div className="flex justify-between font-semibold">
                      <span>{a.id} · {a.householdId}</span>
                      <span className="text-muted">{a.datetime.split(' ')[1]}</span>
                    </div>
                    <div className="text-secondary mt-2" style={{ marginTop: '3px' }}>{a.description}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <UserProfileDropdown variant="dashboard" />
      </div>
    </header>
  );
}
