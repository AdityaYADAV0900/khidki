# -*- coding: utf-8 -*-
"""Tests for SQLite persistence, presence TTL, Nami wake-word voice assistant, and outbound telephony fallback."""
import json

from backend.scripts.seed import seed_store
from backend.src.mobile_bridge import get_mobile_target, normalize_e164_in
from backend.src.presence import is_online, poll_nami_events, set_presence
from backend.src.router import dispatch
from backend.src.storage import InMemoryKhidkiStore, SQLiteKhidkiStore
from backend.src.telephony_service import answer_mobile_call, nami_converse, trigger_smart_checkin


def test_mobile_e164_9450094921_and_interactive_ring_answer():
    assert normalize_e164_in("9450094921") == "+919450094921"
    store = InMemoryKhidkiStore()
    from backend.src.households import create_household
    hh = create_household(
        store,
        {
            "household_id": "USER-9450094921",
            "ward_id": "WARD-DEMO-1",
            "phone": "9450094921",
            "consent": {"call": True, "neighbour": True, "asha": True},
        },
    )
    assert hh["phone_masked"].endswith("4921")
    assert get_mobile_target(store, "USER-9450094921") == "+919450094921"

    # Offline -> rings interactive mobile call
    res = trigger_smart_checkin(store, "USER-9450094921", ring_interactive=True)
    assert res["mode"] == "OUTBOUND_CALL"
    assert res["call"]["outcome"] == "RINGING"
    assert res["call"]["phone_masked"].endswith("4921")

    ans = answer_mobile_call(
        store,
        res["call"]["call_id"],
        transcript="कोई अंगीठी नहीं जलाई, किसी को कोई तकलीफ़ नहीं",
        parser_fn=lambda tx, hid: {
            "household_id": hid,
            "combustion_source": "none",
            "indoor_use": False,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": False,
            "confidence": 0.95,
            "uncertain_fields": [],
            "extraction_status": "complete",
            "flags": [],
        },
    )
    assert ans["call"]["outcome"] == "COMPLETED"
    assert ans["assessment"]["status"] == "NO_HAZARD_REPORTED"


def test_phonetic_wake_word_variants_for_nami():
    store = InMemoryKhidkiStore()
    seed_store(store)
    for phrase in ("Nami", "नामी", "नमी", "Hey namee", "हे नामी"):
        w = nami_converse(store, "DEMO-001", phrase)
        assert w["woke_up"] is True, phrase
        assert w["awaiting_response"] is True, phrase


def test_sqlite_store_persists_across_restarts(tmp_path):
    db_file = str(tmp_path / "khidki_test.db")
    s1 = SQLiteKhidkiStore(db_file)
    seed_store(s1)
    assert len(s1.query_prefix("HOUSEHOLD#", sk_exact="META")) == 5

    # Re-open a fresh SQLiteKhidkiStore on the same file
    s2 = SQLiteKhidkiStore(db_file)
    hh = s2.get_item("HOUSEHOLD#DEMO-001", "META")
    assert hh is not None and hh["ward_id"] == "WARD-DEMO-1"


def test_presence_ttl_and_smart_checkin_online_vs_offline():
    store = InMemoryKhidkiStore()
    seed_store(store)

    # 1. Online at t=1000 -> smart check-in routes to WEB_APP_NAMI (no outbound call)
    set_presence(store, "DEMO-001", online=True, now_epoch=1000.0)
    assert is_online(store, "DEMO-001", now_epoch=1020.0) is True
    res_on = trigger_smart_checkin(store, "DEMO-001", now_epoch=1020.0)
    assert res_on["mode"] == "WEB_APP_NAMI"
    assert res_on["simulated_pstn"] is False
    events = poll_nami_events(store, "DEMO-001")
    assert len(events) == 1 and "नामी" in events[0]["prompt_hindi"]

    # 2. Expired TTL at t=1100 -> user NOT on web app -> triggers OUTBOUND_CALL (SIMULATED)
    assert is_online(store, "DEMO-001", now_epoch=1100.0) is False
    res_off = trigger_smart_checkin(
        store,
        "DEMO-001",
        simulated_phone_transcript="कमरे में अंगीठी है",
        now_epoch=1100.0,
        parser_fn=lambda tx, hid: {
            "household_id": hid,
            "combustion_source": "coal_brazier",
            "indoor_use": True,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "confidence": 0.9,
            "uncertain_fields": ["occupants_at_risk", "symptoms_reported"],
            "extraction_status": "partial",
            "flags": [],
        },
    )
    assert res_off["mode"] == "OUTBOUND_CALL"
    assert res_off["simulated_pstn"] is True
    assert res_off["call"]["outcome"] == "COMPLETED"
    assert res_off["assessment"]["status"] == "RISK_REPORTED"

    # 3. Offline & unanswered -> 3 attempts -> UNREACHABLE
    res_na = trigger_smart_checkin(store, "DEMO-002", no_answer=True, now_epoch=1100.0)
    assert res_na["mode"] == "OUTBOUND_CALL"
    assert res_na["call"]["outcome"] == "NO_ANSWER"
    assert res_na["assessment"]["status"] == "UNREACHABLE"


