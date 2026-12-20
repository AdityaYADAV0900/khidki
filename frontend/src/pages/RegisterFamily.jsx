import React, { useState } from 'react';
import { Link, useNavigate, Navigate } from 'react-router-dom';
import {
  Flame,
  ArrowLeft,
  User,
  Clock,
  Users,
  PhoneCall,
  Plus,
  Trash2,
  CheckCircle2,
  Loader2
} from 'lucide-react';
import toast from 'react-hot-toast';
import Snowfall from '../components/landing/Snowfall';
import { useAuth } from '../context/AuthContext';
import { ROLES } from '../utils/authHelpers';
import '../styles/registerFamily.css';

const RELATIONSHIPS = ['Spouse', 'Parent', 'Child', 'Sibling', 'Grandparent', 'Neighbor', 'Relative', 'Other'];

export default function RegisterFamily() {
  const { isAuthenticated, user, registerFamily, getDashboardPathForRole } = useAuth();
  const navigate = useNavigate();

  const [personal, setPersonal] = useState({
    fullName: '',
    age: '',
    mobile: '',
    email: '',
    password: ''
  });

  const [checkinSetup, setCheckinSetup] = useState({
    autoTime: '20:30',
    location: ''
  });

  const [totalMembers, setTotalMembers] = useState('2');
  const [familyMembers, setFamilyMembers] = useState([
    { id: 1, name: '', mobile: '', relationship: 'Spouse' }
  ]);

  const [emergencyContacts, setEmergencyContacts] = useState([
    { id: 1, name: '', mobile: '', relationship: 'Relative' }
  ]);

  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);

  if (isAuthenticated && user) {
    return <Navigate to={getDashboardPathForRole(user.role)} replace />;
  }

  const addFamilyMember = () => {
    setFamilyMembers((prev) => [
      ...prev,
      { id: Date.now(), name: '', mobile: '', relationship: 'Parent' }
    ]);
  };

  const removeFamilyMember = (id) => {
    setFamilyMembers((prev) => prev.filter((m) => m.id !== id));
  };

  const updateFamilyMember = (id, field, value) => {
    setFamilyMembers((prev) =>
      prev.map((m) => (m.id === id ? { ...m, [field]: value } : m))
    );
  };

  const addEmergencyContact = () => {
    setEmergencyContacts((prev) => [
      ...prev,
      { id: Date.now(), name: '', mobile: '', relationship: 'Neighbor' }
    ]);
  };

  const removeEmergencyContact = (id) => {
    if (emergencyContacts.length <= 1) {
      toast.error('At least one emergency contact is required.');
      return;
    }
    setEmergencyContacts((prev) => prev.filter((c) => c.id !== id));
  };

  const updateEmergencyContact = (id, field, value) => {
    setEmergencyContacts((prev) =>
      prev.map((c) => (c.id === id ? { ...c, [field]: value } : c))
    );
  };

  const validate = () => {
    const next = {};
    if (!personal.fullName.trim() || personal.fullName.trim().length < 2) {
      next.fullName = 'Full name is required (at least 2 characters).';
    }
    const ageNum = Number(personal.age);
    if (!personal.age || Number.isNaN(ageNum) || ageNum < 1 || ageNum > 120) {
      next.age = 'Please enter a valid age (1–120).';
    }
    const cleanMob = personal.mobile.replace(/\D/g, '');
    if (cleanMob.length < 10) {
      next.mobile = 'Enter a valid 10-digit mobile number.';
    }
    if (personal.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(personal.email.trim())) {
      next.email = 'Please enter a valid email address.';
    }
    if (!personal.password || personal.password.length < 6) {
      next.password = 'Create a demo password (at least 6 characters) to sign in later.';
    }
    if (!checkinSetup.autoTime) {
      next.autoTime = 'Auto check-in time is required.';
    }
    if (!checkinSetup.location.trim() || checkinSetup.location.trim().length < 3) {
      next.location = 'Location / Address / Area is required.';
    }
    if (!totalMembers || Number(totalMembers) < 1) {
      next.totalMembers = 'Total family members must be at least 1.';
    }

    const validEmergency = emergencyContacts.filter(
      (c) => c.name.trim().length >= 2 && c.mobile.replace(/\D/g, '').length >= 10
    );
    if (validEmergency.length === 0) {
      next.emergency = 'Please provide at least one emergency contact with a valid name and 10-digit mobile number.';
    }

    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) {
      toast.error('Please fix the highlighted registration fields.');
      return;
    }

    setLoading(true);
    const cleanedMembers = familyMembers.filter((m) => m.name.trim());
    const cleanedContacts = emergencyContacts.filter((c) => c.name.trim() && c.mobile.trim());

    const res = await registerFamily({
      fullName: personal.fullName.trim(),
      age: Number(personal.age),
      mobile: personal.mobile.trim(),
      email: personal.email.trim(),
      demoPassword: personal.password,
      autoCheckinTime: checkinSetup.autoTime,
      location: checkinSetup.location.trim(),
      totalMembers: Number(totalMembers),
      familyMembers: cleanedMembers,
      emergencyContacts: cleanedContacts
    });
    setLoading(false);

    if (res.ok) {
      toast.success(`Welcome, ${res.user.name}! Family profile saved (Demo).`);
      navigate('/family-dashboard', { replace: true });
    }
  };

  return (
    <div className="reg-page">
      <img
        src="/assets/demo/day-snow-landscape.jpg"
        alt="Snowy winter landscape background"
        className="reg-bg-image"
      />
      <div className="reg-bg-glow" />
      <Snowfall density={65} speedScale={0.8} />

      <div className="reg-topbar">
        <Link to="/" className="flex items-center gap-2 text-sm" style={{ color: '#BAE6FD', fontWeight: 500 }}>
          <ArrowLeft size={16} />
          <span>Back to KHIDKI Homepage</span>
        </Link>
        <Link to="/login" className="text-sm" style={{ color: '#FBBF24', fontWeight: 600 }}>
          Already have an account? Sign In &rarr;
        </Link>
      </div>

      <div className="reg-card">
        <div className="flex items-center justify-between flex-wrap gap-3 mb-4">
          <div className="flex items-center gap-3">
            <div className="brand-icon" style={{ width: '40px', height: '40px' }}>
              <Flame size={21} />
            </div>
            <div>
              <h1 style={{ fontFamily: 'var(--font-display)', fontSize: '1.5rem', fontWeight: 800, color: '#FFFFFF' }}>
                Family Registration &amp; First-Time Setup
              </h1>
              <p className="text-xs" style={{ color: '#BAE6FD' }}>
                KHIDKI – Angithi Alert · Winter Household Safety Profile
              </p>
            </div>
          </div>
          <span className="badge badge-info">DEMO SETUP</span>
        </div>

        <div className="reg-demo-banner mb-4">
          <strong>Demo Mode Notice:</strong> Registration details are saved locally in your browser&apos;s{' '}
          <span className="font-mono">localStorage</span> for prototype demonstration. No real OTP verification or automated SMS/voice calls are sent.
        </div>

        <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {/* 1. Personal Details */}
          <section className="reg-section">
            <div className="reg-section-title">
              <User size={18} style={{ color: '#7DD3FC' }} />
              <span>Personal Details</span>
            </div>

            <div className="reg-grid-3">
              <div className="form-group">
                <label className="reg-label" htmlFor="reg-fullname">Full Name *</label>
                <input
                  id="reg-fullname"
                  type="text"
                  className="reg-input"
                  placeholder="e.g., Rajesh Verma"
                  value={personal.fullName}
                  onChange={(e) => setPersonal({ ...personal, fullName: e.target.value })}
                />
                {errors.fullName && <span className="reg-error">{errors.fullName}</span>}
              </div>

              <div className="form-group">
                <label className="reg-label" htmlFor="reg-age">Age *</label>
                <input
                  id="reg-age"
                  type="number"
                  min={1}
                  max={120}
                  className="reg-input"
                  placeholder="e.g., 38"
                  value={personal.age}
                  onChange={(e) => setPersonal({ ...personal, age: e.target.value })}
                />
                {errors.age && <span className="reg-error">{errors.age}</span>}
              </div>

              <div className="form-group">
                <label className="reg-label" htmlFor="reg-mobile">Mobile Number *</label>
                <input
                  id="reg-mobile"
                  type="tel"
                  className="reg-input"
                  placeholder="e.g., 9876543210"
                  value={personal.mobile}
                  onChange={(e) => setPersonal({ ...personal, mobile: e.target.value })}
                />
                {errors.mobile && <span className="reg-error">{errors.mobile}</span>}
              </div>
            </div>

            <div className="reg-grid-2">
              <div className="form-group">
                <label className="reg-label" htmlFor="reg-email">Email Address (optional — for login)</label>
                <input
                  id="reg-email"
                  type="email"
                  className="reg-input"
                  placeholder="e.g., family@example.com"
                  value={personal.email}
                  onChange={(e) => setPersonal({ ...personal, email: e.target.value })}
                />
                {errors.email && <span className="reg-error">{errors.email}</span>}
              </div>

              <div className="form-group">
                <label className="reg-label" htmlFor="reg-password">Create Password * (min 6 chars)</label>
                <input
                  id="reg-password"
                  type="password"
                  className="reg-input"
                  placeholder="Create password to sign back in"
                  value={personal.password}
                  onChange={(e) => setPersonal({ ...personal, password: e.target.value })}
                />
                {errors.password && <span className="reg-error">{errors.password}</span>}
              </div>
            </div>
          </section>

          {/* 2. Daily Check-in Setup */}
          <section className="reg-section">
            <div className="reg-section-title">
              <Clock size={18} style={{ color: '#FBBF24' }} />
              <span>Daily Check-in Setup</span>
            </div>

            <div className="reg-grid-2">
              <div className="form-group">
                <label className="reg-label" htmlFor="reg-time">Auto Check-in Time *</label>
                <input
                  id="reg-time"
                  type="time"
                  className="reg-input"
                  value={checkinSetup.autoTime}
                  onChange={(e) => setCheckinSetup({ ...checkinSetup, autoTime: e.target.value })}
                />
                {errors.autoTime && <span className="reg-error">{errors.autoTime}</span>}
              </div>

              <div className="form-group">
                <label className="reg-label" htmlFor="reg-location">Location / Address / Area *</label>
                <input
                  id="reg-location"
                  type="text"
                  className="reg-input"
                  placeholder="e.g., Ward 2, Sitapur East, Lucknow"
                  value={checkinSetup.location}
                  onChange={(e) => setCheckinSetup({ ...checkinSetup, location: e.target.value })}
                />
                {errors.location && <span className="reg-error">{errors.location}</span>}
              </div>
            </div>
          </section>

          {/* 3. People Living With You */}
          <section className="reg-section">
            <div className="reg-section-head">
              <div className="reg-section-title">
                <Users size={18} style={{ color: '#7DD3FC' }} />
                <span>People Living With You</span>
              </div>
              <button type="button" className="btn btn-outline btn-sm" onClick={addFamilyMember} style={{ color: '#E0F2FE', borderColor: 'rgba(125,211,252,0.35)', background: 'rgba(255,255,255,0.06)' }}>
                <Plus size={14} />
                <span>Add Member</span>
              </button>
            </div>

            <div className="form-group" style={{ maxWidth: '220px' }}>
              <label className="reg-label" htmlFor="reg-total-members">Total Family Members *</label>
              <input
                id="reg-total-members"
                type="number"
                min={1}
                max={25}
                className="reg-input"
                value={totalMembers}
                onChange={(e) => setTotalMembers(e.target.value)}
              />
              {errors.totalMembers && <span className="reg-error">{errors.totalMembers}</span>}
            </div>

            {familyMembers.map((member, idx) => (
              <div key={member.id} className="reg-dynamic-row">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold" style={{ color: '#7DD3FC' }}>
                    Family Member #{idx + 1}
                  </span>
                  {familyMembers.length > 0 && (
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ color: '#FCA5A5', padding: '2px 6px' }}
                      onClick={() => removeFamilyMember(member.id)}
                    >
                      <Trash2 size={14} /> Remove
                    </button>
                  )}
                </div>

                <div className="reg-grid-3">
                  <input
                    type="text"
                    className="reg-input"
                    placeholder="Member name"
                    value={member.name}
                    onChange={(e) => updateFamilyMember(member.id, 'name', e.target.value)}
                  />
                  <input
                    type="tel"
                    className="reg-input"
                    placeholder="Mobile number (optional)"
                    value={member.mobile}
                    onChange={(e) => updateFamilyMember(member.id, 'mobile', e.target.value)}
                  />
                  <select
                    className="reg-input"
                    value={member.relationship}
                    onChange={(e) => updateFamilyMember(member.id, 'relationship', e.target.value)}
                  >
                    {RELATIONSHIPS.map((rel) => (
                      <option key={rel} value={rel} style={{ background: '#0B1733' }}>{rel}</option>
                    ))}
                  </select>
                </div>
              </div>
            ))}
          </section>

          {/* 4. Emergency Contacts */}
          <section className="reg-section">
            <div className="reg-section-head">
              <div className="reg-section-title">
                <PhoneCall size={18} style={{ color: '#FCA5A5' }} />
                <span>Emergency Contacts (At least 1 required) *</span>
              </div>
              <button type="button" className="btn btn-outline btn-sm" onClick={addEmergencyContact} style={{ color: '#E0F2FE', borderColor: 'rgba(125,211,252,0.35)', background: 'rgba(255,255,255,0.06)' }}>
                <Plus size={14} />
                <span>Add Contact</span>
              </button>
            </div>

            {errors.emergency && <div className="reg-error">{errors.emergency}</div>}

            {emergencyContacts.map((contact, idx) => (
              <div key={contact.id} className="reg-dynamic-row">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold" style={{ color: '#FDE68A' }}>
                    Emergency Contact #{idx + 1}
                  </span>
                  {emergencyContacts.length > 1 && (
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      style={{ color: '#FCA5A5', padding: '2px 6px' }}
                      onClick={() => removeEmergencyContact(contact.id)}
                    >
                      <Trash2 size={14} /> Remove
                    </button>
                  )}
                </div>

                <div className="reg-grid-3">
                  <input
                    type="text"
                    className="reg-input"
                    placeholder="Contact name *"
                    value={contact.name}
                    onChange={(e) => updateEmergencyContact(contact.id, 'name', e.target.value)}
                  />
                  <input
                    type="tel"
                    className="reg-input"
                    placeholder="10-digit mobile number *"
                    value={contact.mobile}
                    onChange={(e) => updateEmergencyContact(contact.id, 'mobile', e.target.value)}
                  />
                  <select
                    className="reg-input"
                    value={contact.relationship}
                    onChange={(e) => updateEmergencyContact(contact.id, 'relationship', e.target.value)}
                  >
                    {RELATIONSHIPS.map((rel) => (
                      <option key={rel} value={rel} style={{ background: '#0B1733' }}>{rel}</option>
                    ))}
                  </select>
                </div>
              </div>
            ))}
          </section>

          <button
            type="submit"
            disabled={loading}
            className="btn btn-accent"
            style={{ width: '100%', height: '46px', fontSize: '0.95rem', marginTop: '0.25rem' }}
          >
            {loading ? (
              <>
                <Loader2 size={18} className="spin-anim" />
                <span>Completing Setup...</span>
              </>
            ) : (
              <>
                <CheckCircle2 size={18} />
                <span>Complete Registration &amp; Open Family Dashboard</span>
              </>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
