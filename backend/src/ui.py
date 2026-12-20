# -*- coding: utf-8 -*-
"""Full-featured Khidki Web App UI: Login, Onboarding, Global Always-On Nami, 30s Timeout & Emergency Call."""

DASHBOARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Khidki — Smart Safety & "Nami" Companion</title>
  <style>
    :root {
      --bg: #0f172a; --panel: #1e293b; --card: #263349; --border: #334155;
      --text: #f8fafc; --muted: #94a3b8; --accent: #38bdf8;
      --urgent: #ef4444; --risk: #f59e0b; --unknown: #a855f7; --unreach: #64748b; --safe: #22c55e;
    }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); padding-bottom: 76px; }
    .banner { background: #1e1b4b; border-bottom: 1px solid #4338ca; padding: 9px 20px; font-size: 13px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
    .banner strong { color: #a5b4fc; }
    .wrap { max-width: 1200px; margin: 0 auto; padding: 18px; }
    .auth-wrap { max-width: 680px; margin: 32px auto; padding: 0 16px; }
    header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 16px; }
    h1 { margin: 0; font-size: 22px; }
    .tabs { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
    .tab { background: var(--panel); border: 1px solid var(--border); color: var(--text); padding: 8px 14px; border-radius: 8px; cursor: pointer; font-weight: 600; }
    .tab.active { background: var(--accent); color: #082f49; border-color: var(--accent); }
    .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-bottom: 18px; }
    .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; border-top: 4px solid var(--accent); }
    .kpi.URGENT_FOLLOWUP { border-top-color: var(--urgent); }
    .kpi.RISK_REPORTED { border-top-color: var(--risk); }
    .kpi.UNKNOWN { border-top-color: var(--unknown); }
    .kpi.UNREACHABLE { border-top-color: var(--unreach); }
    .kpi.NO_HAZARD_REPORTED { border-top-color: var(--safe); }
    .kpi .num { font-size: 28px; font-weight: 700; margin-top: 4px; }
    .kpi .lbl { font-size: 12px; color: var(--muted); letter-spacing: 0.4px; }
    .grid { display: grid; grid-template-columns: 1.2fr 1fr; gap: 16px; }
    .form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    @media (max-width: 900px) { .grid, .form-grid { grid-template-columns: 1fr; } }
    .card { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 16px; }
    .card h2 { margin: 0 0 12px 0; font-size: 16px; display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 8px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }
    .b-URGENT_FOLLOWUP { background: rgba(239,68,68,0.2); color: #fca5a5; }
    .b-RISK_REPORTED { background: rgba(245,158,11,0.2); color: #fcd34d; }
    .b-UNKNOWN { background: rgba(168,85,247,0.2); color: #d8b4fe; }
    .b-UNREACHABLE { background: rgba(100,116,139,0.25); color: #cbd5e1; }
    .b-NO_HAZARD_REPORTED { background: rgba(34,197,94,0.2); color: #86efac; }
    .b-online { background: rgba(34,197,94,0.2); color: #86efac; }
    .b-offline { background: rgba(100,116,139,0.25); color: #cbd5e1; }
    .b-awake { background: rgba(56,189,248,0.22); color: #7dd3fc; }
    .b-warn { background: rgba(245,158,11,0.22); color: #fcd34d; }
    label.fld { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
    input, select, textarea { background: var(--bg); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px; font-size: 13px; width: 100%; }
    input[type="checkbox"] { width: auto; }
    button { background: var(--accent); color: #082f49; border: 0; border-radius: 6px; padding: 8px 12px; font-weight: 600; cursor: pointer; font-size: 13px; }
    button.sec { background: var(--card); color: var(--text); border: 1px solid var(--border); }
    button.danger { background: var(--urgent); color: #fff; }
    button.good { background: var(--safe); color: #052e16; }
    button.warn { background: var(--risk); color: #1f1a10; }
    .row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 10px; }
    .chat { background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 12px; height: 260px; overflow-y: auto; font-size: 13px; }
    .msg { margin-bottom: 10px; padding: 8px 10px; border-radius: 8px; max-width: 92%; }
    .msg.user { background: #1e3a8a; margin-left: auto; }
    .msg.nami { background: #1e293b; border: 1px solid #38bdf8; }
    .msg.call { background: #3b2f1e; border: 1px solid #f59e0b; }
    .msg.emerg { background: #450a0a; border: 1px solid #ef4444; }
    .msg.sys { background: transparent; color: var(--muted); font-size: 12px; text-align: center; max-width: 100%; }
    .phone-box { border: 2px solid #f59e0b; background: #1f1a10; border-radius: 10px; padding: 12px; margin-bottom: 12px; }
    .phone-box.emerg { border-color: #ef4444; background: #2d0f12; }
    .phone-box.ringing { animation: pulse 1.2s infinite; }
    @keyframes pulse { 0%,100% { box-shadow: 0 0 0 0 rgba(245,158,11,0.45); } 50% { box-shadow: 0 0 0 8px rgba(239,68,68,0.1); } }
    .global-nami-bar {
      position: fixed; bottom: 0; left: 0; right: 0; z-index: 50;
      background: rgba(15, 23, 42, 0.96); backdrop-filter: blur(8px);
      border-top: 1px solid #38bdf8; padding: 10px 20px;
      display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
    }
    .global-nami-bar .bubble { flex: 1; min-width: 240px; font-size: 13px; color: #e2e8f0; }
    .cyber-hud {
      position: fixed; bottom: 58px; left: 50%; transform: translateX(-50%); z-index: 60;
      width: min(820px, 94vw);
      background: linear-gradient(135deg, rgba(6, 11, 25, 0.94), rgba(22, 10, 38, 0.92));
      border: 1px solid #00f0ff;
      box-shadow: 0 0 18px rgba(0, 240, 255, 0.28), inset 0 0 14px rgba(255, 42, 133, 0.12);
      border-radius: 12px; padding: 10px 16px; backdrop-filter: blur(10px);
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      transition: opacity 0.25s ease, border-color 0.25s ease;
    }
    .cyber-hud.speaking { border-color: #ff2a85; box-shadow: 0 0 22px rgba(255, 42, 133, 0.35), 0 0 10px rgba(0, 240, 255, 0.25); }
    .cyber-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; font-size: 11px; color: #00f0ff; letter-spacing: 0.9px; margin-bottom: 5px; }
    .cyber-user { font-size: 13px; color: #f472b6; margin-bottom: 4px; text-shadow: 0 0 6px rgba(244, 114, 182, 0.45); }
    .cyber-nami { font-size: 15px; font-weight: 700; color: #e0f2fe; text-shadow: 0 0 8px rgba(0, 240, 255, 0.5); line-height: 1.35; }
    .cyber-eq { display: inline-flex; align-items: flex-end; gap: 2px; height: 12px; }
    .cyber-eq span { width: 3px; height: 4px; background: #00f0ff; border-radius: 2px; animation: eqPulse 0.9s infinite ease-in-out; }
    .cyber-eq span:nth-child(2) { animation-delay: 0.18s; background: #ff2a85; }
    .cyber-eq span:nth-child(3) { animation-delay: 0.36s; }
    @keyframes eqPulse { 0%,100% { height: 4px; opacity: 0.5; } 50% { height: 12px; opacity: 1; } }
    .rl-btn { padding: 2px 7px; font-size: 11px; border-radius: 5px; margin-left: 6px; background: rgba(15,23,42,0.75); color: #cbd5e1; border: 1px solid #475569; cursor: pointer; }
    .rl-btn.liked { border-color: #22c55e; color: #86efac; }
    .rl-btn.taught { border-color: #f43f5e; color: #fda4af; }
    .muted { color: var(--muted); font-size: 12px; }
    .hidden { display: none !important; }
    pre { background: var(--bg); border: 1px solid var(--border); padding: 10px; border-radius: 6px; overflow: auto; font-size: 12px; max-height: 220px; }
  </style>
</head>
<body>
  <div class="banner">
    <div><strong>KHIDKI (Angithi Alert)</strong> — Personal Safety Companion · Deep Learning SwiGLU+Focal AI + RLHF · Global "Nami"</div>
    <div class="muted">Not a CO detector · Calm Neural Voice + Offline Whisper + Cyberpunk Live Captions</div>
  </div>

  <!-- VIEW 1: ACCOUNT LOGIN / SIGN UP -->
  <div id="loginScreen" class="auth-wrap">
    <div class="card">
      <h2>Sign In to Your Khidki Account</h2>
      <p class="muted">Log in or create a new account. On your first sign-in, Nami will ask for your schedule, home residents, location, and emergency contacts.</p>
      <div class="row">
        <div style="flex:1;"><label class="fld">Username</label><input id="loginUser" value="aditya" placeholder="Enter username" /></div>
        <div style="flex:1;"><label class="fld">Password</label><input id="loginPass" type="password" value="khidki123" placeholder="Enter password" /></div>
      </div>
      <div id="loginErr" class="muted" style="color:#fca5a5;margin-bottom:8px;"></div>
      <div class="row">
        <button onclick="doLogin('auto')">Sign In / Create Account</button>
        <button class="sec" onclick="document.getElementById('loginUser').value='user_' + Math.floor(Math.random()*900+100);">Try Fresh First-Time Account</button>
      </div>
    </div>
  </div>

  <!-- VIEW 2: FIRST-TIME ONBOARDING QUESTIONNAIRE -->
  <div id="onboardingScreen" class="auth-wrap hidden">
    <div class="card">
      <h2>Welcome to Khidki! Quick First-Time Setup</h2>
      <p class="muted">Tell us about your home so Nami can greet you by name, check in on time, and alert your emergency contacts if you ever don't answer.</p>
      <div class="form-grid">
        <div><label class="fld">Your Full Name *</label><input id="obName" placeholder="e.g. Aditya" /></div>
        <div><label class="fld">Age *</label><input id="obAge" type="number" min="1" max="120" value="24" /></div>
        <div><label class="fld">Your Mobile Phone No. *</label><input id="obPhone" value="9450094921" placeholder="10-digit mobile no." /></div>
        <div><label class="fld">Morning Check-In (Mandatory) *</label><input id="obMorningTime" type="time" value="08:00" /></div>
        <div><label class="fld">Night Check-In (Mandatory) *</label><input id="obTime" type="time" value="22:00" /></div>
        <div><label class="fld">Extra Daily Check-Ins (3rd, 4th+ optional)</label><input id="obExtraTimes" value="14:00, 18:00" placeholder="HH:MM comma separated" /></div>
        <div style="grid-column:1 / -1;"><label class="fld">Your Location (Address / Area) *</label><input id="obLoc" placeholder="e.g. Ward 12, Gomti Nagar, Lucknow" /></div>
      </div>

      <h3 style="font-size:14px;margin:16px 0 8px;">People Living With You (Count, Names & Contacts)</h3>
      <div class="row">
        <div style="width:160px;"><label class="fld">Total People Living There</label><input id="obCount" type="number" min="1" value="3" /></div>
        <button type="button" class="sec" style="margin-top:16px;" onclick="addResidentRow()">+ Add Person</button>
      </div>
      <div id="residentsList"></div>

      <h3 style="font-size:14px;margin:16px 0 8px;">Neighbors' Contacts (Called if Family Doesn't Answer)</h3>
      <div class="row">
        <button type="button" class="sec" onclick="addNeighborRow()">+ Add Neighbor</button>
      </div>
      <div id="neighborsList"></div>

      <h3 style="font-size:14px;margin:16px 0 8px;">Emergency Contacts (Final Priority Tier) *</h3>
      <div class="row">
        <button type="button" class="sec" onclick="addEmergencyRow()">+ Add Emergency Contact</button>
      </div>
      <div id="emergencyList"></div>

      <div id="obErr" class="muted" style="color:#fca5a5;margin:8px 0;"></div>
      <div class="row" style="margin-top:12px;">
        <button class="good" onclick="submitOnboarding()">Save Profile & Enter Khidki</button>
      </div>
    </div>
  </div>

  <!-- VIEW 3: MAIN AUTHENTICATED WEB APP -->
  <div id="mainApp" class="wrap hidden">
    <header>
      <div>
        <h1>Khidki Companion & Safety Dashboard</h1>
        <div class="muted" id="userHeaderSub">Signed in...</div>
      </div>
      <div class="tabs">
        <button class="tab active" onclick="showTab('dash', this)">1. Dashboard</button>
        <button class="tab" onclick="showTab('voice', this)">2. Nami Voice & Phone</button>
        <button class="tab" onclick="showTab('households', this)">3. Profile & Settings</button>
        <button class="tab" onclick="showTab('rules', this)">4. Rules & Audit</button>
        <button class="sec" onclick="doLogout()">Sign Out</button>
      </div>
    </header>

    <!-- USER PHONE ESCALATION ALERT BANNER (CONFIRM OK TO STOP CALLS) -->
    <div id="userEscAlertBanner" class="phone-box emerg hidden">
      <div style="font-weight:700;color:#fca5a5;margin-bottom:6px;">PHONE ALERT: NAMI IS CALLING OTHER CONTACTS</div>
      <div class="muted" id="userEscAlertText" style="margin-bottom:8px;">You missed check-in calls. If you are okay, confirm to stop all calls.</div>
      <button class="good" style="width:auto;" onclick="confirmImOkay()">Confirm I Am Okay &amp; Stop All Calls</button>
    </div>

    <!-- GLOBAL INCOMING CALL / EMERGENCY ALERT BANNER VISIBLE ON ANY TAB -->
    <div id="ringingBox" class="phone-box hidden">
      <div style="font-weight:700;color:#fcd34d;margin-bottom:6px;" id="ringTitle">INCOMING CALL</div>
      <div class="muted" id="ringPrompt" style="margin-bottom:8px;"></div>
      <div class="row">
        <input id="mobileAnswerInput" style="flex:1;" value="अंगीठी कमरे के अंदर जल रही है, दादी जी को चक्कर आ रहे हैं।" />
        <button class="good" style="width:auto;" onclick="answerRingingCall(false)">Pick Up & Answer</button>
        <button class="danger" style="width:auto;" onclick="answerRingingCall(true)">Decline / Miss Call</button>
      </div>
    </div>

    <!-- TAB 1: DASHBOARD -->
    <section id="tab-dash">
      <div class="kpis">
        <div class="kpi URGENT_FOLLOWUP"><div class="lbl">URGENT FOLLOWUP</div><div class="num" id="k-URGENT_FOLLOWUP">0</div></div>
        <div class="kpi RISK_REPORTED"><div class="lbl">RISK REPORTED</div><div class="num" id="k-RISK_REPORTED">0</div></div>
        <div class="kpi UNKNOWN"><div class="lbl">UNKNOWN</div><div class="num" id="k-UNKNOWN">0</div></div>
        <div class="kpi UNREACHABLE"><div class="lbl">UNREACHABLE</div><div class="num" id="k-UNREACHABLE">0</div></div>
        <div class="kpi NO_HAZARD_REPORTED"><div class="lbl">NO HAZARD REPORTED</div><div class="num" id="k-NO_HAZARD_REPORTED">0</div></div>
      </div>

      <div class="grid">
        <div class="card">
          <h2>Tonight's Households Requiring Follow-Up <button class="sec" onclick="refreshAll()">Refresh</button></h2>
          <table>
            <thead><tr><th>Household</th><th>Phone</th><th>Status</th><th>Rules</th></tr></thead>
            <tbody id="atRiskBody"><tr><td colspan="4" class="muted">No assessments yet tonight.</td></tr></tbody>
          </table>
        </div>

        <div class="card">
          <h2>Escalations Queue & Auto Check-In Demo</h2>
          <p class="muted">Nami auto-triggers at your saved check-in time, waits 30s on the web app, dials your phone up to 3 attempts, and then calls your Emergency Contact.</p>
          <div class="row">
            <button class="warn" onclick="triggerAutoCheckinNow()">Trigger Scheduled Auto Check-In Now (30s Demo)</button>
          </div>
          <table>
            <thead><tr><th>ID</th><th>Household</th><th>Status</th><th>Action</th></tr></thead>
            <tbody id="escBody"><tr><td colspan="4" class="muted">No open escalations.</td></tr></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- TAB 2: NAMI VOICE ASSISTANT & MOBILE TELEPHONY -->
    <section id="tab-voice" class="hidden">
      <div class="grid">
        <div class="card">
          <h2>
            <span>"Nami" Voice Assistant (<span id="masterBadge" class="badge b-offline">Registering...</span>)</span>
            <span id="presencePill" class="badge b-online">Online in Web App</span>
          </h2>
          <div class="row">
            <label class="muted" style="width:auto;">Active Profile:</label>
            <select id="voiceHh" style="flex:1;" onchange="syncPresenceNow()"></select>
            <button id="togglePresenceBtn" class="sec" onclick="togglePresence()">Leave Web App (Go Offline)</button>
          </div>
          <div class="row">
            <button class="warn" onclick="triggerAutoCheckinNow()">Run Auto Check-In (30s Web -> Phone -> Emergency)</button>
            <button id="whisperBtn" class="sec" onclick="toggleWhisperRecord()">Record Clip (Offline Whisper)</button>
            <button class="danger" style="width:auto;" onclick="stopConversationNow()">Stop Chat</button>
          </div>

          <div class="chat" id="namiChat"></div>

          <div class="row" style="margin-top:10px;">
            <input id="namiInput" style="flex:1;" placeholder="Say 'Nami' anywhere in the app or type casually / report heating..." onkeydown="if(event.key==='Enter') sendNamiFromInput()" />
            <button style="width:auto;" onclick="sendNamiFromInput()">Send</button>
          </div>
          <div class="row">
            <span class="muted">Quick tests:</span>
            <button class="sec" onclick="sendNami('Nami')">Say "Nami"</button>
            <button class="sec" onclick="sendNami('Hello Nami, how are you?')">Casual Chat</button>
            <button class="sec" onclick="sendNami('Nami, कमरे में अंगीठी जल रही है, खिड़की बंद है, बच्चे सो रहे हैं।')">Indoor Coal</button>
            <button class="sec" onclick="sendNami('Nami, आज कोई अंगीठी नहीं जलाई, किसी को कोई तकलीफ़ नहीं।')">No Hazard</button>
            <button class="sec" onclick="sendNami('Nami, क्या मैं सो जाऊँ?')">Advice Blocked</button>
          </div>
        </div>

        <div class="card">
          <h2>Phone & Emergency Call Log (<span id="activePhoneLabel">-</span>)</h2>
          <p class="muted">
            <b>Flow:</b> Scheduled Time -> Nami greets on web -> <b>30s no reply</b> -> Outbound call to user (Attempt 1/3, 2/3, 3/3) -> <b>3 missed calls</b> -> Outbound call to <b>Emergency Contact</b>.
          </p>
          <div class="row">
            <button onclick="triggerInteractiveCheckin()">Dial User Mobile Immediately</button>
            <button class="sec" onclick="delegateFamilyCheckin()">Check on Family Member</button>
            <button class="sec" onclick="triggerSmartCheckin(true)">Instant Missed Call -> Escalate</button>
          </div>
          <pre id="callLog" style="max-height:140px;">No calls logged yet.</pre>

          <h2 style="margin-top:12px;">
            <span>Nami RLHF Brain & Memory</span>
            <button class="sec" onclick="runRlPolicyUpdate()">Run RL Policy Update</button>
          </h2>
          <div id="rlStatsLine" class="muted" style="margin-bottom:6px;">Loading RLHF policy stats...</div>
          <pre id="rlLessonsLog" style="max-height:130px;">No mistakes taught yet. Use "👎 Teach" on any Nami reply to train her!</pre>
        </div>
      </div>
    </section>

    <!-- TAB 3: PROFILE, SETTINGS & HOUSEHOLDS -->
    <section id="tab-households" class="hidden">
      <div class="grid">
        <div class="card">
          <h2>Nami Voice & Mic Settings</h2>
          <div class="row" style="margin-bottom:12px;">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
              <input type="checkbox" id="settingAlwaysOnMic" checked onchange="setAlwaysOnMic(this.checked)" />
              <span><b>Always-On "Nami" Microphone</b> (On by default — turn off here to mute passive listening)</span>
            </label>
          </div>
          <div class="row" style="margin-bottom:14px;">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
              <input type="checkbox" id="settingVoiceOutput" checked onchange="setVoiceOutput(this.checked)" />
              <span><b>Calm Neural Voice Output</b> (Nami speaks responses aloud)</span>
            </label>
          </div>
          <div class="row" style="margin-bottom:14px;">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
              <input type="checkbox" id="settingCyberCaptions" checked onchange="setCyberCaptions(this.checked)" />
              <span><b>Cyberpunk Live Captions HUD</b> (Floating live captions across all tabs)</span>
            </label>
          </div>
          <h2>My Account Profile & Contacts <button class="sec" onclick="openEditOnboarding()">Edit Setup</button></h2>
          <pre id="myProfileOut">Loading profile...</pre>
        </div>
        <div class="card">
          <h2>All Registered Households</h2>
          <table>
            <thead><tr><th>ID</th><th>Name</th><th>Phone</th><th>Latest</th><th>Web Presence</th></tr></thead>
            <tbody id="hhBody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- TAB 4: RULES & AUDIT -->
    <section id="tab-rules" class="hidden">
      <div class="grid">
        <div class="card">
          <h2>Deterministic Safety Rules Registry</h2>
          <pre id="rulesOut">Loading rules...</pre>
        </div>
        <div class="card">
          <h2>Weather Alert & Audit Trail</h2>
          <div class="row">
            <input id="wxSeverity" value="COLD_WAVE" style="width:130px;" />
            <input id="wxRegions" value="DELHI,LUCKNOW" style="flex:1;" />
            <button style="width:auto;" onclick="postWeather()">Post Alert</button>
          </div>
          <pre id="auditOut">Loading audit log...</pre>
        </div>
      </div>
    </section>
  </div>

  <!-- CYBERPUNK FLOATING LIVE CAPTIONS HUD (VISIBLE ACROSS ALL TABS WHILE ON APP!) -->
  <div id="cyberCaptionsHud" class="cyber-hud hidden">
    <div class="cyber-top">
      <span>
        <span class="cyber-eq"><span></span><span></span><span></span></span>
        &nbsp;[NAMI // LIVE_LINK 24x7]
      </span>
      <span>
        <span id="cyberFeedbackControls" class="hidden">
          <button class="rl-btn" onclick="rateLastCaption(1)">👍 Good</button>
          <button class="rl-btn" onclick="teachLastCaption()">👎 Teach Nami</button>
        </span>
        <button class="rl-btn" style="border-color:#ff2a85;color:#ff89bd;" onclick="stopConversationNow()">⏹ Stop Chat</button>
      </span>
    </div>
    <div class="cyber-user" id="cyberUserLine">LISTENING // Waiting for "Nami"...</div>
    <div class="cyber-nami" id="cyberNamiLine">Say "Nami" anywhere in the app to converse casually, navigate tabs, or check in.</div>
  </div>

  <!-- GLOBAL FLOATING ALWAYS-ON NAMI BAR (MIC ON BY DEFAULT; MANAGE IN SETTINGS) -->
  <audio id="namiPlayer" playsinline preload="auto" style="display:none;"></audio>
  <div id="globalNamiBar" class="global-nami-bar hidden">
    <select id="micLang" style="width:auto;" onchange="restartMicIfActive()">
      <option value="en-IN">Mic: English + Hindi (en-IN — best "Nami" wake)</option>
      <option value="hi-IN">Mic: Hindi (hi-IN)</option>
    </select>
    <span id="awakePill" class="badge b-online">Mic ON · Say "Nami"</span>
    <span id="autoCheckinPill" class="badge b-warn hidden">Auto Check-in: 30s left</span>
    <span id="audioUnlockBadge" class="badge b-warn hidden" style="cursor:pointer;" onclick="unlockAudioPlayback(true)">Click to Enable Voice Audio</span>
    <div class="bubble" id="globalNamiBubble">Say <b>"Nami"</b> from anywhere in the app to talk casually or run check-ins.</div>
    <button id="stopChatBtn" class="danger" style="width:auto;padding:5px 10px;" onclick="stopConversationNow()">Stop Chat</button>
  </div>

  <script>
    const H = { 'Content-Type': 'application/json', 'X-Khidki-Role': 'ward_admin', 'X-Khidki-User': 'web-user' };
    let currentAccount = null;
    let isOnline = true;
    let namiAwake = false;
    let recognition = null;
    let alwaysOnMicEnabled = localStorage.getItem('khidki_always_on_mic') !== 'false';
    let voiceOutputEnabled = localStorage.getItem('khidki_voice_output') !== 'false';
    let cyberCaptionsEnabled = localStorage.getItem('khidki_cyber_captions') !== 'false';
    let lastCaptionTurn = null;
    let chatHydratedForHh = null;
    let audioUnlocked = false;
    let sharedAudioCtx = null;
    let micActive = false;
    let isSpeaking = false;
    let activeRingingCallId = null;
    let hhCache = [];
    let silenceSecondsLeft = 0;
    let silenceTicker = null;
    let autoCheckinSecLeft = 0;
    let autoCheckinTicker = null;
    let pendingAutoCheckinId = null;
    let currentAudio = null;
    let ttsRequestSeq = 0;
    let whisperRecorder = null;
    let whisperChunks = [];
    let isRecordingWhisper = false;

    const WAKE_RE = /(?:nami|naami|namee|namy|nomi|nahmi|navmi|nammi|नामी|नमी|नामि|नमि|नेमी|नामे|नाम\s*ही|ना\s*में|ना\s*मी|नया\s*मी)/i;

    async function api(path, method='GET', body=null) {
      try {
        const hdrs = { ...H };
        if (currentAccount && currentAccount.username) hdrs['x-khidki-user'] = currentAccount.username;
        const opts = { method, headers: hdrs };
        if (body !== null) opts.body = JSON.stringify(body);
        const r = await fetch(path, opts);
        return await r.json();
      } catch (err) {
        return { _network_error: true };
      }
    }

    // ---- LOGIN & FIRST-TIME ONBOARDING ----
    function addResidentRow(name='', phone='', rel='family') {
      const box = document.getElementById('residentsList');
      const div = document.createElement('div');
      div.className = 'row res-row';
      div.innerHTML = `
        <input style="flex:1.2;" class="r-name" value="${name}" placeholder="Resident Name" />
        <input style="flex:1;" class="r-phone" value="${phone}" placeholder="Phone No." />
        <input style="flex:0.8;" class="r-rel" value="${rel}" placeholder="Relation" />
        <button type="button" class="danger" style="width:auto;" onclick="this.parentElement.remove()">x</button>`;
      box.appendChild(div);
    }

    function addNeighborRow(name='', phone='') {
      const box = document.getElementById('neighborsList');
      const div = document.createElement('div');
      div.className = 'row nb-row';
      div.innerHTML = `
        <input style="flex:1.2;" class="n-name" value="${name}" placeholder="Neighbor Name" />
        <input style="flex:1;" class="n-phone" value="${phone}" placeholder="Neighbor Phone No." />
        <button type="button" class="danger" style="width:auto;" onclick="this.parentElement.remove()">x</button>`;
      box.appendChild(div);
    }

    function addEmergencyRow(name='', phone='', rel='emergency') {
      const box = document.getElementById('emergencyList');
      const div = document.createElement('div');
      div.className = 'row emg-row';
      div.innerHTML = `
        <input style="flex:1.2;" class="e-name" value="${name}" placeholder="Emergency Contact Name *" />
        <input style="flex:1;" class="e-phone" value="${phone}" placeholder="Emergency Phone *" />
        <input style="flex:0.8;" class="e-rel" value="${rel}" placeholder="Relation" />
        <button type="button" class="danger" style="width:auto;" onclick="this.parentElement.remove()">x</button>`;
      box.appendChild(div);
    }

    function populateOnboardingDefaults(acc) {
      document.getElementById('obName').value = acc?.full_name || '';
      document.getElementById('obAge').value = acc?.age || '24';
      document.getElementById('obPhone').value = acc?.phone_masked ? '9450094921' : '9450094921';
      document.getElementById('obMorningTime').value = acc?.morning_checkin_time || '08:00';
      document.getElementById('obTime').value = acc?.checkin_time_local || '22:00';
      document.getElementById('obExtraTimes').value = (acc?.extra_checkin_times || ['14:00', '18:00']).join(', ');
      document.getElementById('obLoc').value = acc?.location || 'Ward 12, Lucknow';
      document.getElementById('obCount').value = acc?.household_members_count || 3;
      document.getElementById('residentsList').innerHTML = '';
      if (acc?.household_members?.length) {
        acc.household_members.forEach(m => addResidentRow(m.name, m.phone_masked || '', m.relation || 'family'));
      } else {
        addResidentRow('Mother', '9811100011', 'mother');
        addResidentRow('Grandmother', '9811100012', 'grandmother');
      }
      document.getElementById('neighborsList').innerHTML = '';
      if (acc?.neighbor_contacts?.length) {
        acc.neighbor_contacts.forEach(nb => addNeighborRow(nb.name, nb.phone_masked || '9811223344'));
      } else {
        addNeighborRow('Sharma Ji (Neighbor)', '9811223344');
      }
      document.getElementById('emergencyList').innerHTML = '';
      if (acc?.emergency_contacts?.length) {
        acc.emergency_contacts.forEach(e => addEmergencyRow(e.name, e.phone_masked || '9876543210', e.relation || 'emergency'));
      } else {
        addEmergencyRow('Rohan (Brother)', '9876543210', 'brother');
      }
    }

    async function doLogin(mode='auto') {
      unlockAudioPlayback(false);
      const u = document.getElementById('loginUser').value.trim();
      const p = document.getElementById('loginPass').value;
      const res = await api('/api/v1/auth/login', 'POST', { username: u, password: p, mode });
      if (res.error) {
        document.getElementById('loginErr').textContent = res.error.message || 'Login failed.';
        return;
      }
      document.getElementById('loginErr').textContent = '';
      currentAccount = res.account;
      localStorage.setItem('khidki_username', currentAccount.username);
      enterPostAuth(res.requires_onboarding);
    }

    function enterPostAuth(requiresOnboarding) {
      document.getElementById('loginScreen').classList.add('hidden');
      if (requiresOnboarding) {
        populateOnboardingDefaults(currentAccount);
        document.getElementById('onboardingScreen').classList.remove('hidden');
        document.getElementById('mainApp').classList.add('hidden');
        document.getElementById('globalNamiBar').classList.add('hidden');
      } else {
        document.getElementById('onboardingScreen').classList.add('hidden');
        document.getElementById('mainApp').classList.remove('hidden');
        document.getElementById('globalNamiBar').classList.remove('hidden');
        if (cyberCaptionsEnabled) document.getElementById('cyberCaptionsHud').classList.remove('hidden');
        syncSettingsUI();
        updateHeaderProfileUI();
        if (alwaysOnMicEnabled && !micActive) {
          micActive = true;
          startRecognitionLoop();
        }
        refreshAll().then(() => {
          const sel = document.getElementById('voiceHh');
          if (currentAccount?.household_id) sel.value = currentAccount.household_id;
          syncPresenceNow();
          loadChatHistory();
        });
      }
    }

    async function submitOnboarding() {
      unlockAudioPlayback(false);
      const members = Array.from(document.querySelectorAll('.res-row')).map(r => ({
        name: r.querySelector('.r-name').value.trim(),
        phone: r.querySelector('.r-phone').value.trim(),
        relation: r.querySelector('.r-rel').value.trim(),
      })).filter(m => m.name);

      const neighbors = Array.from(document.querySelectorAll('.nb-row')).map(r => ({
        name: r.querySelector('.n-name').value.trim(),
        phone: r.querySelector('.n-phone').value.trim(),
      })).filter(nb => nb.name && nb.phone);

      const extraTimes = (document.getElementById('obExtraTimes').value || '')
        .split(',').map(s => s.trim()).filter(Boolean);

      const emerg = Array.from(document.querySelectorAll('.emg-row')).map(r => ({
        name: r.querySelector('.e-name').value.trim(),
        phone: r.querySelector('.e-phone').value.trim(),
        relation: r.querySelector('.e-rel').value.trim(),
      })).filter(e => e.name && e.phone);

      const res = await api('/api/v1/onboarding', 'POST', {
        username: currentAccount.username,
        full_name: document.getElementById('obName').value.trim(),
        age: parseInt(document.getElementById('obAge').value, 10),
        phone: document.getElementById('obPhone').value.trim(),
        morning_checkin_time: document.getElementById('obMorningTime').value.trim(),
        checkin_time_local: document.getElementById('obTime').value.trim(),
        extra_checkin_times: extraTimes,
        location: document.getElementById('obLoc').value.trim(),
        household_members_count: parseInt(document.getElementById('obCount').value, 10) || 1,
        household_members: members,
        neighbor_contacts: neighbors,
        emergency_contacts: emerg,
      });
      if (res.error) {
        document.getElementById('obErr').textContent = res.error.message || 'Please fill all required fields.';
        return;
      }
      document.getElementById('obErr').textContent = '';
      currentAccount = res.account;
      enterPostAuth(false);
    }

    function openEditOnboarding() {
      enterPostAuth(true);
    }

    function doLogout() {
      stopSpeakingNow();
      micActive = false;
      chatHydratedForHh = null;
      if (recognition) { try { recognition.onend = null; recognition.stop(); } catch (_) {} }
      if (autoCheckinTicker) clearInterval(autoCheckinTicker);
      localStorage.removeItem('khidki_username');
      currentAccount = null;
      document.getElementById('mainApp').classList.add('hidden');
      document.getElementById('onboardingScreen').classList.add('hidden');
      document.getElementById('globalNamiBar').classList.add('hidden');
      document.getElementById('cyberCaptionsHud').classList.add('hidden');
      document.getElementById('loginScreen').classList.remove('hidden');
    }

    function syncSettingsUI() {
      const mEl = document.getElementById('settingAlwaysOnMic');
      const vEl = document.getElementById('settingVoiceOutput');
      const cEl = document.getElementById('settingCyberCaptions');
      if (mEl) mEl.checked = alwaysOnMicEnabled;
      if (vEl) vEl.checked = voiceOutputEnabled;
      if (cEl) cEl.checked = cyberCaptionsEnabled;
      updateAwakeUI();
    }

    function setCyberCaptions(enabled) {
      cyberCaptionsEnabled = !!enabled;
      localStorage.setItem('khidki_cyber_captions', cyberCaptionsEnabled ? 'true' : 'false');
      const hud = document.getElementById('cyberCaptionsHud');
      if (hud) hud.classList.toggle('hidden', !cyberCaptionsEnabled);
    }

    function setAlwaysOnMic(enabled) {
      alwaysOnMicEnabled = !!enabled;
      localStorage.setItem('khidki_always_on_mic', alwaysOnMicEnabled ? 'true' : 'false');
      if (alwaysOnMicEnabled) {
        micActive = true;
        startRecognitionLoop();
      } else {
        stopSpeakingNow();
        micActive = false;
        if (recognition) { try { recognition.onend = null; recognition.stop(); } catch (_) {} }
        updateAwakeUI();
      }
    }

    function setVoiceOutput(enabled) {
      voiceOutputEnabled = !!enabled;
      localStorage.setItem('khidki_voice_output', voiceOutputEnabled ? 'true' : 'false');
      if (!voiceOutputEnabled) stopSpeakingNow();
    }

    function updateHeaderProfileUI() {
      if (!currentAccount) return;
      document.getElementById('userHeaderSub').textContent =
        `Master: ${currentAccount.full_name || currentAccount.username} · Auto Check-In: ${currentAccount.checkin_time_local} · Location: ${currentAccount.location}`;
      document.getElementById('masterBadge').textContent = currentAccount.master_registered ? 'Master Registered' : 'First Visit Pending';
      document.getElementById('masterBadge').className = 'badge ' + (currentAccount.master_registered ? 'b-online' : 'b-warn');
      document.getElementById('myProfileOut').textContent = JSON.stringify(currentAccount, null, 2);
    }

    // ---- TABS & FIRST-TIME MASTER REGISTRATION ----
    async function showTab(id, btn) {
      document.querySelectorAll('section[id^="tab-"]').forEach(s => s.classList.add('hidden'));
      document.getElementById('tab-' + id).classList.remove('hidden');
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      if (btn) btn.classList.add('active');

      if (id === 'voice' && currentAccount) {
        const fv = await api('/api/v1/nami/first-visit', 'POST', {
          username: currentAccount.username,
          household_id: currentAccount.household_id,
        });
        if (fv && fv.first_time_voice_visit && fv.greeting) {
          currentAccount.master_registered = true;
          updateHeaderProfileUI();
          playWakeChime();
          setGlobalBubble(fv.greeting);
          appendChat('nami', 'Nami (Master Registration)', fv.greeting);
          speakHindi(fv.greeting);
        }
      }
    }

    function setGlobalBubble(txt) {
      document.getElementById('globalNamiBubble').innerHTML = '<b>Nami:</b> ' + txt;
    }

    // ---- TIMERS: 20s CONVERSATION IDLE & 30s SCHEDULED AUTO CHECK-IN ----
    function updateAwakeUI() {
      const p = document.getElementById('awakePill');
      if (!p) return;
      if (namiAwake) {
        p.textContent = `Chat Active (${silenceSecondsLeft}s)`;
        p.className = 'badge b-awake';
      } else if (!alwaysOnMicEnabled) {
        p.textContent = 'Mic OFF (Settings)';
        p.className = 'badge b-offline';
      } else {
        p.textContent = micActive ? 'Mic ON · Say "Nami"' : 'Starting Mic...';
        p.className = 'badge ' + (micActive ? 'b-online' : 'b-offline');
      }
    }

    function resetSilenceTimer() {
      if (silenceTicker) clearInterval(silenceTicker);
      // Do not close chat at 20s while waiting up to 30s for scheduled auto check-in reply
      if (!namiAwake || pendingAutoCheckinId !== null) {
        silenceSecondsLeft = 0;
        updateAwakeUI();
        return;
      }
      silenceSecondsLeft = 20;
      updateAwakeUI();
      silenceTicker = setInterval(async () => {
        if (!namiAwake) { clearInterval(silenceTicker); return; }
        if (isSpeaking) return;
        silenceSecondsLeft -= 1;
        updateAwakeUI();
        if (silenceSecondsLeft <= 0) {
          clearInterval(silenceTicker);
          namiAwake = false;
          updateAwakeUI();
          const hid = activeHouseholdId();
          await api('/api/v1/nami/end', 'POST', { household_id: hid, reason: 'timeout_20s' });
          appendChat('sys', '', 'Chat paused after 20s silence. Say "Nami" anytime.');
        }
      }, 1000);
    }

    function cancelAutoCheckinCountdown() {
      if (autoCheckinTicker) clearInterval(autoCheckinTicker);
      autoCheckinTicker = null;
      autoCheckinSecLeft = 0;
      pendingAutoCheckinId = null;
      document.getElementById('autoCheckinPill').classList.add('hidden');
    }

    function startAutoCheckinCountdown(checkinId, sec=30) {
      cancelAutoCheckinCountdown();
      pendingAutoCheckinId = checkinId;
      autoCheckinSecLeft = sec;
      const pill = document.getElementById('autoCheckinPill');
      pill.classList.remove('hidden');
      pill.textContent = `Auto Check-in waiting reply: ${autoCheckinSecLeft}s`;
      autoCheckinTicker = setInterval(async () => {
        if (isSpeaking) return;
        autoCheckinSecLeft -= 1;
        pill.textContent = `Auto Check-in waiting reply: ${autoCheckinSecLeft}s`;
        if (autoCheckinSecLeft <= 0) {
          const cid = pendingAutoCheckinId;
          cancelAutoCheckinCountdown();
          const hid = activeHouseholdId();
          setGlobalBubble('No reply in 30s — dialing your mobile phone now...');
          appendChat('call', '30s Web Timeout', 'No reply within 30s. Calling user mobile phone (Attempt 1/3)...');
          const esc = await api('/api/v1/checkin-flow/web-timeout', 'POST', {
            household_id: hid, checkin_id: cid, max_attempts: 3
          });
          if (esc && esc.call) {
            speakHindi(esc.call.prompt_hindi);
          }
          refreshAll();
        }
      }, 1000);
    }

    async function triggerAutoCheckinNow() {
      const hid = activeHouseholdId();
      const res = await api('/api/v1/checkin-flow/auto-trigger', 'POST', { household_id: hid, force: true, max_attempts: 3 });
      if (res && res.triggered) {
        playWakeChime();
        namiAwake = true;
        resetSilenceTimer();
        startAutoCheckinCountdown(res.checkin_id, res.web_timeout_sec || 30);
        setGlobalBubble(res.prompt);
        appendChat('nami', 'Nami (Scheduled Check-In)', res.prompt);
        speakHindi(res.prompt);
      }
    }

    // ---- VOICE OUTPUT (UNLOCKED HTML AUDIO PLAYER + CALM NEURAL VOICE + CHIME + BARGE-IN) ----
    const SILENT_WAV_DATA = 'data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA';

    function unlockAudioPlayback(fromExplicitClick=false) {
      if (isSpeaking) return;
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (AC) {
          if (!sharedAudioCtx) sharedAudioCtx = new AC();
          if (sharedAudioCtx.state === 'suspended') sharedAudioCtx.resume().catch(() => {});
        }
        const player = document.getElementById('namiPlayer');
        if (player && !audioUnlocked) {
          player.onended = null;
          player.onerror = null;
          player.src = SILENT_WAV_DATA;
          player.play().then(() => {
            audioUnlocked = true;
            document.getElementById('audioUnlockBadge')?.classList.add('hidden');
          }).catch(() => {});
        }
        if (fromExplicitClick && 'speechSynthesis' in window) {
          const u = new SpeechSynthesisUtterance('');
          u.volume = 0;
          window.speechSynthesis.speak(u);
        }
      } catch (_) {}
    }

    document.addEventListener('pointerdown', () => unlockAudioPlayback(false), { passive: true });

    function playWakeChime() {
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        const ctx = sharedAudioCtx || new AC();
        if (ctx.state === 'suspended') ctx.resume().catch(() => {});
        const now = ctx.currentTime;
        [523.25, 659.25].forEach((freq, i) => {
          const osc = ctx.createOscillator();
          const gain = ctx.createGain();
          osc.type = 'sine';
          osc.frequency.setValueAtTime(freq, now + i * 0.09);
          gain.gain.setValueAtTime(0.001, now + i * 0.09);
          gain.gain.exponentialRampToValueAtTime(0.08, now + i * 0.09 + 0.02);
          gain.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.09 + 0.22);
          osc.connect(gain);
          gain.connect(ctx.destination);
          osc.start(now + i * 0.09);
          osc.stop(now + i * 0.09 + 0.24);
        });
      } catch (_) {}
    }

    function stopSpeakingNow() {
      ttsRequestSeq += 1;
      isSpeaking = false;
      const player = document.getElementById('namiPlayer');
      if (player) {
        try { player.pause(); player.currentTime = 0; } catch (_) {}
      }
      if (currentAudio) {
        try { currentAudio.pause(); currentAudio.currentTime = 0; } catch (_) {}
        currentAudio = null;
      }
      if ('speechSynthesis' in window) {
        try { window.speechSynthesis.cancel(); } catch (_) {}
      }
    }

    function _finishSpeechResume() {
      isSpeaking = false;
      if (namiAwake) resetSilenceTimer();
      if (micActive && alwaysOnMicEnabled && recognition) { setTimeout(() => { try { recognition.start(); } catch (_) {} }, 60); }
    }

    async function stopConversationNow() {
      stopSpeakingNow();
      cancelAutoCheckinCountdown();
      if (silenceTicker) { clearInterval(silenceTicker); silenceTicker = null; }
      namiAwake = false;
      silenceSecondsLeft = 0;
      updateAwakeUI();
      const hid = activeHouseholdId();
      await api('/api/v1/nami/end', 'POST', { household_id: hid, reason: 'user_stopped' });
      const msg = 'Conversation stopped manually. Say "Nami" anytime.';
      setGlobalBubble(msg);
      updateCyberCaption({ namiText: msg, speaking: false });
      appendChat('sys', '', msg);
    }

    function _speakBrowserFallback(text, mySeq) {
      if (!('speechSynthesis' in window) || mySeq !== ttsRequestSeq) {
        _finishSpeechResume();
        return;
      }
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      const hasHi = /[\u0900-\u097F]/.test(text);
      u.lang = hasHi ? 'hi-IN' : 'en-IN';
      u.rate = 0.94;
      u.pitch = 1.0;
      u.onstart = () => {
        isSpeaking = true;
        if (micActive && recognition) { try { recognition.stop(); } catch (_) {} }
      };
      u.onend = () => _finishSpeechResume();
      u.onerror = () => _finishSpeechResume();
      try {
        window.speechSynthesis.speak(u);
      } catch (_) {
        _finishSpeechResume();
      }
    }

    async function speakHindi(text, replyLang='auto') {
      if (!text || typeof text !== 'string' || !voiceOutputEnabled) return;
      stopSpeakingNow();
      const mySeq = ttsRequestSeq;
      isSpeaking = true;
      if (micActive && recognition) { try { recognition.stop(); } catch (_) {} }

      const voicePref = replyLang === 'hi-IN' ? 'hi-IN-SwaraNeural' : (replyLang === 'en-IN' ? 'en-IN-NeerjaExpressiveNeural' : 'auto');
      const res = await api('/api/v1/nami/speak', 'POST', {
        text, voice: voicePref, rate: '-5%', pitch: '-1Hz'
      });
      if (mySeq !== ttsRequestSeq) return;

      const player = document.getElementById('namiPlayer');
      if (res && res.ok && res.audio_base64 && player) {
        const mime = res.mime || 'audio/mpeg';
        player.src = 'data:' + mime + ';base64,' + res.audio_base64;
        currentAudio = player;
        player.onended = () => { if (currentAudio === player) currentAudio = null; _finishSpeechResume(); };
        player.onerror = () => { if (currentAudio === player) currentAudio = null; _speakBrowserFallback(text, mySeq); };
        try {
          await player.play();
          audioUnlocked = true;
          document.getElementById('audioUnlockBadge')?.classList.add('hidden');
          return;
        } catch (err) {
          currentAudio = null;
          if (err && err.name === 'NotAllowedError') {
            document.getElementById('audioUnlockBadge')?.classList.remove('hidden');
          }
        }
      }
      _speakBrowserFallback(text, mySeq);
    }

    function updateCyberCaption({ userText=null, namiText=null, interim=false, speaking=false, turnMeta=null }) {
      const hud = document.getElementById('cyberCaptionsHud');
      if (!hud || !cyberCaptionsEnabled) return;
      hud.classList.remove('hidden');
      hud.classList.toggle('speaking', !!speaking);
      if (userText !== null) {
        const prefix = interim ? 'RX_STREAM // ' : 'USER >> ';
        document.getElementById('cyberUserLine').textContent = prefix + userText;
      }
      if (namiText !== null) {
        document.getElementById('cyberNamiLine').textContent = 'NAMI >> ' + namiText;
      }
      if (turnMeta && turnMeta.msg_id) {
        lastCaptionTurn = turnMeta;
        document.getElementById('cyberFeedbackControls').classList.remove('hidden');
      }
    }

    function appendChat(cls, who, text, meta=null) {
      const box = document.getElementById('namiChat');
      const d = document.createElement('div');
      d.className = 'msg ' + cls;
      let html = who ? ('<b>' + who + ':</b> ' + text) : text;
      if (cls === 'nami' && meta && meta.msg_id) {
        const likedCls = meta.feedback_reward === 1 ? ' liked' : '';
        const taughtCls = meta.feedback_reward === -1 ? ' taught' : '';
        const safeU = encodeURIComponent(meta.user_utterance || '');
        const safeN = encodeURIComponent(meta.nami_reply || '');
        html += `<div style="margin-top:4px;">` +
          `<button class="rl-btn${likedCls}" onclick="submitRlFeedback('${meta.msg_id}', 1, decodeURIComponent('${safeU}'), decodeURIComponent('${safeN}'), this)">👍 Good</button>` +
          `<button class="rl-btn${taughtCls}" onclick="promptTeachNami('${meta.msg_id}', decodeURIComponent('${safeU}'), decodeURIComponent('${safeN}'), this)">👎 Teach Nami</button>` +
          `</div>`;
      }
      d.innerHTML = html;
      box.appendChild(d);
      box.scrollTop = box.scrollHeight;
    }

    async function loadChatHistory() {
      const hid = activeHouseholdId();
      if (!hid || chatHydratedForHh === hid) return;
      const h = await api('/api/v1/nami/history?household_id=' + encodeURIComponent(hid));
      if (!h || !Array.isArray(h.items)) return;
      chatHydratedForHh = hid;
      const box = document.getElementById('namiChat');
      if (h.items.length > 0 && box.children.length === 0) {
        h.items.forEach(it => {
          appendChat('user', currentAccount?.full_name || hid, it.user_utterance);
          const badge = it.assessment_status ? ` <span class="badge b-${it.assessment_status}">${it.assessment_status}</span>` : '';
          const rlTag = it.feedback_reward === -1 && it.corrected_reply ? ` <span class="badge b-warn">Taught: ${it.corrected_reply}</span>` : '';
          appendChat('nami', 'Nami', it.nami_reply + badge + rlTag, it);
        });
        const last = h.items[h.items.length - 1];
        updateCyberCaption({ userText: last.user_utterance, namiText: last.nami_reply, turnMeta: last });
      }
      renderRlStats(h.rl_stats, h.lessons);
    }

    function renderRlStats(stats, lessons) {
      if (!stats) return;
      const line = document.getElementById('rlStatsLine');
      if (line) {
        line.textContent = `Policy v${stats.policy_version || 1} | Positive: ${stats.positive_rewards || 0} | Corrections Taught: ${stats.lessons_learned || 0} | Net Reward: ${stats.cumulative_reward || 0}`;
      }
      const log = document.getElementById('rlLessonsLog');
      if (log && Array.isArray(lessons) && lessons.length) {
        log.textContent = JSON.stringify(lessons, null, 2);
      }
    }

    async function submitRlFeedback(msgId, reward, userUtterance, namiReply, btnEl=null, correctedReply='') {
      const hid = activeHouseholdId();
      const res = await api('/api/v1/nami/feedback', 'POST', {
        household_id: hid,
        msg_id: msgId,
        reward,
        user_utterance: userUtterance,
        nami_reply: namiReply,
        corrected_reply: correctedReply,
      });
      if (res && res.ok) {
        if (btnEl) btnEl.classList.add(reward === 1 ? 'liked' : 'taught');
        const h = await api('/api/v1/nami/history?household_id=' + encodeURIComponent(hid));
        if (h) renderRlStats(h.rl_stats, h.lessons);
      }
    }

    async function promptTeachNami(msgId, userUtterance, namiReply, btnEl=null) {
      const correction = window.prompt(
        `Teach Nami what she should say next time for:\n"${userUtterance}"\n\nInstead of:\n"${namiReply}"`,
        ''
      );
      if (correction === null || !correction.trim()) return;
      await submitRlFeedback(msgId, -1, userUtterance, namiReply, btnEl, correction.trim());
      appendChat('sys', '', `RLHF learned for "${userUtterance}" -> "${correction.trim()}"`);
    }

    function rateLastCaption(r) {
      if (!lastCaptionTurn) return;
      submitRlFeedback(lastCaptionTurn.msg_id, r, lastCaptionTurn.user_utterance, lastCaptionTurn.nami_reply);
      updateCyberCaption({ namiText: 'Thank you! Positive reward reinforced in RLHF memory.' });
    }

    function teachLastCaption() {
      if (!lastCaptionTurn) return;
      promptTeachNami(lastCaptionTurn.msg_id, lastCaptionTurn.user_utterance, lastCaptionTurn.nami_reply);
    }

    async function runRlPolicyUpdate() {
      const hid = activeHouseholdId();
      const res = await api('/api/v1/nami/rl-train', 'POST', { household_id: hid });
      const h = await api('/api/v1/nami/history?household_id=' + encodeURIComponent(hid));
      if (h) renderRlStats(h.rl_stats, h.lessons);
      if (res && res.policy_version) {
        setGlobalBubble(`RLHF Policy updated to v${res.policy_version} (${res.lessons_learned} lessons active).`);
      }
    }

    function activeHouseholdId() {
      const sel = document.getElementById('voiceHh');
      if (sel && sel.value) return sel.value;
      return currentAccount?.household_id || 'USER-9450094921';
    }

    async function sendNami(text) {
      stopSpeakingNow();
      cancelAutoCheckinCountdown();
      const hid = activeHouseholdId();
      appendChat('user', currentAccount?.full_name || hid, text);
      updateCyberCaption({ userText: text, namiText: 'THINKING // Processing...', interim: false, speaking: false });
      setGlobalBubble('Thinking...');
      const res = await api('/api/v1/nami/converse', 'POST', { household_id: hid, utterance: text });

      const reply = (res && typeof res.reply_hindi === 'string' && res.reply_hindi.trim())
        ? res.reply_hindi.trim()
        : `Hello ${currentAccount?.full_name || 'there'}, how can I help you?`;

      if (res && res.woke_up) playWakeChime();
      if (res && res.new_checkin_time && currentAccount) {
        currentAccount.checkin_time_local = res.new_checkin_time;
        updateHeaderProfileUI();
      }
      if (res && res.rl_stats) renderRlStats(res.rl_stats, null);
      namiAwake = (res && typeof res.conversation_open === 'boolean') ? res.conversation_open : true;
      resetSilenceTimer();
      const statusBadge = res?.assessment ? ` <span class="badge b-${res.assessment.status}">${res.assessment.status}</span>` : '';
      const rlBadge = res?.rlhf_applied ? ` <span class="badge b-awake">RLHF Learned</span>` : '';
      setGlobalBubble(reply + statusBadge + rlBadge);
      const turnMeta = { msg_id: res?.msg_id, user_utterance: text, nami_reply: reply, feedback_reward: null };
      appendChat('nami', 'Nami', reply + statusBadge + rlBadge, turnMeta);
      updateCyberCaption({ userText: text, namiText: reply, speaking: !res?.ui_action?.stop_speaking, turnMeta });

      if (res?.ui_action?.tab) {
        const btn = document.querySelector(`.tab[onclick*="'${res.ui_action.tab}'"]`);
        showTab(res.ui_action.tab, btn);
      }
      if (res?.ui_action?.trigger_auto_checkin) setTimeout(triggerAutoCheckinNow, 250);
      if (res?.ui_action?.trigger_phone_call) setTimeout(triggerInteractiveCheckin, 250);
      if (!res?.ui_action?.stop_speaking) speakHindi(reply, res?.reply_lang || 'auto');
      refreshAll();
    }

    function sendNamiFromInput() {
      const inp = document.getElementById('namiInput');
      if (!inp.value.trim()) return;
      const t = inp.value;
      inp.value = '';
      sendNami(t);
    }

    // ---- GLOBAL ALWAYS-ON RECOGNITION & WHISPER FALLBACK ----
    function startRecognitionLoop() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) {
        setGlobalBubble('Web Speech API unsupported here — use Record Clip (Offline Whisper) or type in Nami tab.');
        return;
      }
      if (recognition) { try { recognition.onend = null; recognition.stop(); } catch (_) {} }
      recognition = new SR();
      recognition.lang = document.getElementById('micLang').value || 'en-IN';
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.onresult = (ev) => {
        const res = ev.results[ev.results.length - 1];
        const txt = res[0].transcript.trim();
        if (!txt) return;
        updateCyberCaption({ userText: txt, interim: !res.isFinal, speaking: false });
        if (isSpeaking) stopSpeakingNow();
        if (namiAwake) resetSilenceTimer();
        if (!res.isFinal) return;
        if (WAKE_RE.test(txt) || namiAwake || pendingAutoCheckinId) {
          if (WAKE_RE.test(txt)) playWakeChime();
          sendNami(txt);
        }
      };
      recognition.onerror = (e) => {
        if (e.error === 'no-speech' || e.error === 'aborted') return;
        if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
          micActive = false;
          setGlobalBubble('Please allow microphone permission in browser address bar.');
          updateAwakeUI();
        }
      };
      recognition.onend = () => {
        if (micActive && alwaysOnMicEnabled && !isSpeaking) {
          setTimeout(() => { try { recognition.start(); } catch (_) {} }, 200);
        }
      };
      try { recognition.start(); } catch (_) {}
      updateAwakeUI();
    }

    function restartMicIfActive() {
      if (micActive && alwaysOnMicEnabled) startRecognitionLoop();
    }

    async function toggleWhisperRecord() {
      stopSpeakingNow();
      const btn = document.getElementById('whisperBtn');
      if (isRecordingWhisper && whisperRecorder) {
        isRecordingWhisper = false;
        btn.textContent = 'Transcribing (Whisper)...';
        whisperRecorder.stop();
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        whisperChunks = [];
        const mime = MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : '';
        whisperRecorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
        whisperRecorder.ondataavailable = (e) => { if (e.data && e.data.size > 0) whisperChunks.push(e.data); };
        const AC = window.AudioContext || window.webkitAudioContext;
        let vadTimer = null;
        let vadCtx = null;
        if (AC) {
          vadCtx = sharedAudioCtx || new AC();
          const srcNode = vadCtx.createMediaStreamSource(stream);
          const analyser = vadCtx.createAnalyser();
          analyser.fftSize = 512;
          srcNode.connect(analyser);
          const buf = new Float32Array(analyser.fftSize);
          let spokeOnce = false;
          let silenceMs = 0;
          let elapsedMs = 0;
          vadTimer = setInterval(() => {
            if (!isRecordingWhisper || !whisperRecorder) { clearInterval(vadTimer); return; }
            analyser.getFloatTimeDomainData(buf);
            let sum = 0;
            for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
            const rms = Math.sqrt(sum / buf.length);
            elapsedMs += 150;
            if (rms > 0.015) { spokeOnce = true; silenceMs = 0; }
            else if (spokeOnce) silenceMs += 150;
            if ((spokeOnce && silenceMs >= 1400) || elapsedMs >= 10000) {
              clearInterval(vadTimer);
              isRecordingWhisper = false;
              btn.textContent = 'Transcribing (Whisper)...';
              whisperRecorder.stop();
            }
          }, 150);
        }
        whisperRecorder.onstop = async () => {
          if (vadTimer) clearInterval(vadTimer);
          stream.getTracks().forEach(t => t.stop());
          const blob = new Blob(whisperChunks, { type: whisperRecorder.mimeType || 'audio/webm' });
          const reader = new FileReader();
          reader.onloadend = async () => {
            const out = await api('/api/v1/nami/transcribe-audio', 'POST', {
              audio_base64: reader.result,
              mime: blob.type || 'audio/webm',
              language: (document.getElementById('micLang').value || 'en-IN').split('-')[0]
            });
            btn.textContent = 'Record Clip (Offline Whisper)';
            if (out && out.transcript && out.transcript.trim()) {
              sendNami(out.transcript.trim());
            }
          };
          reader.readAsDataURL(blob);
        };
        whisperRecorder.start();
        isRecordingWhisper = true;
        btn.textContent = 'Stop & Send Clip';
      } catch (_) {
        btn.textContent = 'Record Clip (Offline Whisper)';
      }
    }

    // ---- PRESENCE & CALL / EMERGENCY CONTACT FLOW ----
    async function syncPresenceNow() {
      if (!currentAccount) return;
      const hid = activeHouseholdId();
      await api('/api/v1/presence/heartbeat', 'POST', { household_id: hid, online: isOnline });
      const pill = document.getElementById('presencePill');
      pill.textContent = isOnline ? 'Online in Web App' : 'Offline (Will Call Mobile)';
      pill.className = 'badge ' + (isOnline ? 'b-online' : 'b-offline');
      document.getElementById('togglePresenceBtn').textContent = isOnline ? 'Leave Web App (Go Offline)' : 'Return to Web App (Go Online)';
      const row = hhCache.find(x => x.household_id === hid);
      if (row) document.getElementById('activePhoneLabel').textContent = row.phone_masked;
    }

    async function togglePresence() {
      isOnline = !isOnline;
      await syncPresenceNow();
      refreshAll();
    }

    async function triggerInteractiveCheckin() {
      const hid = activeHouseholdId();
      const res = await api('/api/v1/telephony/trigger-checkin', 'POST', {
        household_id: hid, ring_interactive: true
      });
      if (res.mode === 'WEB_APP_NAMI') {
        namiAwake = true;
        resetSilenceTimer();
        setGlobalBubble(res.nami_event.prompt_hindi);
        appendChat('nami', 'Nami (Auto Check-in)', res.nami_event.prompt_hindi);
        speakHindi(res.nami_event.prompt_hindi);
      } else if (res.mode === 'OUTBOUND_CALL' && res.call) {
        appendChat('call', 'Outbound Mobile Call', `Dialing ${res.call.phone_masked} (${res.call.provider})...`);
        speakHindi(res.call.prompt_hindi);
      }
      refreshAll();
    }

    async function triggerSmartCheckin(noAnswer) {
      const hid = activeHouseholdId();
      const res = await api('/api/v1/telephony/trigger-checkin', 'POST', { household_id: hid, no_answer: noAnswer });
      appendChat('call', 'Outbound Mobile Call', `Mode=${res.mode} | Outcome=${res.call?.outcome || '-'} | Status=${res.assessment?.status || '-'}`);
      refreshAll();
    }

    async function answerRingingCall(decline) {
      if (!activeRingingCallId) return;
      const txt = document.getElementById('mobileAnswerInput').value;
      const res = await api('/api/v1/telephony/calls/' + activeRingingCallId + '/answer', 'POST', {
        transcript: decline ? '' : txt,
        no_answer: decline
      });
      activeRingingCallId = null;
      if (res.user_alert_notification) {
        document.getElementById('userEscAlertText').textContent = res.user_alert_notification.message_text;
        document.getElementById('userEscAlertBanner').classList.remove('hidden');
      }
      if (res.next_call) {
        appendChat('call', 'Escalation Call', res.reply_hindi);
        speakHindi(res.reply_hindi);
      } else if (res.emergency_call) {
        appendChat('emerg', 'EMERGENCY CONTACT CALLED', `${res.emergency_call.contact_name} (${res.emergency_call.phone_masked}): ${res.emergency_call.prompt_hindi}`);
        setGlobalBubble(res.reply_hindi);
        speakHindi(res.emergency_call.prompt_hindi);
      } else if (res.assessment) {
        appendChat('call', 'Call Completed', `${res.call.phone_masked} -> ${res.assessment.status}`);
        if (res.reply_hindi) speakHindi(res.reply_hindi);
      } else if (res.reply_hindi) {
        appendChat('emerg', 'Contact Ladder Update', res.reply_hindi);
        speakHindi(res.reply_hindi);
      }
      refreshAll();
    }

    async function confirmImOkay() {
      const hid = activeHouseholdId();
      const res = await api('/api/v1/checkin-flow/confirm-ok', 'POST', { household_id: hid });
      document.getElementById('userEscAlertBanner').classList.add('hidden');
      namiAwake = false;
      updateAwakeUI();
      if (res && res.message) {
        setGlobalBubble(res.message);
        appendChat('sys', '', res.message);
        speakHindi(res.message);
      }
      refreshAll();
    }

    async function delegateFamilyCheckin() {
      const hid = activeHouseholdId();
      const res = await api('/api/v1/checkin-flow/delegate-family', 'POST', { household_id: hid });
      if (res && res.call) {
        appendChat('call', 'Family Member Check-In', res.call.prompt_hindi);
        speakHindi(res.call.prompt_hindi);
      }
      refreshAll();
    }

    async function ackEsc(id, st) {
      await api('/api/v1/escalations/' + id + '/ack', 'POST', { status: st });
      refreshAll();
    }

    async function postWeather() {
      const regs = document.getElementById('wxRegions').value.split(',').map(s => s.trim()).filter(Boolean);
      await api('/api/v1/weather-alerts', 'POST', { severity: document.getElementById('wxSeverity').value, regions: regs });
      refreshAll();
    }

    async function refreshAll() {
      if (!currentAccount) return;
      const [sum, risk, esc, hhs, pres, calls, notifs, rules, audit] = await Promise.all([
        api('/api/v1/dashboard/summary?ward_id=WARD-DEMO-1'),
        api('/api/v1/dashboard/households-at-risk?ward_id=WARD-DEMO-1'),
        api('/api/v1/escalations'),
        api('/api/v1/households'),
        api('/api/v1/presence'),
        api('/api/v1/telephony/calls'),
        api('/api/v1/notifications'),
        api('/api/v1/rules'),
        api('/api/v1/audit'),
      ]);

      hhCache = hhs.items || [];
      const cts = sum.counts || {};
      ['URGENT_FOLLOWUP','RISK_REPORTED','UNKNOWN','UNREACHABLE','NO_HAZARD_REPORTED'].forEach(k => {
        document.getElementById('k-' + k).textContent = cts[k] || 0;
      });

      document.getElementById('atRiskBody').innerHTML = (risk.items || []).length
        ? risk.items.map(r => `<tr><td>${r.household_id}</td><td>${r.phone_masked}</td><td><span class="badge b-${r.status}">${r.status}</span></td><td>${(r.matched_rule_ids||[]).join(', ')}</td></tr>`).join('')
        : '<tr><td colspan="4" class="muted">No at-risk households yet tonight.</td></tr>';

      document.getElementById('escBody').innerHTML = (esc.items || []).length
        ? esc.items.map(e => `<tr><td>${e.escalation_id}</td><td>${e.household_id}</td><td>${e.status}</td><td><button class="sec" onclick="ackEsc('${e.escalation_id}','ACKNOWLEDGED')">Ack</button> <button class="good" onclick="ackEsc('${e.escalation_id}','CLOSED')">Close</button></td></tr>`).join('')
        : '<tr><td colspan="4" class="muted">No escalations.</td></tr>';

      const presMap = Object.fromEntries((pres.items || []).map(p => [p.household_id, p.online_in_webapp]));
      document.getElementById('hhBody').innerHTML = hhCache.map(h =>
        `<tr><td>${h.household_id}</td><td>${h.display_name||'-'}</td><td>${h.phone_masked}</td><td>${h.latest_status||'-'}</td><td><span class="badge ${presMap[h.household_id]?'b-online':'b-offline'}">${presMap[h.household_id]?'ONLINE':'OFFLINE'}</span></td></tr>`
      ).join('');

      const sel = document.getElementById('voiceHh');
      const curSel = sel.value || currentAccount?.household_id || 'USER-9450094921';
      sel.innerHTML = hhCache.map(h => `<option value="${h.household_id}">${h.display_name || h.household_id} (${h.phone_masked})</option>`).join('');
      if (hhCache.some(h => h.household_id === curSel)) sel.value = curSel;
      const curRow = hhCache.find(x => x.household_id === sel.value);
      if (curRow) document.getElementById('activePhoneLabel').textContent = curRow.phone_masked;

      const ringing = (calls.items || []).find(c => c.outcome === 'RINGING');
      const rBox = document.getElementById('ringingBox');
      if (ringing) {
        activeRingingCallId = ringing.call_id;
        rBox.classList.remove('hidden');
        rBox.classList.add('ringing');
        if (ringing.call_type === 'EMERGENCY_CONTACT') {
          rBox.classList.add('emerg');
          document.getElementById('ringTitle').textContent = `EMERGENCY CONTACT CALLING: ${ringing.contact_name} (${ringing.phone_masked})`;
          document.getElementById('mobileAnswerInput').value = `Checked on ${currentAccount?.full_name || 'resident'} — they are safe / responding.`;
        } else {
          rBox.classList.remove('emerg');
          document.getElementById('ringTitle').textContent = `INCOMING MOBILE CHECK-IN CALL (Attempt ${ringing.attempt || 1}/${ringing.max_attempts || 3}) — ${ringing.phone_masked}`;
          document.getElementById('mobileAnswerInput').value = 'अंगीठी कमरे के अंदर जल रही है, दादी जी को चक्कर आ रहे हैं।';
        }
        document.getElementById('ringPrompt').textContent = ringing.prompt_hindi || '';
      } else {
        activeRingingCallId = null;
        rBox.classList.add('hidden');
        rBox.classList.remove('ringing', 'emerg');
      }

      document.getElementById('callLog').textContent = JSON.stringify({ calls: calls.items, outbox_notifications: notifs.items }, null, 2);
      document.getElementById('rulesOut').textContent = JSON.stringify(rules, null, 2);
      document.getElementById('auditOut').textContent = JSON.stringify(audit.items, null, 2);
    }

    // Background loops: presence heartbeat + clock auto-checkin watcher + pending Nami events
    setInterval(syncPresenceNow, 10000);
    setInterval(async () => {
      if (!currentAccount || !currentAccount.onboarding_completed) return;
      const hid = activeHouseholdId();
      const due = await api('/api/v1/checkin-flow/check-due?household_id=' + encodeURIComponent(hid));
      if (due && due.triggered) {
        playWakeChime();
        namiAwake = true;
        resetSilenceTimer();
        startAutoCheckinCountdown(due.checkin_id, due.web_timeout_sec || 30);
        setGlobalBubble(due.prompt);
        appendChat('nami', 'Nami (Scheduled Time Check-In)', due.prompt);
        speakHindi(due.prompt);
        refreshAll();
        return;
      }
      if (!isOnline) return;
      const ev = await api('/api/v1/presence/events?household_id=' + encodeURIComponent(hid));
      (ev.events || []).forEach(e => {
        if (e.reason === 'scheduled_auto_checkin') return; // already handled above
        if (e.reason === 'user_escalation_alert') {
          document.getElementById('userEscAlertText').textContent = e.prompt_hindi;
          document.getElementById('userEscAlertBanner').classList.remove('hidden');
        }
        namiAwake = true;
        resetSilenceTimer();
        setGlobalBubble(e.prompt_hindi);
        appendChat('nami', 'Nami Alert', e.prompt_hindi);
        speakHindi(e.prompt_hindi);
      });
    }, 5000);

    // Restore session if username cached cleanly
    (async () => {
      const saved = localStorage.getItem('khidki_username');
      if (saved) {
        const res = await api('/api/v1/accounts/profile?username=' + encodeURIComponent(saved));
        if (res && res.username) {
          currentAccount = res;
          enterPostAuth(!res.onboarding_completed);
        }
      }
    })();
  </script>
</body>
</html>
"""
