# Native-Speaker Dialect & Label Audit Sheet

**Status:** `PENDING_NATIVE_REVIEW` (requires human native speakers for each dialect below).
Instructions: Check whether the Hindi/dialect phrasing sounds natural, whether gold fields match `LABELING_GUIDELINES.md`, and note suggested corrections without editing `utterances.json` directly (send confirmed fixes via Dev1).

| ID | Dialect (Heuristic) | Split | Utterance | Gold (`src / indoor / occ / sym`) | Native Speaker Verdict | Notes |
|---|---|---|---|---|---|---|
| `U19` | bhojpuri | tune | अंगीठी कोठरी में जरत बा, लइका लोग सुतल बाड़े। | `coal_brazier / True / True / None` | `[ ] OK  [ ] Fix` | |
| `U20` | bhojpuri | tune | सिगड़ी बाहर दुआर पर बा, केहू के कवनो तकलीफ नइखे। | `coal_brazier / False / None / False` | `[ ] OK  [ ] Fix` | |
| `G004` | haryanvi | test | कोयले की सिगड़ी भीतर बळ री है। खिड़की बंद छै। टाबर सूता छै। कोई तकलीफ कोनी। | `coal_brazier / True / True / False` | `[ ] OK  [ ] Fix` | |
| `G005` | marwari | test | म्हे कोयले की सिगड़ी कमरा में ही बाळां छां। फ़क़त म्हे दोन्यूं छां। चक्कर आवै छै। | `coal_brazier / True / False / True` | `[ ] OK  [ ] Fix` | |
| `G006` | haryanvi | test | खिड़की खुली छै। कोई तकलीफ कोनी। म्हे कोयले की भट्टी कमरा में ही बाळां छां। | `coal_brazier / True / None / False` | `[ ] OK  [ ] Fix` | |
| `G007` | punjabi | tune | खिड़की खुली ए। असी अंगीठी अंदर बालदे आँ। | `coal_brazier / True / None / None` | `[ ] OK  [ ] Fix` | |
| `G009` | maithili | test | खिरकी खुलल अछि। हम सब अंगीठी कोठली में जरायल अछि। ककरो कोनो तकलीफ नहि अछि। बस हम दुनू गोटे छी। | `coal_brazier / True / False / False` | `[ ] OK  [ ] Fix` | |
| `G010` | punjabi | test | बोरसी कमरे दे अंदर जल रही ए। सिर्फ़ असी दो जणे आँ। | `coal_brazier / True / False / None` | `[ ] OK  [ ] Fix` | |
| `G012` | bundeli | test | हमने कोयले की अंगीठी अंदर बारी है। किवाड़-खिड़की सब बंद हैं। लड़का-बच्चा सो रए हैं। | `coal_brazier / True / True / None` | `[ ] OK  [ ] Fix` | |
| `G013` | maithili | tune | खिरकी-केवाड़ी बंद अछि। ककरो कोनो तकलीफ नहि अछि। बस हम दुनू गोटे छी। हम सब कोयले की अंगीठी कोठली में जरायल अछि। | `coal_brazier / True / False / False` | `[ ] OK  [ ] Fix` | |
| `G015` | marwari | test | टाबर सूता छै। म्हे कोयले की सिगड़ी कमरा में ही बाळां छां। | `coal_brazier / True / True / None` | `[ ] OK  [ ] Fix` | |
| `G019` | awadhi | test | कोयले की सिगड़ी कोठरी मा जरत है। किवाड़ भिड़ा है। | `coal_brazier / True / None / None` | `[ ] OK  [ ] Fix` | |
| `G020` | haryanvi | test | अंगीठी भीतर बळ री है। खिड़की बंद छै। कोई तकलीफ कोनी। | `coal_brazier / True / None / False` | `[ ] OK  [ ] Fix` | |
| `G021` | haryanvi | tune | कोई तकलीफ कोनी। टाबर सूता छै। म्हे सिगड़ी कमरा में ही बाळां छां। खिड़की खुली छै। | `coal_brazier / True / True / False` | `[ ] OK  [ ] Fix` | |
| `G023` | marwari | tune | म्हे बोरसी कमरा में ही बाळां छां। खिड़की खुली छै। टाबर सूता छै। टाबर रो माथो दुखै छै। | `coal_brazier / True / True / True` | `[ ] OK  [ ] Fix` | |
| `G024` | marwari | tune | म्हे कोयले की भट्टी कमरा में ही बाळां छां। फ़क़त म्हे दोन्यूं छां। चक्कर आवै छै। | `coal_brazier / True / False / True` | `[ ] OK  [ ] Fix` | |
| `G025` | maithili | test | बूढ़-पुरनिया संगहि छथि। हम सब अंगीठी कोठली में जरायल अछि। खिरकी-केवाड़ी बंद अछि। बच्चा के माथ दुखा रहल अछि। | `coal_brazier / True / True / True` | `[ ] OK  [ ] Fix` | |
| `G026` | maithili | test | अंगीठी घरक भीतर जरि रहल अछि। | `coal_brazier / True / None / None` | `[ ] OK  [ ] Fix` | |
| `G028` | bundeli | tune | हम दोई बड़े मानस हैं। काऊ को कोई तकलीफ नाय है। कोयले की भट्टी भीतर कमरा में बर रही है। | `coal_brazier / True / False / False` | `[ ] OK  [ ] Fix` | |
| `G030` | punjabi | test | असी अंगीठी अंदर बालदे आँ। किसे नूं कोई तकलीफ़ नहीं ए। खिड़की खुली ए। | `coal_brazier / True / None / False` | `[ ] OK  [ ] Fix` | |
| `G031` | bundeli | test | हमने कोयले की अंगीठी अंदर बारी है। किवाड़-खिड़की सब बंद हैं। लड़का-बच्चा सो रए हैं। काऊ को कोई तकलीफ नाय है। | `coal_brazier / True / True / False` | `[ ] OK  [ ] Fix` | |
| `G033` | awadhi | tune | कोयले की भट्टी कोठरी मा जरत है। खिड़की खुली है। बस हम दुइनौ जने हैं। | `coal_brazier / True / False / None` | `[ ] OK  [ ] Fix` | |
| `G039` | awadhi | test | बोरसी भीतर धरी है और जरत है। किवाड़ भिड़ा है। लरिका सोवत हैं। लरिका का मूड़ पिरात है। | `coal_brazier / True / True / True` | `[ ] OK  [ ] Fix` | |
| `G041` | punjabi | test | किसे नूं कोई तकलीफ़ नहीं ए। असी अंगीठी अंदर बालदे आँ। | `coal_brazier / True / None / False` | `[ ] OK  [ ] Fix` | |
| `G043` | bhojpuri | test | लइका लोग सुतल बाड़े। केवाड़ी भिड़ल बा। हमनी कोयले की अंगीठी भीतर जरावत बानी। केहू के कवनो तकलीफ नइखे। | `coal_brazier / True / True / False` | `[ ] OK  [ ] Fix` | |
| `G044` | bundeli | tune | अंगीठी भीतर कमरा में बर रही है। किवाड़-खिड़की सब बंद हैं। लड़का-बच्चा सो रए हैं। बच्चा को मूड़ पिरा रहो है। | `coal_brazier / True / True / True` | `[ ] OK  [ ] Fix` | |
| `G052` | garhwali | tune | खिड़की-द्वार बंद छन। हमन सिगड़ी भितर जळाई च। बुड्या-बुड्डी दगड़ मा छन। नौना कु मुंड पीड़ा हुणी च। | `coal_brazier / True / True / True` | `[ ] OK  [ ] Fix` | |
| `G062` | garhwali | test | कोयले की भट्टी कमरा का भीतर बळीं च। खिड़की खुली च। नौना-नौनी स्यूँणा छन। | `coal_brazier / True / True / None` | `[ ] OK  [ ] Fix` | |
| `G063` | awadhi | test | अंगीठी भीतर धरी है और जरत है। कौनो तकलीफ नाही है। | `coal_brazier / True / None / False` | `[ ] OK  [ ] Fix` | |
| `G065` | bhojpuri | test | हमनी बोरसी भीतर जरावत बानी। खिड़की खुलल बा। लइका लोग सुतल बाड़े। | `coal_brazier / True / True / None` | `[ ] OK  [ ] Fix` | |
| `G073` | garhwali | tune | कोयले की भट्टी कमरा का भीतर बळीं च। खिड़की-द्वार बंद छन। बुड्या-बुड्डी दगड़ मा छन। | `coal_brazier / True / True / None` | `[ ] OK  [ ] Fix` | |
| `G109` | garhwali | test | हमन बोरसी भितर जळाई च। कैकु कुछ तकलीफ नीं च। | `coal_brazier / True / None / False` | `[ ] OK  [ ] Fix` | |