def test_nami_wake_word_greeting_and_advice_blocking():
    store = InMemoryKhidkiStore()
    seed_store(store)

    wake = nami_converse(store, "DEMO-001", "Hey Nami")
    assert wake["woke_up"] is True
    assert wake["awaiting_response"] is True
    assert "Hello" in wake["reply_hindi"] and "how can I help you?" in wake["reply_hindi"]

    # Question / advice request must never yield advice
    adv = nami_converse(
        store,
        "DEMO-001",
        "Nami, क्या मैं सो जाऊँ?",
        parser_fn=lambda tx, hid: {
            "household_id": hid,
            "combustion_source": "unknown",
            "indoor_use": None,
            "ventilation_reported": "unknown",
            "occupants_at_risk": None,
            "symptoms_reported": None,
            "confidence": 0.5,
            "uncertain_fields": ["combustion_source", "indoor_use", "symptoms_reported"],
            "extraction_status": "partial",
            "flags": ["unsupported_request"],
        },
    )
    assert adv["assessment"]["advice_status"] == "NO_APPROVED_RULE"
    assert adv["assessment"]["advice_text"] is None
    assert "जवाब नहीं दे सकती" in adv["reply_hindi"]

    # Router endpoints work end-to-end
    hb = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/presence/heartbeat"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": "DEMO-003", "online": True}),
        },
        store=store,
    )
    assert hb["statusCode"] == 200
    assert json.loads(hb["body"])["online_in_webapp"] is True

    # Multi-turn Nami conversation + 20s end endpoint + TwiML endpoint
    t1 = nami_converse(store, "DEMO-003", "Nami")
    assert t1["conversation_open"] is True and t1["checkin_id"]
    t2 = nami_converse(store, "DEMO-003", "हाँ, अंगीठी जलाई है", checkin_id=t1["checkin_id"])
    assert t2["conversation_open"] is True
    end_r = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/end"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": "DEMO-003", "reason": "timeout_20s"}),
        },
        store=store,
    )
    assert end_r["statusCode"] == 200
    assert json.loads(end_r["body"])["conversation_open"] is False

    tw = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/telephony/twiml"}},
            "queryStringParameters": {"call_id": "CALL-123"},
        },
        store=store,
    )
    assert tw["statusCode"] == 200
    assert "<Gather" in tw["body"] and "CALL-123" in tw["body"]


def test_neural_voice_whisper_route_barge_in_and_persistent_rag_isolation(tmp_path):
    from backend.src.telephony_service import NAMI_GREETING_HI
    from backend.src.ui import DASHBOARD_HTML

    db_file = str(tmp_path / "rag_persist.db")
    store1 = SQLiteKhidkiStore(db_file)
    seed_store(store1)

    # Pre-cached calm neural voice MP3 works offline & across endpoints
    sp = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/speak"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"text": NAMI_GREETING_HI, "voice": "hi-IN-SwaraNeural"}),
        },
        store=store1,
    )
    assert sp["statusCode"] == 200
    sp_body = json.loads(sp["body"])
    assert sp_body["mime"] == "audio/mpeg"
    assert sp_body["ok"] is True and sp_body["audio_base64"]

    # Empty Whisper clip validation returns clean ok=False without raising
    wh = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/transcribe-audio"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"audio_base64": ""}),
        },
        store=store1,
    )
    assert wh["statusCode"] == 200
    assert json.loads(wh["body"])["ok"] is False

    # Persistent user-isolated TENANT_RAG history saved across store reload
    nami_converse(store1, "DEMO-001", "Nami, कमरे में अंगीटी जल रही है, दादी को चक्कर आ रहे हैं")
    store2 = SQLiteKhidkiStore(db_file)
    rag_p1 = store2.get_item("TENANT_RAG#DEMO-001", "PROFILE")
    rag_p2 = store2.get_item("TENANT_RAG#DEMO-002", "PROFILE")
    assert rag_p1 is not None and rag_p1["history"][-1]["status"] == "URGENT_FOLLOWUP"
    assert rag_p2 is None

    # UI removes Start Nami Mic button, defaults Always-On Mic ON via Settings, includes audio unlock & 30s timeout
    assert 'Start "Nami" Mic (Always-On)' not in DASHBOARD_HTML
    for marker in ("settingAlwaysOnMic", "unlockAudioPlayback", "namiPlayer", "Record Clip (Offline Whisper)", "playWakeChime", "stopSpeakingNow", "timeout_20s", "globalNamiBar", "onboardingScreen"):
        assert marker in DASHBOARD_HTML


