import React, { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import {
  Snowflake,
  ChevronDown,
  Home,
  Mic,
  ShieldCheck,
  BellRing,
  Users,
  CloudSnow,
  AlertTriangle,
  ArrowRight,
  Flame,
  Wind,
  LayoutDashboard,
  UserPlus
} from 'lucide-react';
import LandingNavbar from '../components/landing/LandingNavbar';
import Snowfall from '../components/landing/Snowfall';
import GridDistortion from '../components/landing/GridDistortion';
import SplashCursor from '../components/landing/SplashCursor';
import Button from '../components/common/Button';
import { useAuth } from '../context/AuthContext';
import { useLenis } from '../hooks/useLenis';

gsap.registerPlugin(ScrollTrigger);

const STEPS = [
  {
    num: '01',
    title: 'Hindi Voice Check-in',
    desc: 'Simple, respectful evening voice prompts in Hindi ask about indoor heating and ventilation.'
  },
  {
    num: '02',
    title: 'Household Responses',
    desc: 'Residents answer naturally about coal/angithi use, open windows, and sleeping arrangements.'
  },
  {
    num: '03',
    title: 'Rule-Based Risk Assessment',
    desc: 'A transparent rule engine evaluates self-reported combinations—never guessing or treating unknowns as safe.'
  },
  {
    num: '04',
    title: 'Community Follow-up',
    desc: 'ASHA workers receive prioritized follow-up lists to guide families toward safer winter practices.'
  }
];

const FEATURES = [
  {
    icon: Home,
    title: 'Household Monitoring',
    desc: 'Track nightly check-in status, fuel types, and self-reported ventilation across wards.',
    route: '/households'
  },
  {
    icon: Mic,
    title: 'Hindi Voice Check-ins',
    desc: 'Accessible Hindi voice interaction simulator designed for rural and urban households.',
    route: '/voice-checkins'
  },
  {
    icon: ShieldCheck,
    title: 'Risk Assessment',
    desc: 'Deterministic safety rules that flag high-risk indoor combustion and sleeping setups.',
    route: '/risk-assessment'
  },
  {
    icon: BellRing,
    title: 'Live Safety Alerts',
    desc: 'Clear triage of simulated critical and warning reports for rapid community coordination.',
    route: '/alerts'
  },
  {
    icon: Users,
    title: 'ASHA Worker Coordination',
    desc: 'Assign households, monitor pending visits, and support frontline community health workers.',
    route: '/asha-workers'
  },
  {
    icon: CloudSnow,
    title: 'Weather Monitoring',
    desc: 'Simulated cold-wave tracking and ward-level preparedness maps during winter drops.',
    route: '/weather'
  }
];

const IMPACT_STATS = [
  { label: 'Registered Households (DEMO DATA)', value: '2,450' },
  { label: 'Completed Check-ins (DEMO DATA)', value: '2,265' },
  { label: 'Community Workers (DEMO DATA)', value: '48' },
  { label: 'Safety Follow-ups (DEMO DATA)', value: '312' }
];

export default function LandingPage() {
  const navigate = useNavigate();
  const { isAuthenticated, user, getDashboardPathForRole } = useAuth();
  const rootRef = useRef(null);

  useLenis();

  useEffect(() => {
    const ctx = gsap.context(() => {
      // Hero entrance stagger
      gsap.from('.hero-stagger', {
        y: 28,
        opacity: 0,
        duration: 0.85,
        stagger: 0.12,
        ease: 'power3.out',
        clearProps: 'transform'
      });

      gsap.from('.hero-float-card', {
        y: 30,
        opacity: 0,
        duration: 0.95,
        delay: 0.25,
        ease: 'power3.out',
        clearProps: 'transform'
      });

      // Scroll-triggered section reveals
      gsap.utils.toArray('.reveal').forEach((section) => {
        gsap.from(section, {
          y: 34,
          opacity: 0,
          duration: 0.8,
          ease: 'power2.out',
          clearProps: 'transform',
          scrollTrigger: {
            trigger: section,
            start: 'top 84%',
            once: true
          }
        });
      });

      // Staggered grids
      ['.steps-grid .step-card', '.features-grid .feature-card', '.impact-grid .impact-card'].forEach((selector) => {
        const items = gsap.utils.toArray(selector);
        if (!items.length) return;
        gsap.from(items, {
          y: 26,
          opacity: 0,
          duration: 0.65,
          stagger: 0.1,
          ease: 'power2.out',
          clearProps: 'transform',
          scrollTrigger: {
            trigger: items[0],
            start: 'top 86%',
            once: true
          }
        });
      });
    }, rootRef);

    return () => ctx.revert();
  }, []);

  return (
    <div ref={rootRef} className="landing-root">
      <SplashCursor
        colors={['#38BDF8', '#93C5FD', '#F59E0B']}
        rainbow={false}
        intensity={0.55}
        size={0.85}
        glow={0.18}
        zIndex={45}
      />
      <LandingNavbar />

      {/* SECTION 1 – FULL-SCREEN WINTER HERO */}
      <section id="home" className="winter-hero">
        <div
          style={{
            position: 'absolute',
            inset: 0,
            width: '100%',
            height: '100%',
            zIndex: 1
          }}
        >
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
        <Snowfall density={115} speedScale={1} />

        <div className="hero-inner">
          <div>
            <div className="hero-kicker hero-stagger">
              <Snowflake size={14} />
              <span>KHIDKI – Angithi Alert · Winter Safety Platform</span>
            </div>
            <h1 className="hero-h1 hero-stagger">
              Winter Is Beautiful.
              <br />
              Your Home Should Be Safe.
            </h1>
            <p className="hero-lead hero-stagger">
              Bringing intelligent household safety awareness and community protection to cold winter nights.
            </p>
            <div className="hero-cta-row hero-stagger">
              {isAuthenticated ? (
                <Button
                  variant="accent"
                  onClick={() => navigate(getDashboardPathForRole(user.role))}
                >
                  <LayoutDashboard size={16} />
                  <span>Go to Dashboard</span>
                </Button>
              ) : (
                <Button
                  variant="accent"
                  onClick={() => navigate('/register-family')}
                >
                  <UserPlus size={16} />
                  <span>Register Your Family</span>
                </Button>
              )}
              <a href="#about" className="btn btn-outline" style={{ backgroundColor: 'rgba(255,255,255,0.08)', color: '#FFFFFF', borderColor: 'rgba(255,255,255,0.25)' }}>
                Explore KHIDKI <ArrowRight size={16} />
              </a>
              <a
                href="#winter-safety"
                className="btn btn-outline"
                style={{ backgroundColor: 'rgba(255,255,255,0.08)', color: '#FFFFFF', borderColor: 'rgba(255,255,255,0.25)' }}
              >
                Winter Safety Guide
              </a>
            </div>
          </div>

          <aside className="hero-float-card" aria-label="Simulated Winter Safety Monitoring Card">
            <div className="flex justify-between items-center mb-4">
              <span className="text-xs font-bold" style={{ color: '#FBBF24', letterSpacing: '0.06em' }}>
                WINTER SAFETY MONITOR
              </span>
              <span className="badge badge-info">DEMO DATA</span>
            </div>
            <div className="kv-grid mb-4" style={{ gap: '0.65rem' }}>
              <div style={{ background: 'rgba(255,255,255,0.06)', padding: '0.75rem', borderRadius: '10px' }}>
                <div className="text-xs" style={{ color: '#94A3B8' }}>Night Temp (Demo)</div>
                <div style={{ fontSize: '1.3rem', fontWeight: 800 }}>3°C · Cold Wave</div>
              </div>
              <div style={{ background: 'rgba(255,255,255,0.06)', padding: '0.75rem', borderRadius: '10px' }}>
                <div className="text-xs" style={{ color: '#94A3B8' }}>Check-ins Tonight</div>
                <div style={{ fontSize: '1.3rem', fontWeight: 800, color: '#4ADE80' }}>1,820 Safe</div>
              </div>
            </div>
            <div
              style={{
                padding: '0.75rem',
                borderRadius: '10px',
                background: 'rgba(245, 158, 11, 0.14)',
                border: '1px solid rgba(245, 158, 11, 0.3)',
                fontSize: '0.8rem',
                color: '#FDE68A'
              }}
            >
              Simulated prototype metrics: prioritizing ASHA follow-ups for closed-room coal heating reports.
            </div>
          </aside>
        </div>

        <a href="#about" className="scroll-indicator" aria-label="Scroll to discover KHIDKI">
          <span>Scroll to explore</span>
          <ChevronDown size={18} />
        </a>
      </section>

      {/* SECTION 2 – THE WINTER CHALLENGE */}
      <section id="about" className="section-light">
        <div className="section-container challenge-grid reveal">
          <div>
            <div className="section-eyebrow">The Winter Challenge</div>
            <h2 className="section-heading">When Winter Gets Colder, Safety Matters More.</h2>
            <p className="text-secondary" style={{ lineHeight: 1.7, marginBottom: '1rem' }}>
              During severe winter cold waves, many households rely on indoor coal-burning devices (angithi, sigri, or wood stoves) to stay warm overnight. When windows and doors are kept tightly shut to block freezing air, invisible and odorless carbon monoxide (CO) can build up silently.
            </p>
            <p className="text-secondary" style={{ lineHeight: 1.7 }}>
              KHIDKI helps communities stay proactive—combining simple Hindi voice check-ins, transparent safety rules, and ASHA worker coordination so families receive timely awareness before a cold night turns dangerous.
            </p>
          </div>

          <div className="challenge-visual">
            <div className="flex items-center gap-3 mb-4">
              <div style={{ width: 42, height: 42, borderRadius: 10, background: 'rgba(245,158,11,0.2)', color: '#FBBF24', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Flame size={22} />
              </div>
              <div>
                <div className="font-bold">Indoor Combustion + Closed Rooms</div>
                <div className="text-xs" style={{ color: '#94A3B8' }}>Why ventilation awareness saves lives</div>
              </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.8rem', fontSize: '0.88rem', color: '#E2E8F0' }}>
              <div style={{ padding: '0.85rem', borderRadius: '10px', background: 'rgba(255,255,255,0.06)' }}>
                <strong>Silent Hazard:</strong> Carbon monoxide has no smell or visible smoke, making early awareness critical.
              </div>
              <div style={{ padding: '0.85rem', borderRadius: '10px', background: 'rgba(255,255,255,0.06)' }}>
                <strong>Sleeping Risk:</strong> Leaving an angithi burning in a closed room while sleeping is a high-risk combination.
              </div>
              <div style={{ padding: '0.85rem', borderRadius: '10px', background: 'rgba(255,255,255,0.06)' }}>
                <strong>Human-First Reach:</strong> Voice check-ins in Hindi + trusted ASHA workers bridge the last mile.
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 3 – HOW KHIDKI WORKS */}
      <section className="section-dark">
        <img
          src="/assets/demo/winter-workflow-khidki.jpg"
          alt="Community health worker approaching a warmly lit rural home with an open winter window"
          className="final-cta-bg"
          style={{ opacity: 0.88 }}
        />
        <div className="final-cta-overlay" aria-hidden="true" />
        <Snowfall density={35} speedScale={0.65} />
        <div className="section-container reveal">
          <div className="section-eyebrow">Workflow Architecture</div>
          <h2 className="section-heading">How KHIDKI Works</h2>
          <p style={{ color: '#CBD5E1', maxWidth: '640px' }}>
            Four connected steps turn nightly winter check-ins into structured, community-led protection.
          </p>

          <div className="steps-grid">
            {STEPS.map((s) => (
              <div key={s.num} className="step-card">
                <div className="step-num">{s.num}</div>
                <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#FFFFFF', marginBottom: '0.5rem' }}>
                  {s.title}
                </h3>
                <p className="text-sm" style={{ color: '#CBD5E1', lineHeight: 1.6 }}>{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 4 – KHIDKI FEATURES */}
      <section id="features" className="section-light">
        <div className="section-container reveal">
          <div className="section-eyebrow">Platform Capabilities</div>
          <h2 className="section-heading">Built for Public-Safety Coordination</h2>
          <p className="text-secondary" style={{ maxWidth: '640px' }}>
            Explore every module of the KHIDKI prototype platform—designed for clarity, speed, and community trust.
          </p>

          <div className="features-grid">
            {FEATURES.map((f) => {
              const Icon = f.icon;
              return (
                <article
                  key={f.title}
                  className="feature-card"
                  style={{ cursor: 'pointer' }}
                  onClick={() => navigate(f.route)}
                >
                  <div className="feature-icon">
                    <Icon size={20} />
                  </div>
                  <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#101B33', marginBottom: '0.45rem' }}>
                    {f.title}
                  </h3>
                  <p className="text-sm text-secondary" style={{ lineHeight: 1.6, marginBottom: '0.85rem' }}>
                    {f.desc}
                  </p>
                  <span className="text-xs font-bold" style={{ color: '#D97706' }}>
                    Open Module &rarr;
                  </span>
                </article>
              );
            })}
          </div>
        </div>
      </section>

      {/* SECTION 5 – WINTER SAFETY AWARENESS */}
      <section id="winter-safety" className="section-dark">
        <img
          src="/assets/demo/winter-angithi-evening.jpg"
          alt="Winter evening angithi scene"
          className="final-cta-bg"
          style={{ opacity: 0.85 }}
        />
        <div className="final-cta-overlay" aria-hidden="true" />
        <Snowfall density={40} speedScale={0.7} />
        <div className="section-container reveal">
          <div className="section-eyebrow">Public Health Guidance</div>
          <h2 className="section-heading">Stay Warm. Stay Alert. Stay Safe.</h2>

          <div className="grid-2 mt-4" style={{ marginTop: '2rem', alignItems: 'stretch' }}>
            <div className="step-card" style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
              <div className="flex items-center gap-2 font-bold" style={{ color: '#FBBF24' }}>
                <Wind size={18} />
                <span>Essential Winter Heating Precautions</span>
              </div>
              <ul style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', fontSize: '0.9rem', color: '#E2E8F0', paddingLeft: '1rem' }}>
                <li>Never leave coal, charcoal (angithi), or wood burning inside a closed room while sleeping.</li>
                <li>Extinguish burning fuel safely outdoors before family members go to sleep.</li>
                <li>Do not rely on folk myths (such as placing a bowl of water) to remove carbon monoxide.</li>
                <li>Certified CO alarms are helpful supplementary safeguards, not a substitute for safe ventilation.</li>
              </ul>
            </div>

            <div className="emergency-box" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: '0.75rem' }}>
              <div className="flex items-center gap-2 font-bold" style={{ fontSize: '1.05rem', color: '#FCA5A5' }}>
                <AlertTriangle size={20} />
                <span>Suspected Carbon Monoxide Poisoning</span>
              </div>
              <p style={{ fontSize: '0.94rem', lineHeight: 1.65, color: '#FEE2E2' }}>
                If anyone experiences headache, dizziness, nausea, or confusion near indoor heating:
                <strong> Leave the building immediately for fresh air. Seek emergency medical help. Do not re-enter until authorities confirm it is safe.</strong>
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 6 – COMMUNITY IMPACT */}
      <section className="section-light">
        <div className="section-container reveal">
          <div style={{ textAlign: 'center', maxWidth: '640px', margin: '0 auto' }}>
            <div className="section-eyebrow">Simulated Prototype Metrics</div>
            <h2 className="section-heading">Community Impact Overview</h2>
            <p className="text-secondary text-sm">
              Illustrative figures demonstrating how KHIDKI tracks winter preparedness across wards. All values below are DEMO DATA.
            </p>
          </div>

          <div className="impact-grid">
            {IMPACT_STATS.map((stat) => (
              <div key={stat.label} className="impact-card">
                <div className="impact-val">{stat.value}</div>
                <div className="text-xs font-semibold text-muted" style={{ marginTop: '0.4rem' }}>
                  {stat.label}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 7 – FINAL CALL TO ACTION */}
      <section className="final-cta">
        <img
          src="/assets/demo/winter-angithi-evening.jpg"
          alt="Two people warming their hands by a glowing outdoor angithi fire in winter"
          className="final-cta-bg"
        />
        <div className="final-cta-overlay" aria-hidden="true" />
        <Snowfall density={50} speedScale={0.75} />
        <div className="section-container reveal" style={{ maxWidth: '720px' }}>
          <h2 className="section-heading" style={{ fontSize: 'clamp(2rem, 4vw, 3rem)' }}>
            Let&apos;s Make Every Winter Safer.
          </h2>
          <p style={{ color: '#CBD5E1', fontSize: '1.05rem', marginBottom: '2rem' }}>
            Explore the interactive KHIDKI Safety Dashboard, Hindi Voice Check-in Simulator, and Risk Assessment Engine.
          </p>
          <Button variant="accent" onClick={() => navigate('/dashboard')} style={{ padding: '0.85rem 1.75rem', fontSize: '0.95rem' }}>
            Enter Safety Dashboard <ArrowRight size={18} />
          </Button>
        </div>
      </section>

      {/* SECTION 8 – FOOTER */}
      <footer id="contact" className="landing-footer">
        <div className="footer-grid">
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="brand-icon" style={{ width: 32, height: 32 }}>
                <Flame size={17} />
              </div>
              <span style={{ fontFamily: 'var(--font-display)', fontWeight: 800, color: '#FFFFFF', fontSize: '1.05rem' }}>
                KHIDKI – Angithi Alert
              </span>
            </div>
            <p className="text-xs" style={{ lineHeight: 1.65 }}>
              Every Home Safe. Every Winter. A social-impact winter safety awareness and community monitoring prototype.
            </p>
          </div>

          <div>
            <div className="font-bold text-sm" style={{ color: '#FFFFFF', marginBottom: '0.75rem' }}>Navigation</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', fontSize: '0.82rem' }}>
              <a href="#home">Home</a>
              <a href="#about">About</a>
              <a href="#features">Features</a>
              <a href="#winter-safety">Winter Safety</a>
            </div>
          </div>

          <div>
            <div className="font-bold text-sm" style={{ color: '#FFFFFF', marginBottom: '0.75rem' }}>Safety Info</div>
            <p className="text-xs" style={{ lineHeight: 1.6 }}>
              Prototype demo only. Self-reported check-ins do not detect carbon monoxide or replace emergency services.
            </p>
          </div>

          <div>
            <div className="font-bold text-sm" style={{ color: '#FFFFFF', marginBottom: '0.75rem' }}>Contact (Demo)</div>
            <div className="text-xs" style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
              <span>support@khidki-demo.org</span>
              <span>Community Helpline: +91 1800-000-000 (Demo)</span>
            </div>
          </div>
        </div>

        <div
          style={{
            maxWidth: '1200px',
            margin: '2.5rem auto 0',
            paddingTop: '1.25rem',
            borderTop: '1px solid rgba(255,255,255,0.08)',
            display: 'flex',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '0.75rem',
            fontSize: '0.75rem'
          }}
        >
          <span>&copy; 2026 KHIDKI – Angithi Alert. Hackathon Prototype.</span>
          <span>All displayed metrics are fictional DEMO DATA.</span>
        </div>
      </footer>
    </div>
  );
}
