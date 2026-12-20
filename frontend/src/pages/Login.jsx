import React, { useState } from 'react';
import { Link, useNavigate, Navigate } from 'react-router-dom';
import { Flame, Mail, Lock, Eye, EyeOff, ArrowLeft, AlertCircle, Loader2, LogIn } from 'lucide-react';
import toast from 'react-hot-toast';
import Snowfall from '../components/landing/Snowfall';
import GridDistortion from '../components/landing/GridDistortion';
import { useAuth } from '../context/AuthContext';
import { ROLES } from '../utils/authHelpers';
import '../styles/login.css';

export default function Login() {
  const { isAuthenticated, user, login, getDashboardPathForRole } = useAuth();
  const navigate = useNavigate();

  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [loading, setLoading] = useState(false);
  const [formError, setFormError] = useState('');
  const [fieldErrors, setFieldErrors] = useState({ identifier: '', password: '' });

  if (isAuthenticated && user) {
    const dest = user.role === ROLES.ADMIN ? '/' : '/asha-home';
    return <Navigate to={dest} replace />;
  }

  const validate = () => {
    const errs = { identifier: '', password: '' };
    if (!identifier.trim()) {
      errs.identifier = 'Email or username is required.';
    }
    if (!password) {
      errs.password = 'Password is required.';
    }
    setFieldErrors(errs);
    return !errs.identifier && !errs.password;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');
    if (!validate()) return;

    setLoading(true);
    const res = await login(identifier, password, rememberMe);
    setLoading(false);

    if (!res.ok) {
      setFormError(res.error);
      toast.error('Invalid credentials. Please try again.');
      return;
    }

    toast.success(`Welcome back, ${res.user.name} (${res.user.role})`);
    const target = res.user.role === ROLES.ADMIN ? '/' : '/asha-home';
    navigate(target, { replace: true });
  };

  const handleForgotPassword = () => {
    toast('Demo Mode: Password reset is simulated. Contact your hackathon coordinator.', { icon: 'ℹ️' });
  };

  return (
    <div className="login-page">
      <div
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          zIndex: 0
        }}
      >
        <GridDistortion
          imageSrc="/assets/demo/login-winter-bg.jpg"
          grid={60}
          radius={0.08}
          strength={0.14}
          relaxation={0.81}
          mode="drag"
          softness={0}
          chroma={0}
          idle={0.15}
          clickRipple
          intro
        />
      </div>
      <div className="login-glow" />
      <Snowfall density={75} speedScale={0.85} />

      <Link to="/" className="login-back-link">
        <ArrowLeft size={16} />
        <span>Back to KHIDKI Homepage</span>
      </Link>

      <div className="login-card">
        <div className="login-brand">
          <div className="login-brand-icon">
            <Flame size={21} />
          </div>
          <div>
            <div style={{ fontFamily: 'var(--font-display)', fontWeight: 800, fontSize: '1.1rem', color: '#FFFFFF', letterSpacing: '0.04em' }}>
              KHIDKI
            </div>
            <div style={{ fontSize: '0.7rem', color: '#7DD3FC' }}>Angithi Alert · Safety Platform</div>
          </div>
        </div>

        <h1 className="login-heading">Welcome Back</h1>
        <p className="login-subtitle">Sign in to your KHIDKI safety dashboard.</p>

        {formError && (
          <div className="login-error-banner" role="alert">
            <AlertCircle size={17} style={{ flexShrink: 0, marginTop: '1px' }} />
            <span>{formError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div className="form-group">
            <label className="form-label" htmlFor="login-identifier" style={{ color: '#E0F2FE' }}>
              Email or Phone Number
            </label>
            <div className="login-input-wrap">
              <Mail size={16} className="login-input-icon" />
              <input
                id="login-identifier"
                type="text"
                className="login-input"
                placeholder="Email or 10-digit phone number"
                value={identifier}
                onChange={(e) => {
                  setIdentifier(e.target.value);
                  if (fieldErrors.identifier) setFieldErrors((p) => ({ ...p, identifier: '' }));
                }}
                autoComplete="username"
                required
              />
            </div>
            {fieldErrors.identifier && <div className="login-field-error">{fieldErrors.identifier}</div>}
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="login-password" style={{ color: '#E0F2FE' }}>
              Password
            </label>
            <div className="login-input-wrap">
              <Lock size={16} className="login-input-icon" />
              <input
                id="login-password"
                type={showPassword ? 'text' : 'password'}
                className="login-input"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (fieldErrors.password) setFieldErrors((p) => ({ ...p, password: '' }));
                }}
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="login-eye-btn"
                onClick={() => setShowPassword((s) => !s)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
            {fieldErrors.password && <div className="login-field-error">{fieldErrors.password}</div>}
          </div>

          <div className="flex items-center justify-between text-xs" style={{ marginTop: '0.15rem' }}>
            <label className="flex items-center gap-2" style={{ color: '#CBD5E1', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              <span>Remember Me</span>
            </label>

            <button
              type="button"
              onClick={handleForgotPassword}
              style={{ color: '#7DD3FC', fontWeight: 600 }}
            >
              Forgot Password?
            </button>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="btn btn-accent"
            style={{ width: '100%', height: '42px', marginTop: '0.35rem', fontSize: '0.9rem' }}
          >
            {loading ? (
              <>
                <Loader2 size={17} className="spin-anim" />
                <span>Signing in...</span>
              </>
            ) : (
              <>
                <LogIn size={17} />
                <span>Sign In</span>
              </>
            )}
          </button>
        </form>

        <div className="login-demo-note">
          <strong>Simulated Demo Authentication:</strong> Role-based prototype access only (not production security).
          <div style={{ marginTop: '0.35rem', color: '#E0F2FE' }}>
            Admin account: <span className="font-mono">admin@khidki.demo</span>
            <br />
            ASHA Worker account: <span className="font-mono">asha@khidki.demo</span>
          </div>
          <div style={{ marginTop: '0.65rem', paddingTop: '0.55rem', borderTop: '1px solid rgba(125,211,252,0.18)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
            <span>New household?</span>
            <Link to="/register-family" style={{ color: '#FBBF24', fontWeight: 700 }}>
              Register Family &rarr;
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