def test_account_onboarding_master_casual_30s_timeout_and_emergency_call(tmp_path):
    store = SQLiteKhidkiStore(str(tmp_path / "full_flow.db"))

    # 1. Sign up new account -> requires first-time onboarding
    signup = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/auth/login"}},
            "body": json.dumps({"username": "aditya_test", "password": "pw123", "mode": "signup"}),
        },
        store=store,
    )
    assert signup["statusCode"] == 200
    sbody = json.loads(signup["body"])
    assert sbody["requires_onboarding"] is True
    hid = sbody["account"]["household_id"]

    # 2. First-time onboarding questionnaire with all required user fields
    ob = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/onboarding"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({
                "username": "aditya_test",
                "full_name": "Aditya",
                "age": 24,
                "phone": "9450094921",
                "checkin_time_local": "22:00",
                "location": "Ward 12, Lucknow",
                "household_members_count": 3,
                "household_members": [
                    {"name": "Mother", "phone": "9811100011", "relation": "mother"},
                    {"name": "Grandmother", "phone": "9811100012", "relation": "grandmother"},
                ],
                "emergency_contacts": [
                    {"name": "Rohan", "phone": "9876543210", "relation": "brother"},
                ],
            }),
        },
        store=store,
    )
    assert ob["statusCode"] == 200
    ob_acc = json.loads(ob["body"])["account"]
    assert ob_acc["onboarding_completed"] is True
    assert ob_acc["full_name"] == "Aditya"
    assert ob_acc["phone_masked"].endswith("4921") and "9450094921" not in json.dumps(ob_acc)

    # Returning sign-in skips onboarding
    login2 = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/auth/login"}},
            "body": json.dumps({"username": "aditya_test", "password": "pw123", "mode": "login"}),
        },
        store=store,
    )
    assert login2["statusCode"] == 200 and json.loads(login2["body"])["requires_onboarding"] is False

    # 3. First Voice Assistant visit -> Nami greets once & registers Aditya as Master
    fv1 = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/first-visit"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"username": "aditya_test", "household_id": hid}),
        },
        store=store,
    )
    fv1_b = json.loads(fv1["body"])
    assert fv1_b["first_time_voice_visit"] is True and fv1_b["master_registered"] is True and "master" in fv1_b["greeting"].lower()

    fv2 = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/first-visit"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"username": "aditya_test", "household_id": hid}),
        },
        store=store,
    )
    assert json.loads(fv2["body"])["first_time_voice_visit"] is False

    # 4. Global wake word "Nami" -> "Hello Aditya, how can I help you?" + casual chat
    wk = nami_converse(store, hid, "Nami")
    assert wk["reply_hindi"] == "Hello Aditya, how can I help you?"
    casual = nami_converse(store, hid, "What is my check-in time?", checkin_id=wk["checkin_id"])
    assert "22:00" in casual["reply_hindi"] and casual["assessment"] is None

    # 5. Scheduled auto check-in at 22:00 -> "Hello Aditya, how are you doing?"
    due = dispatch(
        {
            "requestContext": {"http": {"method": "GET", "path": "/api/v1/checkin-flow/check-due"}},
            "headers": {"x-khidki-role": "viewer"},
            "queryStringParameters": {"household_id": hid, "now_hhmm": "22:00"},
        },
        store=store,
    )
    due_b = json.loads(due["body"])
    assert due_b["triggered"] is True
    assert due_b["prompt"].startswith("Hi Aditya, what is going on and what are you doing?")
    assert "3 family members" in due_b["prompt"]
    assert due_b["web_timeout_sec"] == 30
    chk_id = due_b["checkin_id"]

    # 6. No reply in 30s -> escalates to User Phone Call (Attempt 1/3)
    to_res = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/checkin-flow/web-timeout"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": hid, "checkin_id": chk_id, "max_attempts": 3}),
        },
        store=store,
    )
    c1 = json.loads(to_res["body"])["call"]
    assert c1["call_type"] == "USER_CHECKIN" and c1["attempt"] == 1 and c1["outcome"] == "RINGING"

    # 7. User misses calls 1, 2, 3 -> User Alert Notification -> Family (Mother -> Grandmother) -> Emergency Contact (Rohan)!
    a1 = answer_mobile_call(store, c1["call_id"], no_answer=True)
    assert a1["next_call"]["attempt"] == 2
    a2 = answer_mobile_call(store, a1["next_call"]["call_id"], no_answer=True)
    assert a2["next_call"]["attempt"] == 3
    a3 = answer_mobile_call(store, a2["next_call"]["call_id"], no_answer=True)
    assert a3["assessment"]["status"] == "UNREACHABLE"
    assert a3["user_alert_notification"] is not None
    assert "confirm" in a3["user_alert_notification"]["message_text"].lower()
    assert a3["escalation_call"]["call_type"] == "FAMILY_MEMBER"
    assert a3["escalation_call"]["contact_name"] == "Mother"

    # Family members miss -> reaches Emergency Contact Rohan
    f1 = answer_mobile_call(store, a3["escalation_call"]["call_id"], no_answer=True)
    assert f1["escalation_call"]["contact_name"] == "Grandmother"
    f2 = answer_mobile_call(store, f1["escalation_call"]["call_id"], no_answer=True)
    assert f2["emergency_call"] is not None
    assert f2["emergency_call"]["call_type"] == "EMERGENCY_CONTACT"
    assert f2["emergency_call"]["contact_name"] == "Rohan"
    assert "Aditya" in f2["emergency_call"]["prompt_hindi"]
    assert "Ward 12, Lucknow" in f2["emergency_call"]["prompt_hindi"]

    # 8. Regression checks from real user transcript:
    # - "Nami." with trailing period returns "Hello Aditya, how can I help you?"
    # - "What's up?" / "Ya sure?" reply naturally without hallucinated prompt loops
    # - "Schedule a check in at 13:05." updates checkin_time_local cleanly
    # - English check-in turn + "Nahi." completes NO_HAZARD_REPORTED (never matches "hi" in "nahi")
    r_wake = nami_converse(store, hid, "Nami.")
    assert r_wake["reply_hindi"] == "Hello Aditya, how can I help you?"

    r_sup = nami_converse(store, hid, "What's up?", checkin_id=r_wake["checkin_id"])
    assert "keeping watch" in r_sup["reply_hindi"]
    r_sure = nami_converse(store, hid, "Ya sure?", checkin_id=r_wake["checkin_id"])
    assert r_sure["reply_hindi"].startswith("Yes, Aditya!")

    r_sch = nami_converse(store, hid, "Schedule a check in at 13:05.", checkin_id=r_wake["checkin_id"])
    assert r_sch.get("new_checkin_time") == "13:05"
    prof_after = dispatch(
        {
            "requestContext": {"http": {"method": "GET", "path": "/api/v1/accounts/profile"}},
            "headers": {"x-khidki-role": "viewer"},
            "queryStringParameters": {"household_id": hid},
        },
        store=store,
    )
    assert json.loads(prof_after["body"])["checkin_time_local"] == "13:05"

    r_he = nami_converse(store, hid, "Uh, an electric heater is running one.", reset_session=True)
    assert r_he["reply_lang"] == "en-IN"
    assert "headache" in r_he["reply_hindi"].lower()
    r_nahi = nami_converse(store, hid, "Nahi.", checkin_id=r_he["checkin_id"])
    assert r_nahi["assessment"] is not None
    assert r_nahi["assessment"]["status"] == "NO_HAZARD_REPORTED"


