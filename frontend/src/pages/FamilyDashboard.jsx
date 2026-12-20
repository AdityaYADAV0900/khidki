import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import gsap from 'gsap';
import {
  Menu,
  Home,
  Users,
  ClipboardCheck,
  ShieldCheck,
  Bell,
  CloudSnow,
  ThermometerSnowflake,
  AlertTriangle,
  CheckCircle2,
  Clock,
  BookOpen,
  UserCheck,
  PhoneCall,
  User,
  LogOut,
  Plus,
  Trash2,
  Save,
  CheckCheck,
  Sun,
  Moon
} from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from 'recharts';
import toast from 'react-hot-toast';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../hooks/useTheme';
import { DEMO_WEATHER } from '../data/weather';
import { evaluateFamilyCheckin, SAFETY_LEVELS } from '../utils/familySafetyEngine';
import { getFamilyProfile, saveFamilyProfile } from '../services/familyService';
import {
  getFamilyCheckins,
  getTodayCheckin,
  saveFamilyCheckin
} from '../services/familyCheckinService';
import {
  getFamilyAlerts,
  markFamilyAlertRead,
  markAllFamilyAlertsRead,
  addFamilyAlert
} from '../services/familyAlertService';
import { getFamilyFollowup } from '../services/familyFollowupService';
import Snowfall from '../components/landing/Snowfall';
import FamilySidebar from '../components/family/FamilySidebar';
import '../styles/familyDashboard.css';

const SAFETY_GUIDE_CARDS = [
  {
    title: 'Angithi & Indoor Coal-Burning Dangers',
    hindi: 'अंगीठी और बंद कमरे में कोयला जलाने का खतरा',
    text: 'Burning coal, charcoal, or wood inside a closed or poorly ventilated room releases invisible, poisonous gases. Never sleep with a burning angithi indoors.'
  },
  {
    title: 'Carbon Monoxide (CO) Awareness',
    hindi: 'कार्बन मोनोऑक्साइड (CO) की पहचान नहीं होती',
    text: 'Carbon monoxide has no smell, no color, and no taste. You cannot detect it by looking for smoke or placing a bowl of water nearby.'
  },
  {
    title: 'Safe Winter Heating Practices',
    hindi: 'सर्दियों में सुरक्षित गर्माहट के उपाय',
    text: 'Use layered warm clothing, blankets, and quilts for sleeping warmth. If coal or wood is used outside, extinguish it completely outdoors before bedtime.'
  },
  {
    title: 'Importance of Ventilation',
    hindi: 'हवा का आवागमन (वेंटिलेशन) बेहद जरूरी',
    text: 'Fresh air flow helps reduce smoke accumulation during outdoor or ventilated daytime use. Remember: never rely on a cracked window to make indoor sleeping with coal safe.'
  },
  {
    title: 'CO Alarm Awareness',
    hindi: 'कार्बन मोनोऑक्साइड अलार्म केवल सहायक है',
    text: 'A certified working CO alarm is a helpful supplementary safety device, not a replacement for safe ventilation or avoiding indoor coal combustion.'
  },
  {
    title: 'Emergency Response Instructions',
    hindi: 'आपात स्थिति में तुरंत क्या करें',
    text: 'If anyone has headache, dizziness, nausea, or weakness near heating: leave the building immediately for fresh air, get everyone out, and seek emergency medical help.'
  }
];

const INITIAL_ANSWERS = {
  usingAngithi: '',
  location: '',
  ventilation: '',
  sleepingSameRoom: '',
  symptoms: [],
  coAlarm: ''
};

function safetyBadgeClass(level) {
  if (level === SAFETY_LEVELS.HIGH) return 'badge-critical';
  if (level === SAFETY_LEVELS.MODERATE) return 'badge-warning';
  return 'badge-safe';
}

function formatTime(iso) {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  } catch {
    return iso;
  }
}

