import React, { useState } from 'react';
import Sidebar from './Sidebar';
import Navbar from './Navbar';
import { useTheme } from '../../hooks/useTheme';

export default function DashboardLayout({ title, breadcrumb, children }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="app-shell">
      <Sidebar
        collapsed={collapsed}
        setCollapsed={setCollapsed}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
      />

      <div className={`main-wrapper ${collapsed ? 'collapsed' : ''}`}>
        <Navbar
          title={title}
          breadcrumb={breadcrumb}
          theme={theme}
          toggleTheme={toggleTheme}
          onOpenMobile={() => setMobileOpen(true)}
        />

        <main className="page-content page-enter">
          <div className="demo-strip" role="note">
            <div className="flex items-center gap-2">
              <span className="demo-pill">DEMO MODE</span>
              <span>
                Fictional demo data only. Self-reported check-ins do not physically detect carbon monoxide.
              </span>
            </div>
            <span className="text-xs text-muted">Tagline: Every Home Safe. Every Winter.</span>
          </div>
          {children}
        </main>
      </div>
    </div>
  );
}