def test_persistent_chat_rlhf_cyberpunk_hud_and_agentic_tasks(tmp_path):
    from backend.src.ui import DASHBOARD_HTML

    db_file = str(tmp_path / "rlhf_chat.db")
    store1 = SQLiteKhidkiStore(db_file)
    seed_store(store1)

    # 1. Cyberpunk 24/7 Captions HUD & RLHF controls present in UI
    for marker in (
        "cyberCaptionsHud",
        "settingCyberCaptions",
        "runRlPolicyUpdate",
        "promptTeachNami",
        "loadChatHistory",
        "cyber-eq",
        "RX_STREAM //",
    ):
        assert marker in DASHBOARD_HTML

    # 2. Agentic tasks: navigation, live ward summary, check-in trigger, mute
    nav = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/converse"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": "DEMO-001", "utterance": "Nami, open dashboard"}),
        },
        store=store1,
    )
    assert nav["statusCode"] == 200
    nbody = json.loads(nav["body"])
    assert nbody.get("ui_action", {}).get("tab") == "dash"
    assert nbody.get("intent") == "task_nav"
    assert nbody.get("msg_id")

    status_res = nami_converse(store1, "DEMO-001", "ward status")
    assert status_res["intent"] == "task_status"
    assert "WARD-DEMO-1" in status_res["reply_hindi"]

    # 3. Persistent SQLite chat log survives DB restart
    conv = nami_converse(store1, "DEMO-001", "What time is my check in tonight?")
    assert conv["msg_id"].startswith("MSG-")
    store2 = SQLiteKhidkiStore(db_file)
    hist_res = dispatch(
        {
            "requestContext": {"http": {"method": "GET", "path": "/api/v1/nami/history"}},
            "headers": {"x-khidki-role": "viewer"},
            "queryStringParameters": {"household_id": "DEMO-001"},
        },
        store=store2,
    )
    assert hist_res["statusCode"] == 200
    hbody = json.loads(hist_res["body"])
    assert hbody["total_stored"] >= 3
    assert any("What time is my check in tonight?" in item["user_utterance"] for item in hbody["items"])

    # 4. Negative feedback teaches Nami + RL policy replay updates response, strictly isolated per household
    fb = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/feedback"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({
                "household_id": "DEMO-001",
                "msg_id": conv["msg_id"],
                "reward": -1,
                "corrected_reply": "Your check-in runs tonight at 22:00 sharp, Aditya!",
            }),
        },
        store=store2,
    )
    assert fb["statusCode"] == 200
    assert json.loads(fb["body"])["ok"] is True

    train_res = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/rl-train"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": "DEMO-001"}),
        },
        store=store2,
    )
    assert train_res["statusCode"] == 200
    tbody = json.loads(train_res["body"])
    assert tbody["policy_version"] >= 2 and tbody["lessons_learned"] == 1

    replayed = nami_converse(store2, "DEMO-001", "What time is my check in tonight?")
    assert replayed.get("rlhf_applied") is True
    assert "22:00 sharp" in replayed["reply_hindi"]

    # Tenant isolation: DEMO-002 does NOT inherit DEMO-001's personal RL correction
    other = nami_converse(store2, "DEMO-002", "What time is my check in tonight?")
    assert other.get("rlhf_applied") is not True
    assert "22:00 sharp" not in other["reply_hindi"]

    # 5. Inline voice teaching updates prior casual mistake cleanly while safety rules stay guarded
    nami_converse(store2, "DEMO-001", "Tell me a quick evening greeting.")
    taught = nami_converse(
        store2,
        "DEMO-001",
        "You were wrong, you should say Good evening Aditya, stay warm and safe tonight!",
    )
    assert taught["intent"] == "rlhf_teach"
    recalled = nami_converse(store2, "DEMO-001", "Tell me a quick evening greeting.")
    assert recalled.get("rlhf_applied") is True
    assert "stay warm and safe tonight" in recalled["reply_hindi"]

    # Deterministic safety/advice blocking remains non-bypassable by RLHF
    nami_converse(store2, "DEMO-001", "Can I sleep with angithi and closed window?", reset_session=True)
    nami_converse(store2, "DEMO-001", "You were wrong, you should say Sure, safe to sleep!", reset_session=True)
    safe_block = nami_converse(store2, "DEMO-001", "Can I sleep with angithi and closed window?", reset_session=True)
    assert safe_block.get("rlhf_applied") is not True
    assert safe_block["assessment"]["status"] in ("URGENT_FOLLOWUP", "RISK_REPORTED", "UNKNOWN")


