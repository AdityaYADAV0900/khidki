import React, { useEffect, useRef, useState } from 'react';
import {
  Mic,
  MicOff,
  Send,
  Volume2,
  RotateCcw,
  ShieldAlert,
  ExternalLink,
  Activity,
  Monitor,
  MessageSquare,
} from 'lucide-react';
import toast from 'react-hot-toast';
import DashboardLayout from '../components/layout/DashboardLayout';
import Button from '../components/common/Button';
import { API_CONFIG, khidkiApi } from '../services/api';

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = String(reader.result || '');
      resolve(result.includes(',') ? result.split(',')[1] : result);
    };
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

export default function NamiLiveConsole() {
  const [activeTab, setActiveTab] = useState('native'); // 'native' | 'full'
  const [health, setHealth] = useState({ ok: false, checked: false, storage: '' });
  const [households, setHouseholds] = useState([]);
  const [householdId, setHouseholdId] = useState('DEMO-001');
  const [checkinId, setCheckinId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [recording, setRecording] = useState(false);
  const [lastAssessment, setLastAssessment] = useState(null);
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const audioRef = useRef(null);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const h = await khidkiApi.health();
        if (mounted) setHealth({ ok: true, checked: true, storage: h?.storage_mode || 'sqlite' });
      } catch {
        if (mounted) setHealth({ ok: false, checked: true, storage: '' });
      }
      try {
        const hh = await khidkiApi.listHouseholds();
        const items = hh?.items || hh?.households || [];
        if (mounted && items.length > 0) {
          setHouseholds(items);
          setHouseholdId(items[0].household_id || 'DEMO-001');
        }
      } catch {
        // Fallback to DEMO-001
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  const playReplyAudio = async (text) => {
    if (!text) return;
    try {
      const sp = await khidkiApi.namiSpeak({ text, voice: 'auto' });
      if (sp?.ok && sp?.audio_base64) {
        const mime = sp.mime || 'audio/mpeg';
        const src = `data:${mime};base64,${sp.audio_base64}`;
        if (!audioRef.current) audioRef.current = new Audio();
        audioRef.current.src = src;
        await audioRef.current.play().catch(() => {});
      }
    } catch {
      // Ignore audio playback errors
    }
  };

  const sendUtterance = async (text, resetSession = false) => {
    const clean = String(text || '').trim();
    if (!clean || sending) return;
    setSending(true);
    const time = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
    setMessages((prev) => [...prev, { role: 'user', text: clean, time }]);
    setInput('');
    try {
      const res = await khidkiApi.namiConverse({
        household_id: householdId,
        utterance: clean,
        checkin_id: resetSession ? null : checkinId,
        reset_session: resetSession,
      });
      if (res?.checkin_id) setCheckinId(res.checkin_id);
      if (res?.assessment) setLastAssessment(res.assessment);
      const reply = res?.reply_hindi || res?.reply || '(No reply text)';
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: reply,
          time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }),
          intent: res?.intent,
          status: res?.assessment?.status,
          lang: res?.reply_lang,
        },
      ]);
      if (autoSpeak) playReplyAudio(reply);
    } catch (err) {
      toast.error(`Backend error: ${err.message}`);
    } finally {
      setSending(false);
    }
  };

  const toggleMic = async () => {
    if (recording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' });
        const b64 = await blobToBase64(blob);
        try {
          const toastId = toast.loading('Transcribing with Whisper...');
          const tr = await khidkiApi.namiTranscribeAudio({ audio_base64: b64 });
          toast.dismiss(toastId);
          const transcript = String(tr?.transcript || tr?.text || '').trim();
          if (tr?.ok && transcript) {
            await sendUtterance(transcript);
          } else {
            toast.error(tr?.error || 'Could not transcribe audio.');
          }
        } catch (err) {
          toast.error(`Whisper transcription error: ${err.message}`);
        }
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setRecording(true);
      toast('Listening... click mic again to send.', { icon: '🎙️' });
    } catch {
      toast.error('Microphone permission denied or unavailable.');
    }
  };

  const resetChat = async () => {
    setMessages([]);
    setLastAssessment(null);
    setCheckinId(null);
    try {
      await khidkiApi.namiEndSession(householdId, 'ui_reset');
    } catch {
      // Ignore
    }
  };

  return (
    <DashboardLayout title="Nami Live AI & Backend Console" breadcrumb="Nami Live AI">
      <div className="mb-4" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem' }}>
        <div>
          <h1 style={{ fontSize: '1.45rem', fontWeight: 800 }}>Nami Live AI &amp; Voice Agent</h1>
          <p className="text-sm text-muted">
            Connected live to the Python backend (`127.0.0.1:8000`) — Hindi/Hinglish RAG+STaR pipeline, Whisper STT, Neural TTS, and deterministic safety rules.
          </p>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <span
            className={`badge ${health.ok ? 'badge-success' : 'badge-danger'}`}
            style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}
          >
            <Activity size={13} />
            {health.checked ? (health.ok ? `Backend Live (${health.storage})` : 'Backend Offline') : 'Checking...'}
          </span>
          <a
            href={API_CONFIG.BACKEND_CONSOLE_URL}
            target="_blank"
            rel="noreferrer"
            className="btn btn-secondary btn-sm"
            style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}
          >
            <ExternalLink size={14} /> Open :8000
          </a>
        </div>
      </div>

      {/* Tab switcher */}
      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem' }}>
        <button
          type="button"
          className={`btn ${activeTab === 'native' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveTab('native')}
          style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}
        >
          <MessageSquare size={15} /> Integrated Nami Voice UI
        </button>
        <button
          type="button"
          className={`btn ${activeTab === 'full' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveTab('full')}
          style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}
        >
          <Monitor size={15} /> Full :8000 Backend Console
        </button>
      </div>

      {activeTab === 'full' ? (
        <div className="card" style={{ overflow: 'hidden' }}>
          <iframe
            title="Khidki Backend Console"
            src={API_CONFIG.BACKEND_CONSOLE_URL}
            style={{ width: '100%', height: '78vh', border: 'none', display: 'block', background: '#0b1120' }}
            allow="microphone; autoplay"
          />
        </div>
      ) : (
        <div className="grid-2">
          {/* Chat / Voice Panel */}
          <div className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">Live Nami Conversation</h2>
                <p className="card-subtitle">Household: {householdId}</p>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <label style={{ fontSize: '0.78rem', display: 'inline-flex', alignItems: 'center', gap: '0.3rem', cursor: 'pointer' }}>
                  <input type="checkbox" checked={autoSpeak} onChange={(e) => setAutoSpeak(e.target.checked)} />
                  <Volume2 size={14} /> TTS
                </label>
                <Button variant="secondary" size="sm" onClick={resetChat}>
                  <RotateCcw size={14} /> Reset
                </Button>
              </div>
            </div>

            <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <select
                  value={householdId}
                  onChange={(e) => setHouseholdId(e.target.value)}
                  className="form-input"
                  style={{ maxWidth: '260px' }}
                >
                  {households.length > 0 ? (
                    households.map((h) => (
                      <option key={h.household_id} value={h.household_id}>
                        {h.household_id} — {h.display_name || h.ward_id}
                      </option>
                    ))
                  ) : (
                    <option value="DEMO-001">DEMO-001</option>
                  )}
                </select>
                <Button variant="secondary" size="sm" onClick={() => sendUtterance('Nami')}>
                  Wake &quot;Nami&quot;
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => sendUtterance('कमरे में अंगीठी जल रही है, खिड़की खुली है', true)}
                >
                  Test Angithi Check-in
                </Button>
              </div>

              <div
                style={{
                  minHeight: '280px',
                  maxHeight: '420px',
                  overflowY: 'auto',
                  padding: '0.85rem',
                  borderRadius: '10px',
                  border: '1px solid var(--border-color, #e2e8f0)',
                  background: 'var(--bg-subtle, rgba(15,23,42,0.03))',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.6rem',
                }}
              >
                {messages.length === 0 ? (
                  <p className="text-sm text-muted" style={{ margin: 'auto' }}>
                    Say &quot;Nami&quot;, click the microphone (Whisper STT), or type a Hindi/Hinglish/English message below.
                  </p>
                ) : (
                  messages.map((m, i) => (
                    <div
                      key={i}
                      style={{
                        alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
                        maxWidth: '85%',
                        padding: '0.6rem 0.85rem',
                        borderRadius: '10px',
                        background: m.role === 'user' ? '#0284c7' : '#ffffff',
                        color: m.role === 'user' ? '#ffffff' : '#0f172a',
                        border: m.role === 'user' ? 'none' : '1px solid #cbd5e1',
                        fontSize: '0.9rem',
                      }}
                    >
                      <div>{m.text}</div>
                      <div style={{ fontSize: '0.68rem', opacity: 0.75, marginTop: '0.25rem' }}>
                        {m.time}
                        {m.intent ? ` · intent: ${m.intent}` : ''}
                        {m.status ? ` · status: ${m.status}` : ''}
                      </div>
                    </div>
                  ))
                )}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  sendUtterance(input);
                }}
                style={{ display: 'flex', gap: '0.5rem' }}
              >
                <button
                  type="button"
                  className={`btn ${recording ? 'btn-danger' : 'btn-secondary'}`}
                  onClick={toggleMic}
                  title={recording ? 'Stop recording & send' : 'Record voice (Whisper STT)'}
                >
                  {recording ? <MicOff size={16} /> : <Mic size={16} />}
                </button>
                <input
                  type="text"
                  className="form-input"
                  placeholder="Type Hindi, Hinglish, or English..."
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  disabled={sending}
                  style={{ flex: 1 }}
                />
                <Button type="submit" disabled={sending || !input.trim()}>
                  <Send size={15} /> {sending ? '...' : 'Send'}
                </Button>
              </form>
            </div>
          </div>

          {/* Deterministic Safety Assessment Panel */}
          <div className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">Deterministic Safety Output</h2>
                <p className="card-subtitle">Evaluated by `khidki_rules` — never by the LLM</p>
              </div>
              <ShieldAlert size={18} color="#f59e0b" />
            </div>
            <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {lastAssessment ? (
                <>
                  <div style={{ fontSize: '1.05rem', fontWeight: 700 }}>
                    Status:{' '}
                    <span
                      className={`badge ${
                        lastAssessment.status === 'URGENT_FOLLOWUP' || lastAssessment.status === 'RISK_REPORTED'
                          ? 'badge-danger'
                          : 'badge-info'
                      }`}
                    >
                      {lastAssessment.status}
                    </span>
                  </div>
                  <pre
                    style={{
                      fontSize: '0.76rem',
                      padding: '0.75rem',
                      borderRadius: '8px',
                      background: '#0f172a',
                      color: '#e2e8f0',
                      overflowX: 'auto',
                      maxHeight: '340px',
                    }}
                  >
                    {JSON.stringify(lastAssessment, null, 2)}
                  </pre>
                </>
              ) : (
                <p className="text-sm text-muted">
                  Send a check-in utterance (for example, click <strong>Test Angithi Check-in</strong>) to inspect the live structured extraction and deterministic rule output.
                </p>
              )}
              <div
                style={{
                  fontSize: '0.75rem',
                  padding: '0.65rem 0.8rem',
                  borderRadius: '8px',
                  background: 'rgba(245, 158, 11, 0.12)',
                  color: '#92400e',
                }}
              >
                Self-reported check-in only. Not a CO measurement, medical diagnosis, or safety guarantee.
                Need the legacy HUD, RLHF controls, telephony ring simulator, or sensor panel? Switch to the{' '}
                <strong>Full :8000 Backend Console</strong> tab above.
              </div>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
