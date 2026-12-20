import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { LayoutDashboard, LogOut, UserCheck, ChevronDown, Shield } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../../context/AuthContext';
import { getInitials, ROLES } from '../../utils/authHelpers';

export default function UserProfileDropdown({ variant = 'dashboard' }) {
  const { user, logout, getDashboardPathForRole } = useAuth();
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    const handleOutside = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  if (!user) return null;

  const isAdmin = user.role === ROLES.ADMIN;
  const isFamily = user.role === ROLES.FAMILY;
  const initials = getInitials(user.name);
  const isLanding = variant === 'landing';

  const handleGoDashboard = () => {
    setOpen(false);
    navigate(getDashboardPathForRole(user.role));
  };

  const handleProfileInfo = () => {
    setOpen(false);
    if (isAdmin) {
      navigate('/settings');
    } else if (isFamily) {
      navigate('/family-dashboard');
    } else {
      toast.success(`Signed in as ${user.name} (${user.role} · Demo)`);
    }
  };

  const handleLogout = () => {
    setOpen(false);
    logout();
    toast.success('Logged out successfully.');
    navigate('/', { replace: true });
  };

  return (
    <div ref={wrapRef} style={{ position: 'relative' }}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-label="User profile menu"
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '0.55rem',
          padding: '0.32rem 0.65rem 0.32rem 0.38rem',
          borderRadius: '9999px',
          border: isLanding ? '1px solid rgba(125, 211, 252, 0.28)' : '1px solid var(--border-color)',
          background: isLanding ? 'rgba(11, 23, 51, 0.78)' : 'var(--color-surface)',
          color: isLanding ? '#F0F7FF' : 'var(--color-text)',
          transition: 'all 150ms ease'
        }}
      >
        <span
          style={{
            width: '28px',
            height: '28px',
            borderRadius: '50%',
            background: isAdmin ? 'linear-gradient(135deg, #0284C7, #163366)' : 'linear-gradient(135deg, #F59E0B, #D97706)',
            color: isAdmin ? '#FFFFFF' : '#101B33',
            fontSize: '0.72rem',
            fontWeight: 800,
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}
        >
          {initials}
        </span>
        <span className="hide-sm" style={{ fontSize: '0.8rem', fontWeight: 600 }}>
          {user.name}
        </span>
        <ChevronDown size={14} style={{ opacity: 0.75 }} />
      </button>

      {open && (
        <div
          className="dropdown-menu"
          style={{
            width: '250px',
            padding: '0.5rem',
            background: 'var(--color-surface)',
            color: 'var(--color-text)'
          }}
        >
          <div style={{ padding: '0.6rem 0.65rem', borderBottom: '1px solid var(--border-color)', marginBottom: '0.35rem' }}>
            <div style={{ fontWeight: 700, fontSize: '0.86rem' }}>{user.name}</div>
            <div className="text-xs text-muted" style={{ marginTop: '2px' }}>{user.email}</div>
            <div style={{ marginTop: '0.45rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <span className={`badge ${isAdmin ? 'badge-info' : 'badge-warning'}`}>
                <Shield size={10} />
                {user.role}
              </span>
              <span className="text-xs text-muted">DEMO</span>
            </div>
          </div>

          <button
            type="button"
            className="btn btn-ghost btn-sm"
            style={{ width: '100%', justifyContent: 'flex-start', padding: '0.5rem 0.65rem' }}
            onClick={handleGoDashboard}
          >
            <LayoutDashboard size={15} />
            <span>{isAdmin ? 'Admin Dashboard' : isFamily ? 'Family Dashboard' : 'ASHA Dashboard'}</span>
          </button>

          <button
            type="button"
            className="btn btn-ghost btn-sm"
            style={{ width: '100%', justifyContent: 'flex-start', padding: '0.5rem 0.65rem' }}
            onClick={handleProfileInfo}
          >
            <UserCheck size={15} />
            <span>Profile (Demo)</span>
          </button>

          <div style={{ borderTop: '1px solid var(--border-color)', marginTop: '0.35rem', paddingTop: '0.35rem' }}>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ width: '100%', justifyContent: 'flex-start', padding: '0.5rem 0.65rem', color: 'var(--color-critical)' }}
              onClick={handleLogout}
            >
              <LogOut size={15} />
              <span>Logout</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
