import React from 'react';
import toast from 'react-hot-toast';
import DashboardLayout from '../components/layout/DashboardLayout';
import Button from '../components/common/Button';
import { useTheme } from '../hooks/useTheme';
import { useLocalStorage } from '../hooks/useLocalStorage';

export default function Settings() {
  const { theme, setTheme } = useTheme();
  const [settings, setSettings] = useLocalStorage('khidki_react_settings', {
    platformName: 'KHIDKI – Angithi Alert',
    language: 'English + Hindi Prompts',
    dateFormat: 'DD MMM YYYY',
    criticalNotif: true,
    warningNotif: true,
    checkinReminders: true,
    profileName: 'Dr. Aarav Sharma',
    profileRole: 'Public Safety Coordinator (Demo)'
  });

  const handleSave = (e) => {
    e.preventDefault();
    toast.success('Demo preferences saved to browser localStorage');
  };

  return (
    <DashboardLayout title="Application Settings" breadcrumb="Settings">
      <div className="mb-6">
        <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Application Settings</h1>
        <p className="text-sm text-muted">Configure local demo preferences, theme, and notification options.</p>
      </div>

      <form onSubmit={handleSave} className="grid-2">
        <div className="card">
          <div className="card-header"><h2 className="card-title">General Preferences</h2></div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div className="form-group">
              <label className="form-label">Platform Name</label>
              <input
                type="text"
                className="form-control"
                value={settings.platformName}
                onChange={(e) => setSettings({ ...settings, platformName: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Language Preference</label>
              <select
                className="form-control"
                value={settings.language}
                onChange={(e) => setSettings({ ...settings, language: e.target.value })}
              >
                <option>English + Hindi Prompts</option>
                <option>Hindi Primary</option>
                <option>English Only</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Date Format</label>
              <select
                className="form-control"
                value={settings.dateFormat}
                onChange={(e) => setSettings({ ...settings, dateFormat: e.target.value })}
              >
                <option>DD MMM YYYY</option>
                <option>YYYY-MM-DD</option>
              </select>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header"><h2 className="card-title">Appearance &amp; Notifications</h2></div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div className="form-group">
              <label className="form-label">Theme Mode</label>
              <div className="flex gap-2">
                <Button variant={theme === 'light' ? 'primary' : 'outline'} size="sm" onClick={() => setTheme('light')}>
                  Light Mode
                </Button>
                <Button variant={theme === 'dark' ? 'primary' : 'outline'} size="sm" onClick={() => setTheme('dark')}>
                  Dark Mode
                </Button>
              </div>
            </div>

            <label className="flex items-center justify-between text-sm">
              <span>Critical Alert Notifications (Demo)</span>
              <input
                type="checkbox"
                checked={settings.criticalNotif}
                onChange={(e) => setSettings({ ...settings, criticalNotif: e.target.checked })}
              />
            </label>
            <label className="flex items-center justify-between text-sm">
              <span>Warning Notifications (Demo)</span>
              <input
                type="checkbox"
                checked={settings.warningNotif}
                onChange={(e) => setSettings({ ...settings, warningNotif: e.target.checked })}
              />
            </label>
            <label className="flex items-center justify-between text-sm">
              <span>Check-in Reminders (Demo)</span>
              <input
                type="checkbox"
                checked={settings.checkinReminders}
                onChange={(e) => setSettings({ ...settings, checkinReminders: e.target.checked })}
              />
            </label>
          </div>
        </div>

        <div className="card" style={{ gridColumn: '1 / -1' }}>
          <div className="card-header"><h2 className="card-title">Demo User Profile</h2></div>
          <div className="card-body grid-2">
            <div className="form-group">
              <label className="form-label">Display Name</label>
              <input
                type="text"
                className="form-control"
                value={settings.profileName}
                onChange={(e) => setSettings({ ...settings, profileName: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Role</label>
              <input
                type="text"
                className="form-control"
                value={settings.profileRole}
                onChange={(e) => setSettings({ ...settings, profileRole: e.target.value })}
              />
            </div>
          </div>
          <div className="modal-footer">
            <Button type="submit" variant="primary">Save Preferences</Button>
          </div>
        </div>
      </form>
    </DashboardLayout>
  );
}