export default function FamilyDashboard() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const contentRef = useRef(null);

  const [activeTab, setActiveTab] = useState('overview');
  const [mobileOpen, setMobileOpen] = useState(false);

  const [profile, setProfile] = useState(() => getFamilyProfile(user));
  const householdId = profile?.householdId || user?.id || 'HH-FAM-DEMO';

  const [checkins, setCheckins] = useState(() => getFamilyCheckins(householdId));
  const [todayCheckin, setTodayCheckin] = useState(() => getTodayCheckin(householdId));
  const [alerts, setAlerts] = useState(() =>
    getFamilyAlerts(householdId, profile?.autoCheckinTime || '20:30')
  );

  // Daily check-in form state
  const [answers, setAnswers] = useState(() =>
    todayCheckin?.answers ? { ...todayCheckin.answers } : { ...INITIAL_ANSWERS }
  );
  const [editingToday, setEditingToday] = useState(false);
  const [checkinError, setCheckinError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Profile edit state
  const [editProfile, setEditProfile] = useState(() => ({
    fullName: profile?.fullName || '',
    age: profile?.age || '',
    mobile: profile?.mobile || '',
    location: profile?.location || '',
    autoCheckinTime: profile?.autoCheckinTime || '20:30',
    totalMembers: profile?.totalMembers || 1,
    familyMembers: profile?.familyMembers || [],
    emergencyContacts: profile?.emergencyContacts || []
  }));
  const [profileError, setProfileError] = useState('');

  const latestCheckin = checkins[0] || null;
  const latestSafety = latestCheckin?.evaluation || null;
  const followup = getFamilyFollowup(householdId, latestSafety?.level);
  const unreadAlerts = alerts.filter((a) => !a.read).length;

  const hasReportedSymptoms = answers.symptoms.some((s) => s !== 'None');

  useEffect(() => {
    if (!contentRef.current) return;
    const ctx = gsap.context(() => {
      gsap.from('.fam-animate', {
        y: 14,
        opacity: 0,
        duration: 0.42,
        stagger: 0.05,
        ease: 'power2.out',
        clearProps: 'transform'
      });
    }, contentRef);
    return () => ctx.revert();
  }, [activeTab]);

  const handleLogout = () => {
    logout();
    toast.success('Logged out successfully.');
    navigate('/', { replace: true });
  };

  const toggleSymptom = (symptom) => {
    setAnswers((prev) => {
      if (symptom === 'None') {
        return { ...prev, symptoms: ['None'] };
      }
      const withoutNone = prev.symptoms.filter((s) => s !== 'None');
      const exists = withoutNone.includes(symptom);
      const next = exists ? withoutNone.filter((s) => s !== symptom) : [...withoutNone, symptom];
      return { ...prev, symptoms: next };
    });
  };

  const handleCheckinSubmit = async (e) => {
    e.preventDefault();
    setCheckinError('');

    if (
      !answers.usingAngithi ||
      !answers.location ||
      !answers.ventilation ||
      !answers.sleepingSameRoom ||
      answers.symptoms.length === 0 ||
      !answers.coAlarm
    ) {
      setCheckinError('Please answer all 6 daily safety questions before submitting.');
      toast.error('Please answer all required questions.');
      return;
    }

    setSubmitting(true);
    await new Promise((r) => setTimeout(r, 350));

    const evaluation = evaluateFamilyCheckin(answers);
    const res = saveFamilyCheckin(householdId, answers, evaluation, editingToday);
    setSubmitting(false);

    if (!res.ok) {
      setCheckinError(res.error);
      return;
    }

    setCheckins(res.checkins);
    setTodayCheckin(res.entry);
    setEditingToday(false);

    if (evaluation.level === SAFETY_LEVELS.HIGH) {
      const nextAlerts = addFamilyAlert(householdId, {
        category: 'Household safety concern',
        title: evaluation.emergencyAlert
          ? 'Emergency Warning: Possible CO Exposure Symptoms'
          : 'High-Priority Heating Practice Reported',
        description: evaluation.reasons[0] + ' (Demo notice — no real SMS or calls sent.)',
        severity: 'critical'
      });
      setAlerts(nextAlerts);
    }

    toast.success(
      editingToday
        ? `Today's check-in updated: ${evaluation.level}`
        : `Daily check-in submitted: ${evaluation.level}`
    );
  };

  const handleMarkRead = (alertId) => {
    setAlerts(markFamilyAlertRead(householdId, alertId));
  };

  const handleMarkAllRead = () => {
    setAlerts(markAllFamilyAlertsRead(householdId));
    toast.success('All demo alerts marked as read.');
  };

  const handleSaveFamilyProfile = (e) => {
    e.preventDefault();
    setProfileError('');

    if (!editProfile.fullName.trim() || editProfile.fullName.trim().length < 2) {
      setProfileError('Family head name is required.');
      return;
    }
    if (String(editProfile.mobile).replace(/\D/g, '').length < 10) {
      setProfileError('Please enter a valid 10-digit mobile number.');
      return;
    }
    if (!editProfile.location.trim()) {
      setProfileError('Registered address/area is required.');
      return;
    }

    const updated = {
      ...profile,
      ...editProfile,
      fullName: editProfile.fullName.trim(),
      location: editProfile.location.trim(),
      totalMembers: Number(editProfile.totalMembers) || 1
    };

    const res = saveFamilyProfile(updated);
    if (res.ok) {
      setProfile(updated);
      toast.success('Family profile updated (Demo localStorage).');
    } else {
      setProfileError(res.error);
    }
  };

  const pageTitleMap = {
    overview: 'Overview',
    weather: 'Weather & Alerts',
    checkin: 'Daily Safety Check-in',
    status: 'My Safety Status',
    guide: 'Safety Guide',
    followup: 'ASHA Follow-up',
    family: 'My Family',
    emergency: 'Emergency Help',
    profile: 'My Profile'
  };

  const familyHeadName = profile?.fullName || user?.name || 'Registered Family';

  return (
    <div className="fam-shell" data-fam-theme={theme}>
      <div className="fam-ambient-snow" aria-hidden="true">
        <Snowfall density={36} speedScale={0.6} />
      </div>

      <FamilySidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        unreadAlerts={unreadAlerts}
        familyHeadName={familyHeadName}
        householdId={householdId}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
        onLogout={handleLogout}
      />

      <div className="fam-main">
        {/* Topbar */}
        <header className="fam-topbar">
          <div className="flex items-center gap-3" style={{ minWidth: 0 }}>
            <button
              type="button"
              className="icon-btn fam-mobile-btn"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              style={{ background: 'rgba(255,255,255,0.08)', color: '#F8FAFC', borderColor: 'rgba(125,211,252,0.28)' }}
            >
              <Menu size={18} />
            </button>
            <div style={{ minWidth: 0, overflow: 'hidden' }}>
              <div className="text-xs" style={{ color: '#7DD3FC', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                KHIDKI Family Portal / {pageTitleMap[activeTab]}
              </div>
              <div style={{ fontWeight: 700, fontSize: '1.02rem', color: '#FFFFFF', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {pageTitleMap[activeTab]}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2" style={{ flexShrink: 0 }}>
            <button
              type="button"
              className="btn btn-outline btn-sm fam-topbar-btn"
              onClick={toggleTheme}
              aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to night mode'}
              title={theme === 'dark' ? 'Switch to light mode' : 'Switch to night mode'}
            >
              {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
              <span className="hide-sm">{theme === 'dark' ? 'Light' : 'Night'}</span>
            </button>
            <button
              type="button"
              className="btn btn-outline btn-sm fam-topbar-btn"
              onClick={() => navigate('/')}
            >
              <Home size={14} />
              <span className="hide-sm">Homepage</span>
            </button>
            <button
              type="button"
              className="btn btn-outline btn-sm fam-logout-btn"
              onClick={handleLogout}
            >
              <LogOut size={14} />
              <span className="hide-sm">Logout</span>
            </button>
          </div>
        </header>

        <main ref={contentRef} className="fam-content">
          {/* Persistent Demo Disclaimer */}
          <div className="fam-demo-strip fam-animate" role="note">
            <span>
              <strong>DEMO MODE:</strong> All weather readings, alerts, follow-ups, and saved check-ins are simulated locally in your browser. Self-reported questionnaires do <strong>not</strong> detect carbon monoxide or medically diagnose poisoning.
            </span>
            <span className="badge badge-info font-mono">{householdId}</span>
          </div>

          {/* ================= 1. OVERVIEW ================= */}
          {activeTab === 'overview' && (
            <>
              <section className="fam-glass-card fam-animate">
                <div className="fam-card-body flex justify-between items-center flex-wrap gap-4">
                  <div>
                    <div className="text-xs font-semibold" style={{ color: '#7DD3FC', marginBottom: '0.25rem' }}>
                      {profile?.location || 'Registered Area'} · Household ID: <span className="font-mono">{householdId}</span>
                    </div>
                    <h1 style={{ fontSize: '1.65rem', fontWeight: 800, color: '#FFFFFF' }}>
                      Welcome back, {familyHeadName}
                    </h1>
                    <p className="text-sm" style={{ color: '#BAE6FD', marginTop: '0.25rem' }}>
                      Upcoming daily check-in reminder: <strong>{profile?.autoCheckinTime || '20:30'}</strong> (Demo reminder only)
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" className="btn btn-accent" onClick={() => setActiveTab('checkin')}>
                      <ClipboardCheck size={16} />
                      <span>{todayCheckin ? 'View / Update Check-in' : 'Start Daily Check-in'}</span>
                    </button>
                    <button type="button" className="btn btn-danger" onClick={() => setActiveTab('emergency')}>
                      <PhoneCall size={16} />
                      <span>Emergency Help</span>
                    </button>
                  </div>
                </div>
              </section>

              <section className="fam-grid-4 fam-animate">
                <div className="fam-kpi">
                  <div className="flex justify-between items-center text-xs" style={{ color: '#BAE6FD' }}>
                    <span>Household Members</span>
                    <Users size={16} style={{ color: '#38BDF8' }} />
                  </div>
                  <div className="fam-kpi-val">{profile?.totalMembers || 1}</div>
                  <div className="text-xs" style={{ color: '#7FA3C9' }}>Registered family count</div>
                </div>

                <div className="fam-kpi">
                  <div className="flex justify-between items-center text-xs" style={{ color: '#BAE6FD' }}>
                    <span>Today&apos;s Check-in</span>
                    <ClipboardCheck size={16} style={{ color: todayCheckin ? '#4ADE80' : '#FBBF24' }} />
                  </div>
                  <div className="fam-kpi-val" style={{ fontSize: '1.25rem' }}>
                    {todayCheckin ? 'Submitted' : 'Pending'}
                  </div>
                  <div className="text-xs" style={{ color: '#7FA3C9' }}>
                    {todayCheckin ? formatTime(todayCheckin.submittedAt) : `Due at ${profile?.autoCheckinTime || '20:30'}`}
                  </div>
                </div>

                <div className="fam-kpi">
                  <div className="flex justify-between items-center text-xs" style={{ color: '#BAE6FD' }}>
                    <span>Latest Safety Status</span>
                    <ShieldCheck size={16} style={{ color: '#7DD3FC' }} />
                  </div>
                  <div className="fam-kpi-val" style={{ fontSize: '1.15rem' }}>
                    {latestSafety ? latestSafety.level : 'Not Assessed'}
                  </div>
                  <div className="text-xs" style={{ color: '#7FA3C9' }}>Based on reported practices</div>
                </div>

                <div className="fam-kpi">
                  <div className="flex justify-between items-center text-xs" style={{ color: '#BAE6FD' }}>
                    <span>Active Alerts</span>
                    <Bell size={16} style={{ color: unreadAlerts > 0 ? '#F87171' : '#4ADE80' }} />
                  </div>
                  <div className="fam-kpi-val">{unreadAlerts}</div>
                  <div className="text-xs" style={{ color: '#7FA3C9' }}>{unreadAlerts} unread demo alert(s)</div>
                </div>
              </section>

              <div className="fam-grid-2 fam-animate">
                <section className="fam-glass-card">
                  <div className="fam-card-header">
                    <h2 className="fam-card-title"><Bell size={17} style={{ color: '#FBBF24' }} /> Recent Alerts (Demo)</h2>
                    <button type="button" className="btn btn-outline btn-sm" style={{ color: '#E0F2FE', borderColor: 'rgba(125,211,252,0.3)' }} onClick={() => setActiveTab('weather')}>
                      Open Alert Center
                    </button>
                  </div>
                  <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
                    {alerts.slice(0, 3).map((a) => (
                      <div key={a.id} className="fam-kv-box">
                        <div className="flex justify-between items-center gap-2">
                          <strong className="text-sm">{a.title}</strong>
                          <span className={`badge ${a.read ? 'badge-neutral' : 'badge-warning'}`}>
                            {a.read ? 'Read' : 'Unread'}
                          </span>
                        </div>
                        <div className="text-xs" style={{ color: '#CBD5E1', marginTop: '0.25rem' }}>{a.description}</div>
                      </div>
                    ))}
                  </div>
                </section>

                <section className="fam-glass-card">
                  <div className="fam-card-header">
                    <h2 className="fam-card-title"><Clock size={17} style={{ color: '#38BDF8' }} /> Upcoming Reminder &amp; Follow-up</h2>
                  </div>
                  <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                    <div className="fam-kv-box">
                      <div className="fam-kv-label">Daily Check-in Time</div>
                      <div className="fam-kv-val">{profile?.autoCheckinTime || '20:30'} (Every Evening)</div>
                    </div>
                    <div className="fam-kv-box">
                      <div className="fam-kv-label">ASHA Follow-up Status (Demo)</div>
                      <div className="fam-kv-val">{followup.status}</div>
                      <div className="text-xs" style={{ color: '#94A3B8', marginTop: '0.25rem' }}>{followup.instructions}</div>
                    </div>
                    <button type="button" className="btn btn-outline btn-sm" style={{ color: '#E0F2FE', borderColor: 'rgba(125,211,252,0.3)', alignSelf: 'flex-start' }} onClick={() => setActiveTab('followup')}>
                      View ASHA Follow-up &rarr;
                    </button>
                  </div>
                </section>
              </div>
            </>
          )}

          {/* ================= 2. WEATHER & ALERTS ================= */}
          {activeTab === 'weather' && (
            <>
              <div className="fam-grid-3 fam-animate">
                <div className="fam-kpi">
                  <div className="flex justify-between text-xs" style={{ color: '#BAE6FD' }}>
                    <span>Current Temperature (DEMO)</span>
                    <ThermometerSnowflake size={16} style={{ color: '#38BDF8' }} />
                  </div>
                  <div className="fam-kpi-val">{DEMO_WEATHER.currentTemp}°C</div>
                  <div className="text-xs" style={{ color: '#7FA3C9' }}>Min {DEMO_WEATHER.minTemp}°C / Max {DEMO_WEATHER.maxTemp}°C</div>
                </div>
                <div className="fam-kpi">
                  <div className="flex justify-between text-xs" style={{ color: '#BAE6FD' }}>
                    <span>Weather Condition (DEMO)</span>
                    <CloudSnow size={16} style={{ color: '#7DD3FC' }} />
                  </div>
                  <div className="fam-kpi-val" style={{ fontSize: '1.25rem' }}>Cold &amp; Foggy</div>
                  <div className="text-xs" style={{ color: '#7FA3C9' }}>Humidity {DEMO_WEATHER.humidity}% · Wind {DEMO_WEATHER.windSpeed} km/h</div>
                </div>
                <div className="fam-kpi">
                  <div className="flex justify-between text-xs" style={{ color: '#BAE6FD' }}>
                    <span>Cold-Wave Advisory</span>
                    <AlertTriangle size={16} style={{ color: '#FBBF24' }} />
                  </div>
                  <div className="fam-kpi-val" style={{ fontSize: '1.15rem', color: '#FDE68A' }}>Advisory Active</div>
                  <div className="text-xs" style={{ color: '#7FA3C9' }}>Simulated weather alert only</div>
                </div>
              </div>

              <section className="fam-glass-card fam-animate">
                <div className="fam-card-header">
                  <h2 className="fam-card-title"><CloudSnow size={17} style={{ color: '#38BDF8' }} /> 7-Day Simulated Temperature Trend (DEMO DATA)</h2>
                </div>
                <div className="fam-card-body" style={{ height: '240px' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={DEMO_WEATHER.sevenDayTrend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(125,211,252,0.12)" />
                      <XAxis dataKey="day" stroke="#94A3B8" fontSize={12} />
                      <YAxis stroke="#94A3B8" fontSize={12} unit="°C" />
                      <Tooltip contentStyle={{ background: '#0B1733', border: '1px solid rgba(125,211,252,0.3)', color: '#F8FAFC' }} />
                      <Legend />
                      <Line type="monotone" dataKey="max" name="Max °C (Demo)" stroke="#F59E0B" strokeWidth={2.5} />
                      <Line type="monotone" dataKey="min" name="Min °C (Demo)" stroke="#38BDF8" strokeWidth={2.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="fam-glass-card fam-animate">
                <div className="fam-card-header">
                  <div>
                    <h2 className="fam-card-title"><Bell size={17} style={{ color: '#FBBF24' }} /> Alert Center (Demo Notifications Only)</h2>
                    <p className="text-xs" style={{ color: '#7FA3C9', marginTop: '2px' }}>
                      Weather alerts are separate from household angithi safety alerts. No real SMS, WhatsApp, or phone calls are sent.
                    </p>
                  </div>
                  {unreadAlerts > 0 && (
                    <button type="button" className="btn btn-outline btn-sm" style={{ color: '#E0F2FE', borderColor: 'rgba(125,211,252,0.35)' }} onClick={handleMarkAllRead}>
                      <CheckCheck size={14} /> Mark All Read
                    </button>
                  )}
                </div>

                <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                  {alerts.length === 0 ? (
                    <div className="text-sm" style={{ color: '#94A3B8', textAlign: 'center', padding: '1.5rem' }}>
                      No alerts available right now.
                    </div>
                  ) : (
                    alerts.map((a) => (
                      <div key={a.id} className="fam-kv-box" style={{ borderColor: a.severity === 'critical' ? 'rgba(248,113,113,0.45)' : undefined }}>
                        <div className="flex justify-between items-center flex-wrap gap-2">
                          <div className="flex items-center gap-2 flex-wrap">
                            <strong className="text-sm">{a.title}</strong>
                            <span className="badge badge-info">{a.category}</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="text-xs" style={{ color: '#7FA3C9' }}>{formatTime(a.timestamp)}</span>
                            {!a.read ? (
                              <button type="button" className="btn btn-accent btn-sm" onClick={() => handleMarkRead(a.id)}>
                                Mark Read
                              </button>
                            ) : (
                              <span className="badge badge-neutral">Read</span>
                            )}
                          </div>
                        </div>
                        <p className="text-xs" style={{ color: '#CBD5E1', marginTop: '0.35rem', lineHeight: 1.5 }}>{a.description}</p>
                      </div>
                    ))
                  )}
                </div>
              </section>
            </>
          )}

          {/* ================= 3. DAILY SAFETY CHECK-IN ================= */}
          {activeTab === 'checkin' && (
            <>
              <section className="fam-glass-card fam-animate">
                <div className="fam-card-header">
                  <div>
                    <h2 className="fam-card-title"><ClipboardCheck size={18} style={{ color: '#38BDF8' }} /> Daily Household Safety Check-in</h2>
                    <p className="text-xs" style={{ color: '#94A3B8', marginTop: '2px' }}>
                      Self-reported questionnaire only — does NOT measure carbon monoxide (CO) levels or diagnose poisoning.
                    </p>
                  </div>
                  {todayCheckin && !editingToday && (
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      style={{ color: '#FDE68A', borderColor: 'rgba(245,158,11,0.45)' }}
                      onClick={() => {
                        setAnswers({ ...todayCheckin.answers });
                        setEditingToday(true);
                      }}
                    >
                      Update Today&apos;s Check-in
                    </button>
                  )}
                </div>

                <div className="fam-card-body">
                  {hasReportedSymptoms && (
                    <div className="fam-emergency-banner mb-4" role="alert">
                      <div className="flex items-center gap-2 font-bold">
                        <AlertTriangle size={18} />
                        <span>EMERGENCY WARNING — Possible CO Exposure Symptoms Reported</span>
                      </div>
                      <p className="text-sm" style={{ lineHeight: 1.55 }}>
                        Leave the building immediately and get everyone outside into fresh air. Seek emergency medical help right away. Do not stay inside to open windows and do not re-enter until authorities confirm it is safe.
                      </p>
                    </div>
                  )}

                  {todayCheckin && !editingToday ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                      <div className="fam-kv-box" style={{ borderColor: 'rgba(74,222,128,0.4)' }}>
                        <div className="flex items-center justify-between flex-wrap gap-2">
                          <div className="flex items-center gap-2 font-bold" style={{ color: '#4ADE80' }}>
                            <CheckCircle2 size={18} />
                            <span>Today&apos;s Check-in Already Submitted</span>
                          </div>
                          <span className={`badge ${safetyBadgeClass(todayCheckin.evaluation.level)}`}>
                            {todayCheckin.evaluation.level}
                          </span>
                        </div>
                        <div className="text-xs" style={{ color: '#CBD5E1', marginTop: '0.4rem' }}>
                          Submitted on {formatTime(todayCheckin.submittedAt)}. Duplicate submissions are prevented unless you click <strong>Update Today&apos;s Check-in</strong>.
                        </div>
                      </div>
                    </div>
                  ) : (
                    <form onSubmit={handleCheckinSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
                      {checkinError && (
                        <div className="fam-emergency-banner" style={{ padding: '0.75rem 1rem' }}>
                          <span className="text-xs">{checkinError}</span>
                        </div>
                      )}

                      <div>
                        <div className="fam-label mb-2">1. Are you using an angithi today? *</div>
                        <div className="fam-options-row">
                          {['Yes', 'No'].map((opt) => (
                            <button
                              key={opt}
                              type="button"
                              className={`fam-option-btn ${answers.usingAngithi === opt ? 'selected' : ''}`}
                              onClick={() => setAnswers({ ...answers, usingAngithi: opt })}
                            >
                              {opt}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div>
                        <div className="fam-label mb-2">2. Where are you using it? *</div>
                        <div className="fam-options-row">
                          {['Indoor', 'Outdoor', 'Not applicable'].map((opt) => (
                            <button
                              key={opt}
                              type="button"
                              className={`fam-option-btn ${answers.location === opt ? 'selected' : ''}`}
                              onClick={() => setAnswers({ ...answers, location: opt })}
                            >
                              {opt}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div>
                        <div className="fam-label mb-2">3. How is your room ventilation? *</div>
                        <div className="fam-options-row">
                          {['Well ventilated', 'Poorly ventilated', 'Closed room', 'Not applicable'].map((opt) => (
                            <button
                              key={opt}
                              type="button"
                              className={`fam-option-btn ${answers.ventilation === opt ? (opt === 'Closed room' ? 'danger-selected' : 'selected') : ''}`}
                              onClick={() => setAnswers({ ...answers, ventilation: opt })}
                            >
                              {opt}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div>
                        <div className="fam-label mb-2">4. Does anyone sleep in the same room where an angithi is burning? *</div>
                        <div className="fam-options-row">
                          {['Yes', 'No'].map((opt) => (
                            <button
                              key={opt}
                              type="button"
                              className={`fam-option-btn ${answers.sleepingSameRoom === opt ? (opt === 'Yes' ? 'danger-selected' : 'selected') : ''}`}
                              onClick={() => setAnswers({ ...answers, sleepingSameRoom: opt })}
                            >
                              {opt}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div>
                        <div className="fam-label mb-2">5. Has anyone experienced any of these symptoms? (Select all that apply) *</div>
                        <div className="fam-options-row">
                          {['Headache', 'Dizziness', 'Nausea', 'Weakness', 'None'].map((opt) => {
                            const selected = answers.symptoms.includes(opt);
                            return (
                              <button
                                key={opt}
                                type="button"
                                className={`fam-option-btn ${selected ? (opt === 'None' ? 'selected' : 'danger-selected') : ''}`}
                                onClick={() => toggleSymptom(opt)}
                              >
                                {opt}
                              </button>
                            );
                          })}
                        </div>
                      </div>

                      <div>
                        <div className="fam-label mb-2">6. Do you have a working carbon monoxide alarm? *</div>
                        <div className="fam-options-row">
                          {['Yes', 'No', 'Not sure'].map((opt) => (
                            <button
                              key={opt}
                              type="button"
                              className={`fam-option-btn ${answers.coAlarm === opt ? 'selected' : ''}`}
                              onClick={() => setAnswers({ ...answers, coAlarm: opt })}
                            >
                              {opt}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        <button type="submit" disabled={submitting} className="btn btn-accent">
                          <CheckCircle2 size={16} />
                          <span>{submitting ? 'Saving...' : editingToday ? 'Update Check-in' : 'Submit Check-in'}</span>
                        </button>
                        {editingToday && (
                          <button type="button" className="btn btn-outline" style={{ color: '#E0F2FE', borderColor: 'rgba(125,211,252,0.3)' }} onClick={() => setEditingToday(false)}>
                            Cancel
                          </button>
                        )}
                      </div>
                    </form>
                  )}
                </div>
              </section>

              <section className="fam-glass-card fam-animate">
                <div className="fam-card-header">
                  <h2 className="fam-card-title"><Clock size={17} style={{ color: '#7DD3FC' }} /> Previous Check-ins ({checkins.length})</h2>
                </div>
                <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                  {checkins.length === 0 ? (
                    <div className="text-sm" style={{ color: '#94A3B8', textAlign: 'center', padding: '1.25rem' }}>
                      No check-ins submitted yet. Complete the form above to record your first check-in.
                    </div>
                  ) : (
                    checkins.map((item) => (
                      <div key={item.id} className="fam-kv-box flex justify-between items-center flex-wrap gap-2">
                        <div>
                          <div className="text-sm font-semibold">{formatTime(item.submittedAt)}</div>
                          <div className="text-xs" style={{ color: '#94A3B8' }}>
                            Angithi: {item.answers.usingAngithi} · Location: {item.answers.location} · Vent: {item.answers.ventilation}
                          </div>
                        </div>
                        <span className={`badge ${safetyBadgeClass(item.evaluation.level)}`}>
                          {item.evaluation.level}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </section>
            </>
          )}

          {/* ================= 4. MY SAFETY STATUS ================= */}
          {activeTab === 'status' && (
            <>
              <section className="fam-glass-card fam-animate">
                <div className="fam-card-header">
                  <h2 className="fam-card-title"><ShieldCheck size={18} style={{ color: '#38BDF8' }} /> Current Safety Status (Rule-Based)</h2>
                  {latestSafety && (
                    <span className={`badge ${safetyBadgeClass(latestSafety.level)}`}>{latestSafety.level}</span>
                  )}
                </div>
                <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  <div className="fam-demo-strip">
                    <span>
                      Categories represent <strong>reported household practices</strong> evaluated by transparent deterministic rules — <strong>NOT</strong> measured CO levels or medical diagnoses.
                    </span>
                  </div>

                  {!latestSafety ? (
                    <div style={{ textAlign: 'center', padding: '1.5rem' }}>
                      <p className="text-sm" style={{ color: '#CBD5E1', marginBottom: '0.85rem' }}>
                        No safety check-in submitted yet. Submit your daily check-in to generate your status.
                      </p>
                      <button type="button" className="btn btn-accent" onClick={() => setActiveTab('checkin')}>
                        Go to Daily Check-in
                      </button>
                    </div>
                  ) : (
                    <>
                      {latestSafety.emergencyAlert && (
                        <div className="fam-emergency-banner">
                          <div className="font-bold flex items-center gap-2"><AlertTriangle size={18} /> Immediate Emergency Action Required</div>
                          <p className="text-sm">Leave the building immediately for fresh air, get everyone out, and seek emergency medical help.</p>
                        </div>
                      )}

                      <div className="fam-grid-2">
                        <div className="fam-kv-box">
                          <div className="fam-kv-label">Reasons Behind Status</div>
                          <ul style={{ marginTop: '0.45rem', paddingLeft: '1.1rem', display: 'flex', flexDirection: 'column', gap: '0.4rem', fontSize: '0.85rem', color: '#E0F2FE' }}>
                            {latestSafety.reasons.map((r) => <li key={r}>{r}</li>)}
                          </ul>
                        </div>
                        <div className="fam-kv-box">
                          <div className="fam-kv-label">Recommended Safety Actions</div>
                          <ul style={{ marginTop: '0.45rem', paddingLeft: '1.1rem', display: 'flex', flexDirection: 'column', gap: '0.4rem', fontSize: '0.85rem', color: '#E0F2FE' }}>
                            {latestSafety.actions.map((a) => <li key={a}>{a}</li>)}
                          </ul>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              </section>

              <section className="fam-glass-card fam-animate">
                <div className="fam-card-header">
                  <h2 className="fam-card-title"><Clock size={17} style={{ color: '#7DD3FC' }} /> Previous Status History</h2>
                </div>
                <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                  {checkins.length === 0 ? (
                    <div className="text-sm" style={{ color: '#94A3B8', textAlign: 'center', padding: '1rem' }}>
                      Status history will appear here after your first check-in.
                    </div>
                  ) : (
                    checkins.map((c) => (
                      <div key={c.id} className="fam-kv-box flex justify-between items-center flex-wrap gap-2">
                        <span className="text-sm">{formatTime(c.submittedAt)}</span>
                        <span className={`badge ${safetyBadgeClass(c.evaluation.level)}`}>{c.evaluation.level}</span>
                      </div>
                    ))
                  )}
                </div>
              </section>
            </>
          )}

          {/* ================= 5. SAFETY GUIDE ================= */}
          {activeTab === 'guide' && (
            <section className="fam-grid-3 fam-animate">
              {SAFETY_GUIDE_CARDS.map((card) => (
                <article key={card.title} className="fam-glass-card">
                  <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
                    <div className="flex items-center gap-2" style={{ color: '#7DD3FC' }}>
                      <BookOpen size={17} />
                      <span className="text-xs font-bold" style={{ textTransform: 'uppercase' }}>Safety Guide</span>
                    </div>
                    <h3 style={{ fontSize: '1.02rem', fontWeight: 700, color: '#FFFFFF' }}>{card.title}</h3>
                    <div className="text-xs font-semibold" style={{ color: '#FDE68A' }}>{card.hindi}</div>
                    <p className="text-sm" style={{ color: '#CBD5E1', lineHeight: 1.6 }}>{card.text}</p>
                  </div>
                </article>
              ))}
            </section>
          )}

          {/* ================= 6. ASHA FOLLOW-UP ================= */}
          {activeTab === 'followup' && (
            <section className="fam-glass-card fam-animate">
              <div className="fam-card-header">
                <h2 className="fam-card-title"><UserCheck size={18} style={{ color: '#38BDF8' }} /> My ASHA Follow-up Status (DEMO)</h2>
                <span className="badge badge-info">{followup.status}</span>
              </div>
              <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div className="fam-demo-strip">
                  <span>Showing only your household&apos;s public follow-up status. Private ASHA notes and other families&apos; records are never visible here. No real worker is automatically dispatched.</span>
                </div>

                <div className="fam-grid-3">
                  <div className="fam-kv-box">
                    <div className="fam-kv-label">Follow-up Status</div>
                    <div className="fam-kv-val">{followup.status}</div>
                  </div>
                  <div className="fam-kv-box">
                    <div className="fam-kv-label">Assigned Worker (Demo)</div>
                    <div className="fam-kv-val">{followup.workerName || 'Not assigned'}</div>
                  </div>
                  <div className="fam-kv-box">
                    <div className="fam-kv-label">Scheduled Visit Date</div>
                    <div className="fam-kv-val">{followup.scheduledDate || 'Not scheduled'}</div>
                  </div>
                </div>

                <div className="fam-kv-box">
                  <div className="fam-kv-label">Family-Facing Instructions</div>
                  <p className="text-sm" style={{ color: '#E0F2FE', marginTop: '0.3rem', lineHeight: 1.6 }}>
                    {followup.instructions}
                  </p>
                </div>
              </div>
            </section>
          )}

          {/* ================= 7. MY FAMILY ================= */}
          {activeTab === 'family' && (
            <section className="fam-glass-card fam-animate">
              <div className="fam-card-header">
                <h2 className="fam-card-title"><Users size={18} style={{ color: '#38BDF8' }} /> My Household Profile (Editable Demo)</h2>
                <span className="badge badge-neutral font-mono">{householdId}</span>
              </div>
              <form onSubmit={handleSaveFamilyProfile} className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {profileError && (
                  <div className="fam-emergency-banner" style={{ padding: '0.75rem 1rem' }}>
                    <span className="text-xs">{profileError}</span>
                  </div>
                )}

                <div className="fam-grid-2">
                  <div className="form-group">
                    <label className="fam-label">Family Head Name *</label>
                    <input
                      type="text"
                      className="fam-input"
                      value={editProfile.fullName}
                      onChange={(e) => setEditProfile({ ...editProfile, fullName: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label className="fam-label">Mobile Number *</label>
                    <input
                      type="tel"
                      className="fam-input"
                      value={editProfile.mobile}
                      onChange={(e) => setEditProfile({ ...editProfile, mobile: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label className="fam-label">Address / Area *</label>
                    <input
                      type="text"
                      className="fam-input"
                      value={editProfile.location}
                      onChange={(e) => setEditProfile({ ...editProfile, location: e.target.value })}
                    />
                  </div>
                  <div className="form-group">
                    <label className="fam-label">Total Family Members</label>
                    <input
                      type="number"
                      min={1}
                      max={25}
                      className="fam-input"
                      value={editProfile.totalMembers}
                      onChange={(e) => setEditProfile({ ...editProfile, totalMembers: e.target.value })}
                    />
                  </div>
                </div>

                <div>
                  <div className="flex justify-between items-center mb-2">
                    <span className="fam-label">Family Members</span>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      style={{ color: '#E0F2FE', borderColor: 'rgba(125,211,252,0.3)' }}
                      onClick={() =>
                        setEditProfile({
                          ...editProfile,
                          familyMembers: [...editProfile.familyMembers, { id: Date.now(), name: '', mobile: '', relationship: 'Relative' }]
                        })
                      }
                    >
                      <Plus size={14} /> Add Member
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {editProfile.familyMembers.map((m, idx) => (
                      <div key={m.id || idx} className="fam-grid-3" style={{ alignItems: 'center' }}>
                        <input
                          type="text"
                          className="fam-input"
                          placeholder="Name"
                          value={m.name}
                          onChange={(e) => {
                            const copy = [...editProfile.familyMembers];
                            copy[idx] = { ...copy[idx], name: e.target.value };
                            setEditProfile({ ...editProfile, familyMembers: copy });
                          }}
                        />
                        <input
                          type="text"
                          className="fam-input"
                          placeholder="Relationship"
                          value={m.relationship}
                          onChange={(e) => {
                            const copy = [...editProfile.familyMembers];
                            copy[idx] = { ...copy[idx], relationship: e.target.value };
                            setEditProfile({ ...editProfile, familyMembers: copy });
                          }}
                        />
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          style={{ color: '#FCA5A5', justifySelf: 'start' }}
                          onClick={() =>
                            setEditProfile({
                              ...editProfile,
                              familyMembers: editProfile.familyMembers.filter((_, i) => i !== idx)
                            })
                          }
                        >
                          <Trash2 size={14} /> Remove
                        </button>
                      </div>
                    ))}
                  </div>
                </div>

                <div>
                  <span className="fam-label">Emergency Contacts</span>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', marginTop: '0.4rem' }}>
                    {(editProfile.emergencyContacts || []).length === 0 ? (
                      <span className="text-xs" style={{ color: '#94A3B8' }}>No emergency contact saved.</span>
                    ) : (
                      editProfile.emergencyContacts.map((c, idx) => (
                        <div key={c.id || idx} className="fam-kv-box flex justify-between items-center flex-wrap gap-2">
                          <span className="text-sm"><strong>{c.name}</strong> ({c.relationship})</span>
                          <span className="font-mono text-xs">{c.mobile}</span>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                <button type="submit" className="btn btn-accent" style={{ alignSelf: 'flex-start' }}>
                  <Save size={15} /> Save Profile Changes
                </button>
              </form>
            </section>
          )}

          {/* ================= 8. EMERGENCY HELP ================= */}
          {activeTab === 'emergency' && (
            <section className="fam-glass-card fam-animate">
              <div className="fam-card-header">
                <h2 className="fam-card-title" style={{ color: '#FCA5A5' }}>
                  <PhoneCall size={18} /> Emergency Carbon Monoxide Help
                </h2>
              </div>
              <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div className="fam-emergency-banner">
                  <div className="flex items-center gap-2 font-bold" style={{ fontSize: '1.05rem' }}>
                    <AlertTriangle size={20} />
                    <span>Possible Carbon Monoxide Exposure Is an Emergency</span>
                  </div>
                  <ol style={{ paddingLeft: '1.25rem', display: 'flex', flexDirection: 'column', gap: '0.45rem', fontSize: '0.9rem', lineHeight: 1.55 }}>
                    <li><strong>Leave the building immediately</strong> and move to fresh air outside.</li>
                    <li><strong>Get everyone out</strong>, including children, elderly family members, and pets.</li>
                    <li><strong>Seek emergency medical help</strong> right away if anyone feels headache, dizziness, nausea, or weakness.</li>
                    <li><strong>Do not re-enter the building</strong> until authorities confirm it is safe.</li>
                  </ol>
                </div>

                <div className="fam-kv-box">
                  <div className="fam-kv-label">Emergency Number Notice</div>
                  <p className="text-sm" style={{ color: '#CBD5E1', marginTop: '0.3rem', lineHeight: 1.55 }}>
                    A verified local emergency dispatch number is not yet configured in this demo prototype. Please use your region&apos;s official emergency services number in a real emergency.
                  </p>
                </div>
              </div>
            </section>
          )}

          {/* ================= 9. MY PROFILE ================= */}
          {activeTab === 'profile' && (
            <section className="fam-glass-card fam-animate">
              <div className="fam-card-header">
                <h2 className="fam-card-title"><User size={18} style={{ color: '#38BDF8' }} /> My Account Profile</h2>
                <span className="badge badge-info">Role: FAMILY</span>
              </div>
              <div className="fam-card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div className="fam-grid-2">
                  <div className="fam-kv-box">
                    <div className="fam-kv-label">Family Head Name</div>
                    <div className="fam-kv-val">{familyHeadName}</div>
                  </div>
                  <div className="fam-kv-box">
                    <div className="fam-kv-label">Mobile Number</div>
                    <div className="fam-kv-val font-mono">{profile?.mobile || '—'}</div>
                  </div>
                  <div className="fam-kv-box">
                    <div className="fam-kv-label">Household ID</div>
                    <div className="fam-kv-val font-mono">{householdId}</div>
                  </div>
                  <div className="fam-kv-box">
                    <div className="fam-kv-label">Registered On</div>
                    <div className="fam-kv-val">{formatTime(profile?.registeredAt)}</div>
                  </div>
                </div>

                <button type="button" className="btn btn-danger" style={{ alignSelf: 'flex-start' }} onClick={handleLogout}>
                  <LogOut size={16} /> Logout from Family Portal
                </button>
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
