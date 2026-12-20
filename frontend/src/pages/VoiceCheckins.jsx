import React, { useState, useRef } from 'react';
import { Link } from 'react-router-dom';
import { Mic, Play, Square, RotateCcw, ShieldAlert, ExternalLink } from 'lucide-react';
import toast from 'react-hot-toast';
import DashboardLayout from '../components/layout/DashboardLayout';
import Button from '../components/common/Button';
import StatusBadge from '../components/common/StatusBadge';

const SCRIPT_TURNS = [
  {
    sender: 'assistant',
    text: 'नमस्ते! KHIDKI की ओर से सर्दियों में घर की सुरक्षा के लिए कॉल किया गया है। क्या आप अभी कमरे में अंगीठी या कोयले का इस्तेमाल कर रहे हैं?',
    parsedUpdate: {}
  },
  {
    sender: 'user',
    text: 'हाँ, हम अंगीठी जला रहे हैं।',
    parsedUpdate: { fuel: 'Coal (Angithi)', step: 1 }
  },
  {
    sender: 'assistant',
    text: 'क्या कमरे में हवा आने-जाने के लिए खिड़की खुली है?',
    parsedUpdate: {}
  },
  {
    sender: 'user',
    text: 'नहीं, सभी खिड़कियाँ बंद हैं।',
    parsedUpdate: { ventilation: 'Windows Closed', step: 2 }
  },
  {
    sender: 'assistant',
    text: 'क्या परिवार के सदस्य उसी कमरे में सोने वाले हैं?',
    parsedUpdate: {}
  },
  {
    sender: 'user',
    text: 'हाँ।',
    parsedUpdate: { sleeping: 'Same Room', risk: 'CRITICAL', step: 3 }
  }
];

