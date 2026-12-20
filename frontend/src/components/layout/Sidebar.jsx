import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Home,
  BellRing,
  Mic,
  ShieldCheck,
  Users,
  CloudSnow,
  BarChart3,
  Settings,
  Flame,
  PanelLeftClose,
  PanelLeftOpen
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { getInitials } from '../../utils/authHelpers';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard, section: 'Monitoring' },
  { to: '/households', label: 'Households', icon: Home, section: 'Monitoring' },
  { to: '/alerts', label: 'Live Alerts', icon: BellRing, section: 'Monitoring', badge: 3 },
  { to: '/voice-checkins', label: 'Voice Check-ins', icon: Mic, section: 'AI & Safety' },
  { to: '/nami-console', label: 'Nami Live AI', icon: Mic, section: 'AI & Safety', badge: 'LIVE' },
  { to: '/risk-assessment', label: 'Risk Assessment', icon: ShieldCheck, section: 'AI & Safety' },
  { to: '/asha-workers', label: 'ASHA Workers', icon: Users, section: 'Community' },
  { to: '/weather', label: 'Weather Monitor', icon: CloudSnow, section: 'Community' },
  { to: '/reports', label: 'Reports & Analytics', icon: BarChart3, section: 'Community' },
  { to: '/settings', label: 'Settings', icon: Settings, section: 'System' }
];

export default function Sidebar({ collapsed, setCollapsed, mobileOpen, setMobileOpen }) {
  const { user } = useAuth();
  let lastSection = '';

  return (
    <>
      {mobileOpen && (
        <div
          className="sidebar-backdrop"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}
      <aside className={`sidebar ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'mobile-open' : ''}`}>
        <div className="sidebar-header">
          <NavLink to="/dashboard" className="brand-wrap" onClick={() => setMobileOpen(false)}>
            <div className="brand-icon">
              <Flame size={20} />
            </div>
            <div className="brand-meta">
              <span className="brand-title">KHIDKI</span>
              <span className="brand-sub">Angithi Alert · Safety</span>
            </div>
          </NavLink>
          <button
            type="button"
            className="desktop-only-btn"
            style={{ color: '#94A3B8', padding: '4px' }}
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const showSection = item.section !== lastSection;
            lastSection = item.section;

            return (
              <React.Fragment key={item.to}>
                {showSection && <div className="sidebar-section">{item.section}</div>}
                <NavLink
                  to={item.to}
                  className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                  onClick={() => setMobileOpen(false)}
                  title={item.label}
                >
                  <Icon size={18} style={{ flexShrink: 0 }} />
                  <span className="nav-label">{item.label}</span>
                  {item.badge && <span className="nav-badge">{item.badge}</span>}
                </NavLink>
              </React.Fragment>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="avatar-circle">{getInitials(user?.name || 'Admin')}</div>
          <div className="sidebar-user-meta">
            <span style={{ fontSize: '0.82rem', fontWeight: 600, color: '#FFFFFF' }}>{user?.name || 'Dr. Aarav Sharma'}</span>
            <span style={{ fontSize: '0.7rem', color: '#94A3B8' }}>{user?.role || 'ADMIN'} (Demo)</span>
          </div>
        </div>
      </aside>
    </>
  );
}