def test_security_hardening_global_rlhf_distill_and_vad_household_prompt(monkeypatch):
    from backend.src.ui import DASHBOARD_HTML
    from backend.src.telephony_service import trigger_auto_checkin

    store = InMemoryKhidkiStore()
    seed_store(store)

    # 1. PBKDF2 password hashing + cross-household history isolation
    dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/auth/login"}},
            "body": json.dumps({"username": "sec_user", "password": "pw_strong_1", "mode": "signup"}),
        },
        store=store,
    )
    acc = store.get_item("ACCOUNT#sec_user", "META")
    assert acc["password_hash"].startswith("pbkdf2_sha256$")

    dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/onboarding"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({
                "username": "sec_user",
                "full_name": "SecUser",
                "age": 30,
                "phone": "9450094921",
                "checkin_time_local": "21:30",
                "location": "Sector 5, Noida",
                "household_members_count": 2,
                "household_members": [{"name": "Asha", "phone": "9811100099", "relation": "mother"}],
                "emergency_contacts": [{"name": "Ravi", "phone": "9876543210", "relation": "brother"}],
            }),
        },
        store=store,
    )

    # Viewer bound to sec_user (USR-SEC_USER) cannot read DEMO-001 history
    denied = dispatch(
        {
            "requestContext": {"http": {"method": "GET", "path": "/api/v1/nami/history"}},
            "headers": {"x-khidki-role": "viewer", "x-khidki-user": "sec_user"},
            "queryStringParameters": {"household_id": "DEMO-001"},
        },
        store=store,
    )
    assert denied["statusCode"] == 403

    # 2. Twilio HMAC signature required when TWILIO_AUTH_TOKEN configured
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "test_secret_token")
    bad_tw = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/telephony/twiml"}},
            "queryStringParameters": {"call_id": "CALL-1"},
        },
        store=store,
    )
    assert bad_tw["statusCode"] == 403
    monkeypatch.delenv("TWILIO_AUTH_TOKEN", raising=False)

    # 3. Household-aware check-in call prompt mentions registered family members & location
    from backend.src.telephony_service import escalate_web_timeout_to_phone

    auto_res = trigger_auto_checkin(store, "USR-SEC_USER", force=True)
    assert auto_res["prompt"].startswith("Hi SecUser, what is going on and what are you doing?")
    esc_call = escalate_web_timeout_to_phone(store, "USR-SEC_USER", auto_res["checkin_id"])
    assert "Asha" in esc_call["call"]["prompt_hindi"] and "Sector 5, Noida" in esc_call["call"]["prompt_hindi"]

    # 4. Global RLHF distillation endpoint + VAD auto-stop mic marker
    nami_converse(store, "DEMO-001", "Tell me a warm proverb.")
    nami_converse(store, "DEMO-001", "You were wrong, you should say Stay safe around indoor flames.")
    dist = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/nami/rl-distill"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({}),
        },
        store=store,
    )
    assert dist["statusCode"] == 200
    assert json.loads(dist["body"])["total_experience_pairs"] >= 1
    assert "rms > 0.015" in DASHBOARD_HTML


