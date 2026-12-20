import React, { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import {
  Flame,
  LayoutDashboard,
  ArrowRight,
  Snowflake,
  ClipboardCheck,
  MessageSquarePlus,
  AlertTriangle,
  Users
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import Snowfall from '../components/landing/Snowfall';
import GridDistortion from '../components/landing/GridDistortion';
import SplashCursor from '../components/landing/SplashCursor';
import UserProfileDropdown from '../components/layout/UserProfileDropdown';
import Button from '../components/common/Button';
import { ASHA_ASSIGNED_HOUSEHOLDS } from '../data/ashaFieldData';
import { useLenis } from '../hooks/useLenis';

gsap.registerPlugin(ScrollTrigger);

export default function AshaLandingPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const rootRef = useRef(null);

  useLenis();

  useEffect(() => {
    const ctx = gsap.context(() => {
      gsap.from('.asha-hero-stagger', {
        y: 26,
        opacity: 0,
        duration: 0.85,
        stagger: 0.12,
        ease: 'power3.out',
        clearProps: 'transform'
      });

      gsap.from('.asha-glow-card', {
        y: 28,
        opacity: 0,
        duration: 0.9,
        delay: 0.25,
        ease: 'power3.out',
        clearProps: 'transform'
      });

      gsap.from('#asha-workflow .feature-card', {
        y: 26,
        opacity: 0,
        duration: 0.7,
        stagger: 0.12,
        ease: 'power2.out',
        clearProps: 'transform',
        scrollTrigger: {
          trigger: '#asha-workflow',
          start: 'top 82%',
          once: true
        }
      });
    }, rootRef);

    return () => ctx.revert();
  }, []);

  const totalAssigned = ASHA_ASSIGNED_HOUSEHOLDS.length;
  const todaysVisits = ASHA_ASSIGNED_HOUSEHOLDS.filter((h) => h.scheduledToday).length;
  const pendingCount = ASHA_ASSIGNED_HOUSEHOLDS.filter((h) => h.visitStatus !== 'Completed').length;
  const completedCount = ASHA_ASSIGNED_HOUSEHOLDS.filter((h) => h.visitStatus === 'Completed').length;

  return (
    <div ref={rootRef} className="landing-root">
      <SplashCursor
        colors={['#38BDF8', '#BAE6FD', '#F59E0B']}
        rainbow={false}
        intensity={0.48}
        size={0.82}
        glow={0.2}
        zIndex={45}
      />
      {/* ASHA Landing Navbar */}
      <header className="landing-nav scrolled">
        <div className="flex items-center gap-3">
          <div className="brand-icon">
            <Flame size={20} />
          </div>
          <div>
            <div style={{ fontFamily: 'var(--font-display)', fontWeight: 800, fontSize: '1.05rem', color: '#FFFFFF', letterSpacing: '0.04em' }}>
              KHIDKI
            </div>
            <div style={{ fontSize: '0.66rem', color: '#7DD3FC' }}>ASHA Field Portal</div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <Button variant="accent" size="sm" onClick={() => navigate('/asha-dashboard')}>
            <LayoutDashboard size={15} />
            <span>ASHA Dashboard</span>
          </Button>
          <UserProfileDropdown variant="landing" />
        </div>
      </header>

      {/* Full-Screen Winter ASHA Hero */}
      <section className="winter-hero">
        <div style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', zIndex: 1 }}>
          <GridDistortion
            imageSrc="/assets/demo/day-snow-landscape.jpg"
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
        <div className="winter-fog" />
        <div className="asha-aurora-glow" />
        <Snowfall density={95} speedScale={0.95} />

        <div className="hero-inner">
          <div>
            <div className="hero-kicker asha-hero-stagger">
              <Snowflake size={14} />
              <span>Namaste, {user?.name || 'Sunita Devi'} · {user?.ward || 'Ward 1 - Rampur North'}</span>
            </div>
            <h1 className="hero-h1 asha-hero-stagger">
              Every Visit Protects
              <br />
              a Family This Winter.
            </h1>
            <p className="hero-lead asha-hero-stagger">
              Welcome to your KHIDKI ASHA Field Portal. Review your assigned households, prioritize closed-room coal heating follow-ups, and keep your community safe during cold nights.
            </p>
            <div className="hero-cta-row asha-hero-stagger">
              <Button variant="accent" className="asha-btn-glow" onClick={() => navigate('/asha-dashboard')}>
                <LayoutDashboard size={17} />
                <span>Open ASHA Dashboard</span>
                <ArrowRight size={16} />
              </Button>
              <a
                href="#asha-workflow"
                className="btn btn-outline"
                style={{ backgroundColor: 'rgba(255,255,255,0.08)', color: '#FFFFFF', borderColor: 'rgba(255,255,255,0.25)' }}
              >
                Field Visit Guide
              </a>
            </div>
          </div>

          <aside className="hero-float-card asha-glow-card" aria-label="ASHA Field Summary Card">
            <div className="flex justify-between items-center mb-4">
              <span className="text-xs font-bold" style={{ color: '#7DD3FC', letterSpacing: '0.06em' }}>
                YOUR FIELD SUMMARY
              </span>
              <span className="badge badge-warning">DEMO DATA</span>
            </div>
            <div className="kv-grid mb-4" style={{ gap: '0.65rem' }}>
              <div style={{ background: 'rgba(255,255,255,0.06)', padding: '0.75rem', borderRadius: '10px' }}>
                <div className="text-xs" style={{ color: '#94A3B8' }}>Assigned Households</div>
                <div style={{ fontSize: '1.35rem', fontWeight: 800 }}>{totalAssigned}</div>
              </div>
              <div style={{ background: 'rgba(255,255,255,0.06)', padding: '0.75rem', borderRadius: '10px' }}>
                <div className="text-xs" style={{ color: '#94A3B8' }}>Today&apos;s Visits</div>
                <div style={{ fontSize: '1.35rem', fontWeight: 800, color: '#FBBF24' }}>{todaysVisits}</div>
              </div>
              <div style={{ background: 'rgba(255,255,255,0.06)', padding: '0.75rem', borderRadius: '10px' }}>
                <div className="text-xs" style={{ color: '#94A3B8' }}>Pending Follow-ups</div>
                <div style={{ fontSize: '1.35rem', fontWeight: 800, color: '#F87171' }}>{pendingCount}</div>
              </div>
              <div style={{ background: 'rgba(255,255,255,0.06)', padding: '0.75rem', borderRadius: '10px' }}>
                <div className="text-xs" style={{ color: '#94A3B8' }}>Completed</div>
                <div style={{ fontSize: '1.35rem', fontWeight: 800, color: '#4ADE80' }}>{completedCount}</div>
              </div>
            </div>
            <Button
              variant="accent"
              style={{ width: '100%' }}
              onClick={() => navigate('/asha-dashboard')}
            >
              Go to Assigned Households &rarr;
            </Button>
          </aside>
        </div>
      </section>

      {/* Field Workflow Section */}
      <section id="asha-workflow" className="section-light">
        <div className="section-container">
          <div className="section-eyebrow">ASHA Field Workflow</div>
          <h2 className="section-heading">How to Complete Your Evening Safety Visits</h2>
          <p className="text-secondary" style={{ maxWidth: '640px' }}>
            Follow these three simple steps on your ASHA Dashboard (simulated prototype data).
          </p>

          <div className="features-grid" style={{ marginTop: '2rem' }}>
            <div className="feature-card">
              <div className="feature-icon"><Users size={20} /></div>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 700, marginBottom: '0.45rem' }}>1. Review Assigned Homes</h3>
              <p className="text-sm text-secondary">Check households marked Critical or Warning first, especially where coal angithi is used indoors.</p>
            </div>
            <div className="feature-card">
              <div className="feature-icon"><ClipboardCheck size={20} /></div>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 700, marginBottom: '0.45rem' }}>2. Update Visit Status</h3>
              <p className="text-sm text-secondary">Mark visits as In Progress or Completed as you verify safe ventilation with families.</p>
            </div>
            <div className="feature-card">
              <div className="feature-icon"><MessageSquarePlus size={20} /></div>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 700, marginBottom: '0.45rem' }}>3. Add Notes &amp; Escalate</h3>
              <p className="text-sm text-secondary">Record follow-up notes or report urgent concerns directly to the district coordinator.</p>
            </div>
          </div>

          <div
            style={{
              marginTop: '2.25rem',
              padding: '1.25rem 1.5rem',
              borderRadius: '14px',
              background: '#FEF2F2',
              border: '1px solid #FECACA',
              color: '#7F1D1D',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '1rem'
            }}
          >
            <div className="flex items-center gap-3" style={{ flex: 1, minWidth: '240px' }}>
              <AlertTriangle size={20} style={{ color: '#DC2626', flexShrink: 0 }} />
              <div className="text-sm">
                <strong>Safety Reminder:</strong> If a household reports symptoms of CO exposure, advise leaving the building immediately for fresh air and seeking emergency medical help.
              </div>
            </div>
            <Button variant="primary" onClick={() => navigate('/asha-dashboard')}>
              Open ASHA Dashboard
            </Button>
          </div>
        </div>
      </section>
    </div>
  );
}
