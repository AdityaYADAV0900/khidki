import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Flame, Menu, X, LogIn, LayoutDashboard, UserPlus } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import UserProfileDropdown from '../layout/UserProfileDropdown';

export default function LandingNavbar() {
  const [scrolled, setScrolled] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const navigate = useNavigate();
  const { isAuthenticated, user, logout, getDashboardPathForRole } = useAuth();

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 30);
    window.addEventListener('scroll', onScroll);
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  return (
    <header className={`landing-nav ${scrolled ? 'scrolled' : ''}`}>
      <a href="#home" className="flex items-center gap-3">
        <div className="brand-icon">
          <Flame size={20} />
        </div>
        <div>
          <div style={{ fontFamily: 'var(--font-display)', fontWeight: 800, fontSize: '1.05rem', color: '#FFFFFF', letterSpacing: '0.04em' }}>
            KHIDKI
          </div>
          <div style={{ fontSize: '0.66rem', color: '#94A3B8' }}>Angithi Alert</div>
        </div>
      </a>

      <nav className="landing-nav-links" aria-label="Landing navigation">
        <a href="#home">Home</a>
        <a href="#about">About</a>
        <a href="#features">Features</a>
        <a href="#winter-safety">Winter Safety</a>
        <a href="#contact">Contact</a>
      </nav>

      <div className="flex items-center gap-3">
        {isAuthenticated ? (
          <>
            <button
              type="button"
              className="btn btn-accent btn-sm"
              onClick={() => navigate(getDashboardPathForRole(user.role))}
            >
              <LayoutDashboard size={15} />
              <span>Dashboard</span>
            </button>
            <UserProfileDropdown variant="landing" />
          </>
        ) : (
          <>
            <button
              type="button"
              className="btn btn-outline btn-sm hide-sm"
              style={{ color: '#E0F2FE', borderColor: 'rgba(186,230,253,0.35)', background: 'rgba(255,255,255,0.06)' }}
              onClick={() => navigate('/register-family')}
            >
              <UserPlus size={14} />
              <span>Register Family</span>
            </button>
            <button
              type="button"
              className="btn btn-accent btn-sm landing-login-btn"
              onClick={() => navigate('/login')}
            >
              <LogIn size={15} />
              <span>Login</span>
            </button>
          </>
        )}

        <button
          type="button"
          className="landing-mobile-toggle"
          onClick={() => setMobileMenu((m) => !m)}
          aria-label="Toggle menu"
        >
          {mobileMenu ? <X size={22} /> : <Menu size={22} />}
        </button>
      </div>

      {mobileMenu && (
        <div
          style={{
            position: 'fixed',
            top: '72px',
            left: 0,
            right: 0,
            backgroundColor: '#0A1429',
            borderBottom: '1px solid rgba(125,211,252,0.18)',
            padding: '1.25rem',
            display: 'flex',
            flexDirection: 'column',
            gap: '0.9rem',
            zIndex: 55
          }}
        >
          <a href="#home" onClick={() => setMobileMenu(false)}>Home</a>
          <a href="#about" onClick={() => setMobileMenu(false)}>About</a>
          <a href="#features" onClick={() => setMobileMenu(false)}>Features</a>
          <a href="#winter-safety" onClick={() => setMobileMenu(false)}>Winter Safety</a>
          <a href="#contact" onClick={() => setMobileMenu(false)}>Contact</a>
          {isAuthenticated ? (
            <>
              <button
                type="button"
                className="btn btn-accent btn-sm"
                onClick={() => {
                  setMobileMenu(false);
                  navigate(getDashboardPathForRole(user.role));
                }}
              >
                Open Dashboard
              </button>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                style={{ color: '#FCA5A5', borderColor: 'rgba(248,113,113,0.4)' }}
                onClick={() => {
                  setMobileMenu(false);
                  logout();
                }}
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                style={{ color: '#E0F2FE', borderColor: 'rgba(186,230,253,0.35)', background: 'rgba(255,255,255,0.06)' }}
                onClick={() => {
                  setMobileMenu(false);
                  navigate('/register-family');
                }}
              >
                Register Family
              </button>
              <button
                type="button"
                className="btn btn-accent btn-sm"
                onClick={() => {
                  setMobileMenu(false);
                  navigate('/login');
                }}
              >
                Login
              </button>
            </>
          )}
        </div>
      )}
    </header>
  );
}