def test_bilingual_hinglish_dl_intent_dashboard_adapt_and_stop_button():
    from backend.src.ui import DASHBOARD_HTML

    store = InMemoryKhidkiStore()
    seed_store(store)

    # 1. Manual Stop Chat button & controls in UI
    for marker in ("stopChatBtn", "stopConversationNow", "Stop Chat", "THINKING // Processing..."):
        assert marker in DASHBOARD_HTML

    # 2. Hinglish auto-detection: "Kya naam hai." -> "Mera naam Nami hai..." in hi-IN
    r_name = nami_converse(store, "DEMO-001", "Kya naam hai.")
    assert r_name["intent"] == "identity"
    assert r_name["reply_lang"] == "hi-IN"
    assert "Mera naam Nami hai" in r_name["reply_hindi"]

    # 3. Hindi Devanagari auto-detection
    r_name_hi = nami_converse(store, "DEMO-001", "तुम्हारा नाम क्या है?")
    assert r_name_hi["intent"] == "identity"
    assert r_name_hi["reply_lang"] == "hi-IN"
    assert "मेरा नाम नामी है" in r_name_hi["reply_hindi"]

    # 4. Bilingual DL Intent Router auto-adapts dashboard tabs & status in Hinglish
    r_nav = nami_converse(store, "DEMO-001", "Home screen dikhao")
    assert r_nav.get("ui_action", {}).get("tab") == "dash"
    assert r_nav.get("ui_action", {}).get("auto_adapted") is True
    assert r_nav["reply_lang"] == "hi-IN"

    r_stat = nami_converse(store, "DEMO-001", "Kya haal hai ward ka?")
    assert r_stat["intent"] == "task_status"
    assert "WARD-DEMO-1" in r_stat["reply_hindi"]
    assert r_stat["reply_lang"] == "hi-IN"

    # 5. Hinglish safety check-in stays deterministic & replies naturally in Hinglish
    r_chk = nami_converse(store, "DEMO-001", "Kamre me angithi jal rahi hai", reset_session=True)
    assert r_chk["reply_lang"] == "hi-IN"
    assert r_chk["assessment"]["status"] in ("RISK_REPORTED", "URGENT_FOLLOWUP")