export default function VoiceCheckins() {
  const [messages, setMessages] = useState([]);
  const [isRunning, setIsRunning] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [parsed, setParsed] = useState({ fuel: 'Pending', ventilation: 'Pending', sleeping: 'Pending', risk: 'Pending', step: 0 });
  const timersRef = useRef([]);

  const clearTimers = () => {
    timersRef.current.forEach((t) => clearTimeout(t));
    timersRef.current = [];
  };

  const startDemo = () => {
    clearTimers();
    setMessages([]);
    setParsed({ fuel: 'Pending', ventilation: 'Pending', sleeping: 'Pending', risk: 'Pending', step: 0 });
    setIsRunning(true);

    let delay = 300;
    SCRIPT_TURNS.forEach((turn, idx) => {
      const typingTimer = setTimeout(() => setIsTyping(true), delay);
      timersRef.current.push(typingTimer);
      delay += 900;

      const msgTimer = setTimeout(() => {
        setIsTyping(false);
        const time = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        setMessages((prev) => [...prev, { ...turn, time, id: idx }]);
        if (turn.parsedUpdate && Object.keys(turn.parsedUpdate).length > 0) {
          setParsed((prev) => ({ ...prev, ...turn.parsedUpdate }));
        }
        if (idx === SCRIPT_TURNS.length - 1) {
          setIsRunning(false);
          toast.success('Simulated Hindi check-in completed');
        }
      }, delay);
      timersRef.current.push(msgTimer);
      delay += 600;
    });
  };

  const endDemo = () => {
    clearTimers();
    setIsRunning(false);
    setIsTyping(false);
  };

  const restartDemo = () => {
    endDemo();
    setMessages([]);
    setParsed({ fuel: 'Pending', ventilation: 'Pending', sleeping: 'Pending', risk: 'Pending', step: 0 });
  };

  return (
    <DashboardLayout title="Hindi Voice Check-in Center" breadcrumb="Voice Check-ins">
      <div className="mb-6" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Hindi Voice Check-in Center</h1>
          <p className="text-sm text-muted">
            Simulate a simple household safety conversation in Hindi, or open the live backend Nami Voice Agent (Whisper STT + Neural TTS + `khidki_rules`).
          </p>
        </div>
        <Link to="/nami-console" className="btn btn-primary" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
          <Mic size={16} /> Open Nami Live AI <ExternalLink size={14} />
        </Link>
      </div>

      <div className="grid-2">
        {/* LEFT SIDE: Voice Assistant & Chat */}
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Voice Assistant Simulator (Browser Demo)</h2>
              <p className="card-subtitle">Status: {isRunning ? 'Simulated Conversation Active' : 'Ready'}</p>
            </div>
            <span className="badge badge-info">Hindi (hi-IN) Demo</span>
          </div>

          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '1rem',
                borderRadius: '12px',
                backgroundColor: 'var(--color-surface-subtle)',
                border: '1px solid var(--border-color)'
              }}
            >
              <div className="flex items-center gap-3">
                <div
                  style={{
                    width: '48px',
                    height: '48px',
                    borderRadius: '50%',
                    backgroundColor: isRunning ? 'var(--color-critical)' : 'var(--color-primary)',
                    color: '#FFFFFF',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center'
                  }}
                >
                  <Mic size={22} />
                </div>
                <div>
                  <div className="font-bold text-sm">KHIDKI Hindi Voice Bot (Demo)</div>
                  <div className="text-xs text-muted">Simulated scripted playback — no microphone required</div>
                </div>
              </div>
              <div className="flex gap-2">
                {!isRunning ? (
                  <Button variant="accent" size="sm" onClick={startDemo}>
                    <Play size={14} /> Start Demo
                  </Button>
                ) : (
                  <Button variant="danger" size="sm" onClick={endDemo}>
                    <Square size={14} /> End
                  </Button>
                )}
                <Button variant="outline" size="sm" onClick={restartDemo}>
                  <RotateCcw size={14} /> Restart
                </Button>
              </div>
            </div>

            <div
              style={{
                minHeight: '310px',
                maxHeight: '360px',
                overflowY: 'auto',
                display: 'flex',
                flexDirection: 'column',
                gap: '0.75rem',
                padding: '0.5rem'
              }}
            >
              {messages.length === 0 && !isTyping && (
                <div className="text-sm text-muted" style={{ margin: 'auto', textAlign: 'center' }}>
                  Click <strong>Start Demo</strong> to run the simulated Hindi safety conversation.
                </div>
              )}

              {messages.map((m) => (
                <div key={m.id} className={`chat-bubble ${m.sender}`}>
                  <div className="text-xs" style={{ opacity: 0.75, marginBottom: '0.2rem' }}>
                    {m.sender === 'assistant' ? 'KHIDKI Assistant' : 'Household Resident'} · {m.time}
                  </div>
                  <div>{m.text}</div>
                </div>
              ))}

              {isTyping && (
                <div className="chat-bubble assistant text-xs text-muted">
                  Simulated speaker is responding...
                </div>
              )}
            </div>
          </div>
        </div>

        {/* RIGHT SIDE: Household Info, Progress & Parsed Responses */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Demo Household &amp; Check-in Progress</h2>
              <span className="text-xs font-mono">Step {parsed.step} / 3</span>
            </div>
            <div className="card-body">
              <div className="kv-grid mb-4">
                <div className="kv-box"><div className="kv-label">Household ID</div><div className="kv-val font-mono">HH-2401 (Demo)</div></div>
                <div className="kv-box"><div className="kv-label">Head of Household</div><div className="kv-val">Ramesh Prasad</div></div>
                <div className="kv-box"><div className="kv-label">Ward</div><div className="kv-val">Ward 1 - Rampur North</div></div>
                <div className="kv-box"><div className="kv-label">Assigned ASHA</div><div className="kv-val">Sunita Devi</div></div>
              </div>

              <div style={{ height: '8px', borderRadius: '999px', background: 'var(--color-surface-subtle)', overflow: 'hidden' }}>
                <div
                  style={{
                    width: `${(parsed.step / 3) * 100}%`,
                    height: '100%',
                    background: 'var(--color-accent)',
                    transition: 'width 300ms ease'
                  }}
                />
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Parsed Responses &amp; Risk Indicators</h2>
              {parsed.risk !== 'Pending' && <StatusBadge status={parsed.risk} />}
            </div>
            <div className="card-body">
              <div className="kv-grid mb-4">
                <div className="kv-box"><div className="kv-label">Heating Fuel</div><div className="kv-val">{parsed.fuel}</div></div>
                <div className="kv-box"><div className="kv-label">Ventilation</div><div className="kv-val">{parsed.ventilation}</div></div>
                <div className="kv-box"><div className="kv-label">Sleeping Arrangement</div><div className="kv-val">{parsed.sleeping}</div></div>
                <div className="kv-box"><div className="kv-label">Demo Classification</div><div className="kv-val">{parsed.risk}</div></div>
              </div>

              {parsed.risk === 'CRITICAL' && (
                <div
                  style={{
                    padding: '0.85rem 1rem',
                    borderRadius: '10px',
                    backgroundColor: 'var(--color-critical-soft)',
                    border: '1px solid var(--color-critical-border)',
                    display: 'flex',
                    gap: '0.65rem',
                    alignItems: 'flex-start'
                  }}
                >
                  <ShieldAlert size={18} style={{ color: 'var(--color-critical)', flexShrink: 0, marginTop: '2px' }} />
                  <div className="text-xs">
                    <strong>High-Risk Combination Reported (Demo):</strong> Coal angithi in closed room where family sleeps. Recommend immediate fresh air evacuation guidance and ASHA follow-up.
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
