import React from 'react';
import {
  Flame,
  LayoutDashboard,
  CloudSnow,
  ClipboardCheck,
  ShieldCheck,
  BookOpen,
  UserCheck,
  Users,
  PhoneCall,
  User,
  LogOut,
  X
} from 'lucide-react';
import { getInitials } from '../../utils/authHelpers';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'weather', label: 'Weather & Alerts', icon: CloudSnow, badgeKey: 'unreadAlerts' },
  { id: 'checkin', label: 'Daily Safety Check-in', icon: ClipboardCheck },
  { id: 'status', label: 'My Safety Status', icon: ShieldCheck },
  { id: 'guide', label: 'Safety Guide', icon: BookOpen },
  { id: 'followup', label: 'ASHA Follow-up', icon: UserCheck },
  { id: 'family', label: 'My Family', icon: Users },
  { id: 'emergency', label: 'Emergency Help', icon: PhoneCall },
  { id: 'profile', label: 'My Profile', icon: User }
];

export default function FamilySidebar({
  activeTab,
  onSelectTab,
  unreadAlerts = 0,
  familyHeadName,
  householdId,
  mobileOpen,
  setMobileOpen,
  onLogout
}) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fam-backdrop"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside className={`fam-sidebar ${mobileOpen ? 'open' : ''}`} aria-label="Family dashboard navigation">
        <div className="fam-sidebar-header">
          <div className="flex items-center gap-3">
            <div className="brand-icon" style={{ width: '34px', height: '34px' }}>
              <Flame size={18} />
            </div>
            <div>
              <div style={{ fontFamily: 'var(--font-display)', fontWeight: 800, fontSize: '1rem', color: '#FFFFFF', letterSpacing: '0.04em' }}>
                KHIDKI
              </div>
              <div style={{ fontSize: '0.66rem', color: '#7DD3FC' }}>Family Safety Portal</div>
            </div>
          </div>

          <button
            type="button"
            className="fam-mobile-btn"
            style={{ color: '#94A3B8', padding: '4px' }}
            onClick={() => setMobileOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="fam-sidebar-nav">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const badge = item.badgeKey === 'unreadAlerts' && unreadAlerts > 0 ? unreadAlerts : null;
            return (
              <button
                key={item.id}
                type="button"
                className={`fam-nav-btn ${activeTab === item.id ? 'active' : ''}`}
                onClick={() => {
                  onSelectTab(item.id);
                  setMobileOpen(false);
                }}
              >
                <Icon size={17} style={{ flexShrink: 0 }} />
                <span>{item.label}</span>
                {badge && <span className="fam-nav-badge">{badge}</span>}
              </button>
            );
          })}

          <button
            type="button"
            className="fam-nav-btn logout-item"
            onClick={onLogout}
          >
            <LogOut size={17} style={{ flexShrink: 0 }} />
            <span>Logout</span>
          </button>
        </nav>

        <div className="fam-sidebar-footer">
          <div className="flex items-center gap-3">
            <div className="avatar-circle">{getInitials(familyHeadName)}</div>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: '0.82rem', fontWeight: 600, color: '#FFFFFF', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {familyHeadName}
              </div>
              <div style={{ fontSize: '0.68rem', color: '#7FA3C9' }} className="font-mono">
                {householdId}
              </div>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