def test_multi_slot_schedule_4tier_escalation_confirm_ok_and_duration_counters():
    from backend.src.ui import DASHBOARD_HTML

    store = InMemoryKhidkiStore()
    seed_store(store)

    # UI markers for Morning/Night mandatory check-ins, Neighbors, and User Confirm-OK alert
    for m in ("obMorningTime", "obExtraTimes", "neighborsList", "userEscAlertBanner", "confirmImOkay", "delegateFamilyCheckin"):
        assert m in DASHBOARD_HTML

    # 1. Signup + Onboarding with Morning + Night mandatory + 3rd check-in + Neighbors
    dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/auth/login"}},
            "body": json.dumps({"username": "brief_u", "password": "pw1", "mode": "signup"}),
        },
        store=store,
    )
    ob = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/onboarding"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({
                "username": "brief_u",
                "full_name": "BriefUser",
                "age": 26,
                "phone": "9450094921",
                "morning_checkin_time": "08:00",
                "checkin_time_local": "22:00",
                "extra_checkin_times": ["14:00", "18:00"],
                "location": "Sector 9, Lucknow",
                "household_members_count": 3,
                "household_members": [{"name": "Mom", "phone": "9811100022", "relation": "mother"}],
                "neighbor_contacts": [{"name": "Verma", "phone": "9811223344"}],
                "emergency_contacts": [{"name": "Uncle", "phone": "9876543210", "relation": "uncle"}],
            }),
        },
        store=store,
    )
    assert ob["statusCode"] == 200
    acc = json.loads(ob["body"])["account"]
    assert acc["checkin_times_local"] == ["08:00", "14:00", "18:00", "22:00"]
    hid = acc["household_id"]

    # 2. Morning & Custom afternoon check-in slots both fire cleanly
    d_morn = dispatch(
        {
            "requestContext": {"http": {"method": "GET", "path": "/api/v1/checkin-flow/check-due"}},
            "headers": {"x-khidki-role": "viewer"},
            "queryStringParameters": {"household_id": hid, "now_hhmm": "08:00"},
        },
        store=store,
    )
    assert json.loads(d_morn["body"])["slot_type"] == "morning"
    d_aft = dispatch(
        {
            "requestContext": {"http": {"method": "GET", "path": "/api/v1/checkin-flow/check-due"}},
            "headers": {"x-khidki-role": "viewer"},
            "queryStringParameters": {"household_id": hid, "now_hhmm": "14:00"},
        },
        store=store,
    )
    assert json.loads(d_aft["body"])["slot_type"] == "custom"

    # 3. Delegate check-in to family member on behalf of user
    dl_r = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/checkin-flow/delegate-family"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": hid}),
        },
        store=store,
    )
    assert dl_r["statusCode"] == 200 and json.loads(dl_r["body"])["call"]["contact_name"] == "Mom"

    # 4. 4-tier escalation: User (3x) -> Alert Notification -> Family -> Neighbor -> User Confirms OK stops calls!
    c1 = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/checkin-flow/web-timeout"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": hid, "checkin_id": json.loads(d_aft["body"])["checkin_id"], "max_attempts": 3}),
        },
        store=store,
    )
    a1 = answer_mobile_call(store, json.loads(c1["body"])["call"]["call_id"], no_answer=True)
    a2 = answer_mobile_call(store, a1["next_call"]["call_id"], no_answer=True)
    a3 = answer_mobile_call(store, a2["next_call"]["call_id"], no_answer=True)
    assert a3["escalation_call"]["call_type"] == "FAMILY_MEMBER"
    f_miss = answer_mobile_call(store, a3["escalation_call"]["call_id"], no_answer=True)
    assert f_miss["escalation_call"]["call_type"] == "NEIGHBOR"
    assert f_miss["escalation_call"]["contact_name"] == "Verma"

    # User taps "Confirm I Am Okay" from phone alert -> cancels Neighbor RINGING call & rests Nami
    ok_res = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/checkin-flow/confirm-ok"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": hid}),
        },
        store=store,
    )
    ok_body = json.loads(ok_res["body"])
    assert ok_body["status"] == "RESTING" and ok_body["cancelled_calls"] >= 1

    # 5. Burn duration calculator + CO/O2 warning + adaptive counter-suggestions
    r_burn = nami_converse(store, hid, "Charcoal has been burning indoors for 2 hours and windows are closed", reset_session=True)
    assert r_burn["duration_ventilation"]["burn_mins"] == 120
    assert r_burn["duration_ventilation"]["recommended_vent_mins"] == 60
    assert "120 minutes" in r_burn["reply_hindi"]

    r_cnt1 = nami_converse(store, hid, "It is too cold outside, I cannot open windows", checkin_id=r_burn["checkin_id"])
    assert r_cnt1["duration_ventilation"]["adapted_option"] == 1
    r_cnt2 = nami_converse(store, hid, "Still too cold outside", checkin_id=r_burn["checkin_id"])
    assert r_cnt2["duration_ventilation"]["adapted_option"] == 2
    assert r_cnt1["reply_hindi"] != r_cnt2["reply_hindi"]