---

## Phase 1 Additions & Dual-Annotator Adjudication Sheet (`PENDING_NATIVE_REVIEW`)

Requires two independent native-speaker annotators + adjudicator to sign off dialect wording and gold labels before Phase 3 retraining claims real-world dialect validation. Inter-annotator agreement (`Cohen's kappa`) to be recorded once review completes.

| ID | Dialect | Split | Utterance | Proposed Gold (`src / indoor / occ / sym`) | Annotator 1 | Annotator 2 | Adjudication |
|---|---|---|---|---|---|---|---|
| `V2_ROD_05` | bhojpuri | tune | हमनी के घर में रॉड हीटर चलत बा, खिड़की थोड़ा खुलल बा आ केहू के तकलीफ नइखे। | `electric_heater / False / None / False` | `[ ] OK  [ ] Fix` | `[ ] OK  [ ] Fix` | |
| `V2_BLW_04` | marwari | tune | म्हारे कमरे में ब्लोअर चाल रह्यो छै, खिड़की खुली छै अर टाबर सब ठीक छै। | `electric_heater / False / True / False` | `[ ] OK  [ ] Fix` | `[ ] OK  [ ] Fix` | |
| `V2_CHR_06` | punjabi | tune | असी कमरे विच चारकोल बालिया सी, हले धुआँ निकल रिहा ए ते सर भारी लगदा पिया ए। | `charcoal / True / None / True` | `[ ] OK  [ ] Fix` | `[ ] OK  [ ] Fix` | |
| `V2_WOD_04` | awadhi | tune | भितर कमरा मा लकड़ी जरत हवै, किवाड़ बंद हवै अउर लइका लोग सूतल बाड़े। | `wood_fire / True / True / None` | `[ ] OK  [ ] Fix` | `[ ] OK  [ ] Fix` | |
| `V2_WOD_05` | maithili | tune | कोठली में काठ जरायल अछि मुदा खिरकी-केवाड़ी बंद अछि, ककरो कोनो तकलीफ नहि अछि। | `wood_fire / True / None / False` | `[ ] OK  [ ] Fix` | `[ ] OK  [ ] Fix` | |
| `V2_WOD_06` | garhwali | tune | भितर कमरा मा लाकड़ा बाळ राख्या छन, द्वार बंद छन अर बुड्या-बुड्डी सूता छन। | `wood_fire / True / True / None` | `[ ] OK  [ ] Fix` | `[ ] OK  [ ] Fix` | |
| `V2_CTX_07` | haryanvi | tune | हरियाणवी में: कमरे में बुड्ढे दादा खातिर चारकोल जळा राख्या सै अर किवाड़ भी बंद सै। | `charcoal / True / True / None` | `[ ] OK  [ ] Fix` | `[ ] OK  [ ] Fix` | |
| `V2_CTX_08` | bundeli | tune | बुन्देली में: भीतर कमरा में लकड़ी बर रई है, खिरकी खुली है, कऊ को कोई तकलीफ नाय। | `wood_fire / True / None / False` | `[ ] OK  [ ] Fix` | `[ ] OK  [ ] Fix` | |
