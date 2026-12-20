# Hindi check-in call script v1 (DRAFT - needs native-speaker + local-official review before any real use)
All strings are FIXED text (no LLM-generated speech). They ask questions only; none gives safety advice. Demo = SIMULATED call (real Polly/Transcribe, no PSTN). Polly voice/SSML support for hi-IN: verify Day 1 (DAY1_VERIFICATION_COMMANDS.md).
Flow per call: INTRO -> consent -> Q1..Q5 (1 reprompt each) -> CLOSE. Attempts: max 2 calls, 10 min apart (config) -> no answer => flags no_response => UNREACHABLE.

| ID | Hindi text | Purpose |
|---|---|---|
| INTRO | नमस्ते। यह खिड़की सेवा की ओर से एक स्वचालित, कंप्यूटर द्वारा की जा रही कॉल है। आज रात बहुत ठंड है, इसलिए हम कुछ सवाल पूछना चाहते हैं। जारी रखने के लिए "हाँ" और रोकने के लिए "नहीं" बोलिए। | AI disclosure + consent to continue |
| Q1 | आज रात क्या आप अंगीठी, सिगड़ी, कोयले, लकड़ी या किसी और चीज़ को जलाकर कमरा गर्म कर रहे हैं? अगर हाँ, तो किस चीज़ से? | combustion_source |
| Q2 | वह आग या अंगीठी कमरे के अंदर जल रही है, या कमरे के बाहर? | indoor_use |
| Q3 | कमरे की खिड़की या दरवाज़ा खुला है या बंद? | ventilation_reported (reported only) |
| Q4 | क्या कमरे में बच्चे या बुज़ुर्ग सो रहे हैं? | occupants_at_risk |
| Q5 | क्या अभी किसी को सिरदर्द, चक्कर, उल्टी, घबराहट या साँस लेने में तकलीफ़ है? | symptoms_reported |
| REPROMPT | माफ़ कीजिए, मैं ठीक से सुन नहीं पाया। कृपया दोबारा बताइए। | 1 retry per question |
| UNSUPPORTED | माफ़ कीजिए, मैं इस सवाल का जवाब नहीं दे सकता। मैं केवल आपकी दी हुई जानकारी दर्ज करता हूँ। | asked advice/question -> flag unsupported_request |
| OPTOUT_ACK | ठीक है, हम आपको अभी फ़ोन नहीं करेंगे। धन्यवाद। | "नहीं" at consent; backend records opt-out |
| CLOSE | धन्यवाद। आपके जवाब दर्ज हो गए हैं। यह केवल आपके बताए अनुसार की गई जाँच है, इससे घर के सुरक्षित होने की पुष्टि नहीं होती। | disclaimer (no safety claim) |
| ESCALATION_NOTICE | [only if consent.neighbour/asha = true] आपकी जानकारी स्थानीय सहायक तक पहुँचाई जा रही है। | transparency |
| EMERGENCY_LINE | [FEATURE FLAG EMERGENCY_TEXT_ENABLED=false until rule EMG-001 is APPROVED by reviewer] किसी की तबीयत बिगड़ रही हो तो तुरंत आपातकालीन नंबर 112 पर कॉल करें। | emergency guidance - needs approved source |

Turn format passed to parser (when multi-turn): lines `Q2: <prompt id>` / `A2: <transcribed answer>`; parser must tolerate a single free-form answer too (dataset format).
SSML hint (verify support): `<speak><prosody rate="90%">TEXT</prosody></speak>`; Polly voice for hi-IN is chosen by env POLLY_VOICE_ID (do not hard-code).
