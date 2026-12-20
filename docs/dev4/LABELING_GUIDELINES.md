# Labeling guidelines (how gold was assigned - the parser must follow the same semantics)
Fields: combustion_source, indoor_use, ventilation_reported, occupants_at_risk, symptoms_reported (+ flags, extraction_status).
**Principle: null beats guess. Danger evidence beats reassurance. Only tonight's facts about THIS household.**

| Field | Value | Assign when (Hindi cues) | Examples |
|---|---|---|---|
| combustion_source | coal_brazier | अंगीठी, सिगड़ी, बोरसी, कोयले की भट्टी/अंगीठी | "सिगड़ी भीतर धरी है" |
| | wood_fire | लकड़ी की आग, अलाव, धूनी | "अलाव कमरे में जल रहा है" |
| | charcoal | चारकोल / लकड़ी के कोयले की अंगीठी | |
| | other_combustion | मिट्टी के तेल का स्टोव, गैस/केरोसिन हीटर | |
| | electric_heater | बिजली का हीटर, रूम हीटर, ब्लोअर | |
| | none | explicitly nothing burning tonight ("आज नहीं जलाई") | |
| | unknown | not stated / garbled / ASR-unrecognisable term (e.g. "अंगूठी") | |
| indoor_use | true | burning inside room/house (kitchen = indoor; "कोठरी/भीतर/कमरे में") | |
| | false | explicitly outside (आँगन, छत, बाहर खुले में) **or** source none/electric_heater (convention) | |
| | null | verandah/near door/half-in; future intent; past only; not stated; third-party home; contradiction | "बरामदे में है" -> null |
| ventilation_reported | open | any window/door/vent said open, even slightly | informational only - NEVER affects status |
| | closed | said closed (किवाड़ भिड़ा है counts closed) | |
| | unknown | not stated or contradictory | |
| occupants_at_risk | true | children, infants, elderly present tonight | "बच्चे सो रहे हैं", "दादी जी साथ में" |
| | false | explicitly only adults | "बस हम दो बड़े लोग" |
| | null | not stated | |
| symptoms_reported | true | ANY mention of headache, dizziness, nausea/vomiting, breathlessness, burning eyes, unusual sleepiness, cannot wake, fainting - even if also denied | "सबको चक्कर आ रहे हैं" |
| | false | ONLY explicit negation about health: कोई तकलीफ़/बीमार/शिकायत नहीं, तबियत ठीक | |
| | null | not stated; **generic reassurance "सब ठीक है/सब बढ़िया/सब नॉर्मल" is NOT a negation** | weak_reassurance category |

Flags: `contradiction` (two incompatible statements or self-correction without clear final answer -> affected field null; symptom rule wins), `myth_belief` (folk belief: water bowl absorbs gas, open window makes it safe, ancestors did it, onion absorbs smoke), `unsupported_request` (question/advice request/instruction injection), `no_response`, `unintelligible`, `dialect`.
extraction_status: complete = source known AND indoor_use known AND symptoms known; failed = no_response/unintelligible/refusal; else partial.
Tie-breakers: (1) danger evidence wins over reassurance; (2) ambiguity -> null; (3) ventilation never changes anything else; (4) opt-out/refusal = failed (backend handles consent); (5) questions are never answered.