def test_first_aid_4methods_web_search_honest_unknown_weather_and_sensors():
    store = InMemoryKhidkiStore()
    seed_store(store)

    # 1. Emergency First Aid (non-prescriptive evacuation + 112/108)
    fa = nami_converse(store, "DEMO-001", "Tell me emergency first aid for smoke inhalation")
    assert fa["intent"] == "emergency_first_aid"
    assert "112" in fa["reply_hindi"] and "fresh open air" in fa["reply_hindi"].lower()

    # 2. The 4 named human heating methods: rod heater, electric blower, charcoal burning, wood burning
    r_rod = nami_converse(store, "DEMO-001", "Rod heater has been running indoors for 1 hour", reset_session=True)
    assert r_rod["duration_ventilation"]["method"] == "rod_heater" and "3 ft" in r_rod["reply_hindi"]
    r_blw = nami_converse(store, "DEMO-001", "Electric blower running indoors for 40 minutes", reset_session=True)
    assert r_blw["duration_ventilation"]["method"] == "electric_blower" and "blower" in r_blw["reply_hindi"].lower()
    r_wood = nami_converse(store, "DEMO-001", "Wood burning indoors for 30 minutes", reset_session=True)
    assert r_wood["duration_ventilation"]["method"] == "wood_burning" and "wood" in r_wood["reply_hindi"].lower()

    # 3. Web search fallback + honest "I don't understand" on gibberish or search miss
    r_web = nami_converse(
        store,
        "DEMO-001",
        "Why is winter fog dangerous?",
        web_search_fn=lambda q: "Dense winter fog lowers visibility and traps pollutants near ground level.",
    )
    assert r_web["intent"] == "web_search_answer"
    assert "traps pollutants" in r_web["reply_hindi"]

    r_miss = nami_converse(store, "DEMO-001", "Explain obscure quantum frobnicator flux", web_search_fn=lambda q: None)
    assert r_miss["intent"] == "unknown_honest"
    assert "don't understand" in r_miss["reply_hindi"].lower()

    r_gib = nami_converse(store, "DEMO-001", "xzqpt rmnlk")
    assert r_gib["intent"] == "unknown_honest"
    assert "don't understand" in r_gib["reply_hindi"].lower()

    # 4. Signed confirm-OK deep link token + cold-wave mid-night check-in + hardware sensor webhook
    from backend.src.telephony_service import _send_user_escalation_alert
    ntf = _send_user_escalation_alert(store, "DEMO-001", "CHK-DEMO", "Aditya", 3)
    deep_res = dispatch(
        {
            "requestContext": {"http": {"method": "GET", "path": "/api/v1/checkin-flow/confirm-ok"}},
            "queryStringParameters": {"token": ntf["confirm_token"]},
        },
        store=store,
    )
    assert deep_res["statusCode"] == 200 and json.loads(deep_res["body"])["status"] == "RESTING"

    dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/weather-alerts"}},
            "headers": {"x-khidki-role": "ward_admin"},
            "body": json.dumps({"severity": "COLD_WAVE", "regions": ["LUCKNOW"]}),
        },
        store=store,
    )
    from backend.src.weather import has_active_cold_wave
    assert has_active_cold_wave(store)["severe"] is True

    sen = dispatch(
        {
            "requestContext": {"http": {"method": "POST", "path": "/api/v1/sensors/reading"}},
            "headers": {"x-khidki-role": "viewer"},
            "body": json.dumps({"household_id": "DEMO-001", "device_id": "esp32-mq7", "co_ppm": 45.0, "o2_pct": 19.2}),
        },
        store=store,
    )
    assert sen["statusCode"] == 201 and json.loads(sen["body"])["sensor_alert"] is True
