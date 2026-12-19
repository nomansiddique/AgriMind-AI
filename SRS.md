# AgriMind AI — Software Requirements Specification (SRS)

**Grow Smarter. Farm Better.**

| Field | Detail |
|---|---|
| Project | AgriMind AI — an intelligent agriculture assistant for farmers |
| Author / Developer | Noman, BS Artificial Intelligence student, Punjab University College of Information Technology (PUCIT), University of the Punjab, Lahore, Pakistan |
| Live application | https://agrimind-ai-pk.streamlit.app |
| Source code | https://github.com/nomansiddique/AgriMind-AI |
| Domain | agrimindai.me (email alerts are sent from alerts@agrimindai.me; see §8 for a known redirect limitation) |
| Document version | 1.0 — December 2026 |
| Status | Working deployed prototype, actively developed; not a finished commercial product |

> **Honesty note.** This document describes what AgriMind AI actually does today. Accuracy figures are validation-set results from training, not guaranteed field performance. Disease detection is a decision-support aid, **not a lab diagnosis**. Where a feature depends on a third-party service, a quota, or a fallback, that dependency is stated explicitly.

---

## 1. Introduction

### 1.1 Purpose

This Software Requirements Specification defines the purpose, scope, functional and non-functional requirements, architecture, data sources, machine-learning models, limitations, and future work of AgriMind AI. It is written for farmers and farmer-facing organisations evaluating the tool, for fellow students and developers who want to understand or extend it, and for reviewers at community events such as DevFest who need an accurate picture of what has been built.

### 1.2 Problem statement

Smallholder farmers routinely make time-sensitive decisions — Is this leaf diseased? Should I spray today? When do I irrigate? What is today's market rate? Will rain damage my ripe crop? — with limited access to an agriculture expert, often in a language other than English, and often on a low-end phone. AgriMind AI brings practical answers to those questions into one free, mobile-friendly web application, in the farmer's own language, with voice support for users who prefer speaking and listening over typing and reading.

### 1.3 Scope

AgriMind AI is a single web application with ten pages:

1. Dashboard
2. AI Assistant
3. Crop Disease Detection
4. Crop Guide
5. Weather Insights
6. Spray & Irrigation Advisor
7. Fertilizer Guide
8. Market & Profit
9. Farming Calendar
10. Harvest Alerts

In addition, a floating **Kisan Dost** ("Farmer's Friend") chat assistant is available across the app, and Correct/Incorrect feedback can be submitted on disease and Q&A results.

In scope: crop-disease photo classification for wheat and maize; a conversational farming assistant; step-by-step guides for seven crops; city weather with farming warnings; spray and irrigation advice derived from the forecast; fertilizer estimation; a profit calculator with a live mandi (market) rate; a sowing-date-based farming calendar; and email alerts ahead of weather that threatens a near harvest.

Out of scope (today): e-commerce or input purchasing; payments; user accounts and login; satellite imagery; soil-sensor or IoT integration; guaranteed yield prediction; and any form of certified agronomic or laboratory diagnosis. Items planned for the future are listed in §9 and must not be read as current features.

### 1.4 Definitions

| Term | Meaning |
|---|---|
| Mandi | A wholesale agricultural produce market; "mandi rate" is the prevailing market price. |
| Maund | A South Asian unit of mass (≈ 37.3 kg in Pakistan) commonly used for crop yield and price. |
| Kisan Dost | "Farmer's Friend" — the name and persona of AgriMind AI's assistant. |
| Validation accuracy | Accuracy measured on held-out images during training. It is not a promise of accuracy on real field photographs. |
| RLS | Row Level Security in Supabase/Postgres, used here to make public tables insert-only. |
| TTS / STT | Text-to-speech / speech-to-text (speech recognition). |

---

## 2. Overall Description

### 2.1 Product perspective

AgriMind AI is a standalone Streamlit web application deployed on Streamlit Community Cloud. It is not a native mobile app and requires no installation: a farmer opens the link in a phone or computer browser. The application combines three kinds of intelligence:

- **Trained models owned by the project** — MobileNetV2 image classifiers for wheat and maize leaf disease, running inside the app.
- **A large language model** — Google Gemini, used for open-ended farming questions and as a second, vision-based opinion on leaf photos, with a built-in offline knowledge base as backup when Gemini is unavailable.
- **Live external data** — weather forecasts and mandi rates fetched at request time, always shown with their source.

### 2.2 User classes

| User | Needs | Typical use |
|---|---|---|
| Smallholder farmer (primary) | Simple language, voice, fast answers on a phone | Photograph a leaf, ask a question by voice, check weather before spraying, register a harvest alert |
| Farmer family member / helper | Same as above, often the phone owner | Operate the app on behalf of an elder farmer |
| Agriculture student / extension worker | Explainable outputs, honest accuracy figures | Demonstrate AI-assisted advisory; compare model output with field observation |
| Developer / reviewer | Architecture, data sources, limitations | Evaluate the project, reproduce training, contribute |

There are no accounts, roles, or permissions inside the app. Anyone with the link can use every feature. The only personal data collected is what a user voluntarily submits: an email address, city, crop, and harvest date for alerts, and optional Correct/Incorrect feedback.

### 2.3 Operating environment

- Any modern web browser on Android, iOS, or desktop; designed mobile-first with large fonts and touch targets.
- Internet connection required (the app, weather, mandi rates, Gemini, and voice services are all online).
- Server side: Python on Streamlit Community Cloud; a scheduled GitHub Actions job for daily alert checks.

### 2.4 Assumptions and dependencies

1. The user can take or upload a reasonably clear, close-up leaf photograph. Disease detection quality depends heavily on photo quality.
2. City names entered for weather and alerts can be resolved to a location by the weather provider's geocoding.
3. Third-party services (Gemini, ElevenLabs, Open-Meteo, MET Norway, the mandi-rate source, Supabase, Resend) are reachable and within quota. Each dependency has a defined fallback or an honest error message (§3, §4).
4. Fertilizer, calendar, and profit figures are planning estimates based on standard practice and user-entered numbers — not soil-test results or guaranteed outcomes.
5. Email alerts depend on the user entering a correct, monitored email address; the app cannot confirm inbox delivery.

---

## 3. Functional Requirements

Requirements are numbered FR-1 … FR-11 by feature. "Shall" denotes behaviour present in the deployed app.

### FR-1 Dashboard

- FR-1.1 The app shall open on a dashboard greeting the farmer, with the tagline "Grow Smarter. Farm Better."
- FR-1.2 The dashboard shall show current weather summary cards (temperature, humidity, rain chance, wind) for the user's selected city.
- FR-1.3 The dashboard shall provide quick-action shortcuts to the most-used features (scan a crop, ask the AI assistant, explore the crop guide, harvest alerts).
- FR-1.4 Navigation to all ten pages shall be available from a sidebar menu, labelled in the selected UI language.

### FR-2 AI Assistant (Kisan Dost)

- FR-2.1 The user shall be able to ask a farming question by typing, in any supported language.
- FR-2.2 Answers shall be generated by the Gemini API under a "Kisan Dost" system prompt: friendly, simple language, practical farming advice, and a reminder to confirm chemical use with an expert and the product label.
- FR-2.3 If Gemini is unavailable (quota exhausted, model unavailable, network error), the app shall answer from a built-in farming knowledge base covering common topics, and shall tell the user that a backup answer is being shown rather than failing silently.
- FR-2.4 The assistant shall offer suggested starter questions so a first-time user does not face a blank box.
- FR-2.5 The user shall be able to submit Correct/Incorrect feedback on an answer (see FR-11).

### FR-3 Crop Disease Detection

- FR-3.1 The user shall select a crop (Wheat or Maize) and upload a leaf photograph. Upload is the supported route; the app does not depend on in-browser camera permission, which is unreliable on many phones.
- FR-3.2 The app shall classify the photo with the project's own trained MobileNetV2 model for the selected crop (§7) and display the predicted class with per-class confidence percentages.
- FR-3.3 For each result the app shall show plain-language advice: what the condition is, suggested solution steps, prevention, and suggested follow-up questions for the assistant.
- FR-3.4 When available, a Gemini vision opinion on the same photo shall be shown alongside the trained model's result, clearly labelled as a second opinion.
- FR-3.5 Every result shall carry the disclaimer that this is not a lab diagnosis and that spraying decisions should be confirmed with an agriculture expert and the product label dose.
- FR-3.6 The user shall be able to submit Correct/Incorrect feedback, including the correct label if known (FR-11).

### FR-4 Crop Guide

- FR-4.1 The guide shall cover seven crops: wheat, rice, maize, cotton, tomato, potato, and onion.
- FR-4.2 For each crop the guide shall present a step-by-step procedure: land preparation, seed quantity, sowing, first irrigation, fertilizer, crop care, and harvest.
- FR-4.3 Guide content shall be presented in the selected UI language where a translation exists, falling back to English rather than showing nothing (§8).

### FR-5 Weather Insights

- FR-5.1 The user shall enter or select a city and receive current conditions and forecast from Open-Meteo, with MET Norway as an automatic backup provider.
- FR-5.2 Weather shall be translated into farming-relevant warnings (for example rain, heat, or wind that affects spraying, irrigation, or harvest), not shown as raw numbers alone.
- FR-5.3 If weather cannot be loaded, the app shall say so plainly instead of displaying stale or invented data.

### FR-6 Spray & Irrigation Advisor

- FR-6.1 Based on the selected city's forecast, the advisor shall indicate whether conditions are suitable for spraying (considering rain chance and wind) and give a reason.
- FR-6.2 The advisor shall give irrigation guidance derived from forecast rainfall and conditions, again with a stated reason.
- FR-6.3 Advice shall be framed as guidance to check against field conditions, not as an instruction that overrides the farmer's judgement.

### FR-7 Fertilizer Guide

- FR-7.1 The user shall enter land size (acres) and soil condition.
- FR-7.2 The app shall estimate DAP and Urea quantities for that area and condition.
- FR-7.3 The estimate shall be labelled as a general guide; a soil test and local extension advice take precedence.

### FR-8 Market & Profit

- FR-8.1 The app shall fetch and display a live mandi rate (source: Kisan Ka Pakistan), shown together with its source and date so the farmer can judge freshness.
- FR-8.2 The user shall enter acres, expected yield (maund per acre), price per maund, and costs.
- FR-8.3 The app shall compute revenue, total cost, profit, and break-even yield.
- FR-8.4 If the live rate cannot be fetched, the calculator shall still work with a user-entered price, and the missing rate shall be disclosed.

### FR-9 Farming Calendar

- FR-9.1 The user shall enter a sowing date.
- FR-9.2 The app shall generate a dated schedule from sowing: irrigation, urea application, rust checks, and harvest, and shall highlight the next upcoming task relative to today.

### FR-10 Harvest Alerts

- FR-10.1 The user shall register an email address, city, crop, and expected harvest date. Registrations are stored in Supabase.
- FR-10.2 A scheduled worker (GitHub Actions, daily at 07:00 Pakistan time) shall check each registered city's forecast against its harvest date.
- FR-10.3 When forecast weather threatens a near harvest (high risk), the worker shall email the farmer a warning via Resend, sent from alerts@agrimindai.me.
- FR-10.4 Past harvest dates shall be skipped; no email is sent when risk is not high, to avoid alarm fatigue.

### FR-11 Voice, Languages, Floating Chat, and Feedback

- FR-11.1 **Voice Q&A.** The user shall be able to ask by speaking (speech recognition transcribes the question) and listen to the answer. Speech output uses ElevenLabs text-to-speech with a per-language voice where available, falling back to gTTS.
- FR-11.2 **Languages.** The interface shall be available in five languages: English (default), Urdu, Pakistani Punjabi in Shahmukhi script, Hindi, and Punjabi in Gurmukhi script. Pakistani Punjabi is deliberately provided in Shahmukhi — the script Pakistani Punjabi readers actually read — and is not substituted with Gurmukhi or Hindi.
- FR-11.3 **Language detection.** The assistant shall detect the language/script of a typed or spoken question and reply in the same language where supported.
- FR-11.4 **Floating Kisan Dost chat.** A floating chat entry point shall be available across pages so the farmer can ask a question without losing their place.
- FR-11.5 **Feedback.** Correct/Incorrect feedback on disease results and assistant answers shall be saved to Supabase so the app can improve from real usage. Feedback submission is insert-only from the app (FR/NFR §4.4).

---

## 4. Non-Functional Requirements

### 4.1 Performance and availability

- NFR-1.1 Pages that need no external call (guides, calculators, calendar) shall respond immediately after load.
- NFR-1.2 Disease classification runs in-app with TensorFlow/Keras; the first prediction after a cold start may be slower while the model loads.
- NFR-1.3 External calls (weather, mandi rate, Gemini, ElevenLabs) shall have timeouts and fallbacks so one slow or failing provider does not hang the whole app.
- NFR-1.4 The app is hosted on Streamlit Community Cloud's free tier; cold starts after inactivity and platform limits are accepted constraints of a student prototype, not hidden.

### 4.2 Usability and accessibility

- NFR-2.1 Mobile-first layout, large readable fonts, high-contrast light theme, and icon-plus-text menu labels for low-literacy users.
- NFR-2.2 Simple language throughout; technical terms are explained where they appear.
- NFR-2.3 Voice input and output are first-class, not an afterthought, for users who prefer speaking and listening.
- NFR-2.4 No sign-up wall: every feature works without an account.

### 4.3 Honesty and safety

- NFR-3.1 Accuracy figures shall always be labelled as validation accuracy, with dataset size and class list (§7). The app shall never claim field or laboratory accuracy it has not measured.
- NFR-3.2 Disease results, fertilizer estimates, and spray advice shall carry "confirm with an expert / follow the label" guidance. The app shall not present a specific chemical dose as a prescription.
- NFR-3.3 Live data (weather, mandi rate) shall be shown with source and, for rates, date. Stale or fallback data shall be labelled as such; the app shall never fabricate a rate, forecast, or answer and present it as live.
- NFR-3.4 When Gemini is unavailable and a backup knowledge-base answer is shown, that substitution shall be disclosed to the user.
- NFR-3.5 Gemini-generated content shall be framed as general guidance. It is a language model, not an agronomist, and can be wrong.

### 4.4 Security and privacy

- NFR-4.1 API keys and secrets (Gemini, ElevenLabs, Supabase secret key, Resend) shall live only in environment variables / platform secrets — never in code, chat, or the public GitHub repository.
- NFR-4.2 Supabase tables for feedback and alerts use Row Level Security with insert-only policies for the public (anon) role: the app can add records but cannot read, update, or delete them. Reading alert registrations is done server-side by the scheduled worker using a secret key.
- NFR-4.3 Personal data is minimal by design: only the email, city, crop, and harvest date a user submits for alerts, and optional feedback. No tracking accounts, no sale of data.
- NFR-4.4 Uploaded leaf photos are processed for classification and are not published.

### 4.5 Maintainability and portability

- NFR-5.1 Business logic is separated from UI: `agrimind_core.py` holds weather, advice, calculators, language/voice handling, model inference, and integrations; `app.py` holds the Streamlit interface. A Gradio/Colab variant exists for experimentation.
- NFR-5.2 The app shall run locally with `pip install -r requirements.txt` followed by `streamlit run app.py`, with keys supplied via environment.
- NFR-5.3 Training notebooks are kept in the repository so models can be retrained and audited.

---

## 5. System Architecture

### 5.1 Technology stack

| Layer | Technology |
|---|---|
| Language | Python |
| Web UI | Streamlit (deployed on Streamlit Community Cloud) |
| ML inference / training | TensorFlow / Keras (MobileNetV2 transfer learning), NumPy, Pillow |
| Conversational AI | Google Gemini API, with a built-in knowledge-base fallback |
| Voice | ElevenLabs TTS (per-language voices), gTTS fallback; SpeechRecognition for speech-to-text |
| Weather | Open-Meteo (primary), MET Norway (backup) — free, no API key |
| Mandi rates | Kisan Ka Pakistan (live rate with source and date) |
| Database | Supabase (Postgres) with Row Level Security, insert-only public policies |
| Email | Resend, sender alerts@agrimindai.me (domain agrimindai.me) |
| Scheduling | GitHub Actions (daily 07:00 PKT alert worker) |
| Training data | Kaggle datasets (§6), training in Google Colab notebooks |

Python dependencies (`requirements.txt`): `streamlit`, `Pillow`, `requests`, `SpeechRecognition`, `gTTS`, `tensorflow-cpu`, `numpy`. Gemini, ElevenLabs, Supabase, and Resend are called over HTTPS with `requests`, keeping the dependency footprint small.

### 5.2 Components

- **`app.py`** — Streamlit UI: sidebar navigation across the ten pages, five-language interface strings, dashboard, forms, result cards, floating Kisan Dost chat.
- **`agrimind_core.py`** — all logic: weather fetching and farming warnings, spray/irrigation rules, fertilizer and profit calculators, crop calendar, crop-guide and disease-advice content, built-in chatbot knowledge base, Gemini calls, language detection, TTS/STT, mandi-rate fetching, Supabase feedback/alert inserts, and MobileNetV2 model loading and prediction.
- **Trained model files** — `agrimind_wheat_model.keras` and `agrimind_maize_model.keras`, loaded by the core module.
- **`alert_worker.py`** — standalone daily worker: reads alert registrations from Supabase with a secret key, evaluates harvest weather risk per city, and sends warning email via Resend.
- **`.github/workflows/daily-alerts.yml`** — GitHub Actions schedule (02:00 UTC = 07:00 PKT) that runs the alert worker; also supports a manual test-email run.
- **Training notebooks** — Colab notebooks for the wheat model, maize model, and the planned all-crops model (§9).

### 5.3 Architecture and data flow

```
                        ┌─────────────────────────────────────────────┐
   Farmer (phone /      │        Streamlit app (Community Cloud)      │
   computer browser) ──▶│  app.py  ──▶  agrimind_core.py              │
        ▲               │     │              │                        │
        │  pages,       │     │              ├─▶ MobileNetV2 models   │
        │  voice,       │     │              │    (wheat / maize)     │
        │  results      │     │              ├─▶ Gemini API (Q&A,     │
        └───────────────│     │              │    leaf second opinion)│
                        │     │              ├─▶ Built-in knowledge   │
                        │     │              │    base (fallback)     │
                        │     │              ├─▶ Open-Meteo /         │
                        │     │              │    MET Norway (weather)│
                        │     │              ├─▶ Kisan Ka Pakistan    │
                        │     │              │    (live mandi rate)   │
                        │     │              ├─▶ ElevenLabs TTS /     │
                        │     │              │    gTTS + speech recog.│
                        │     │              └─▶ Supabase (insert-only│
                        │     │                   feedback + alerts)  │
                        └─────────────────────────────────────────────┘
                                              │
                        ┌─────────────────────▼───────────────────────┐
                        │  GitHub Actions — daily 07:00 PKT           │
                        │  alert_worker.py                            │
                        │    reads alerts (Supabase secret key)       │
                        │    checks forecast risk per city           │
                        │    emails warning via Resend               │
                        │    from alerts@agrimindai.me                │
                        └─────────────────────┬───────────────────────┘
                                              ▼
                                     Farmer's email inbox
```

Typical flows:

1. **Disease check:** photo upload → core module preprocesses image → selected crop's MobileNetV2 model returns class probabilities → advice text for the top class + optional Gemini vision opinion → result card with disclaimer → optional feedback insert to Supabase.
2. **Question:** typed/spoken question → language detection → Gemini answer (or knowledge-base fallback, disclosed) → optional ElevenLabs/gTTS audio → optional feedback insert.
3. **Harvest alert:** registration insert to Supabase → next 07:00 PKT worker run reads registrations → forecast risk check → Resend email only if risk is high.

---

## 6. Data Sources

| Data | Source | Notes |
|---|---|---|
| Wheat leaf training images | Kaggle dataset by shamimkabirkazim — 3,782 photos | Classes in §7; validation split used for the reported accuracy |
| Maize leaf training images | PlantVillage corn subset (via Kaggle) | 4 classes in §7; controlled-condition leaf photos, see §8 |
| Weather forecast | Open-Meteo; MET Norway backup | Free APIs, no key; city geocoding included |
| Mandi (market) rate | Kisan Ka Pakistan | Displayed with source and date; calculator works without it |
| Conversational answers | Google Gemini API | Fallback: built-in knowledge base in `agrimind_core.py` |
| Crop-guide / disease-advice text | Written into `agrimind_core.py` from standard agronomic practice | General guidance, not a substitute for local extension advice |
| Feedback & alert registrations | User-submitted, stored in Supabase Postgres | Insert-only from the app (RLS) |

No dataset is presented as something it is not: PlantVillage images are largely single leaves photographed under controlled conditions, and the wheat set, while larger, is still a curated dataset — neither is a field trial (§8).

---

## 7. Models and Accuracy

Both disease models use transfer learning with a MobileNetV2 backbone (TensorFlow/Keras), fine-tuned in Google Colab and shipped as `.keras` files loaded by the app.

| Model | Classes | Training data | Validation accuracy | Status |
|---|---|---|---|---|
| Wheat | 5 — Healthy, Yellow Rust, Brown Rust, Loose Smut, Septoria | Kaggle (shamimkabirkazim), 3,782 leaf photos | **91.7%** | Live in app |
| Maize | 4 — Healthy, Common Rust, Northern Leaf Blight, Gray Leaf Spot | PlantVillage corn subset | **93.3%** | Live in app |

How to read these numbers, honestly:

- They are **validation accuracies** on held-out images from the same datasets the models trained on. They are not measurements on farmers' field photographs, and real-world accuracy will be lower, especially with poor lighting, cluttered backgrounds, mixed infections, or diseases outside the class list.
- The maize model has no fall-armyworm class; pest damage is out of scope for it.
- A class outside the list cannot be predicted — the model will choose the closest known class, which is one more reason every result carries the expert-confirmation disclaimer and a feedback option.
- A Gemini vision opinion is shown alongside when available. Agreement between the two increases confidence; disagreement is a signal to ask an expert, and the UI presents both rather than hiding the conflict.
- Feedback collected through the app (Correct/Incorrect, with the correct label) is the intended path toward measuring and improving real-world performance.

---

## 8. Limitations

1. **Not a lab diagnosis.** Disease detection is decision support. Confirm before spraying; follow the product label dose.
2. **Validation ≠ field accuracy.** See §7. No field-photo trial has been run yet (§9).
3. **Two crops for disease detection.** Only wheat and maize have trained models. Other crops in the guide (rice, cotton, tomato, potato, onion) have guides and assistant support, but no photo diagnosis.
4. **Photo quality matters.** Blurry, distant, or whole-plant photos degrade results. Upload is the supported route because in-browser camera access is unreliable on many phones.
5. **Third-party quotas.** Gemini and ElevenLabs are quota-limited services. When Gemini quota is exhausted or a model name is unavailable, the app falls back to the built-in knowledge base and says so; voice falls back from ElevenLabs to gTTS. Fallback answers are narrower than Gemini answers.
6. **Translation depth varies.** The interface is translated into all five languages, but some long-form content (parts of crop-guide and advice bodies) may fall back to English in Hindi and Gurmukhi while translations are completed. Urdu and Pakistani Punjabi (Shahmukhi) are the most complete after English.
7. **Domain redirect HTTPS warning.** The short domain agrimindai.me currently redirects via the registrar, and that redirect does not present a valid HTTPS certificate, so browsers may show a security warning on the short domain. The canonical, safe address is https://agrimind-ai-pk.streamlit.app. Email sending from alerts@agrimindai.me is verified through Resend and is unaffected; the limitation is only the web redirect, and a fix is planned (§9).
8. **Estimates, not guarantees.** Fertilizer quantities, calendar dates, spray/irrigation advice, and profit figures are planning estimates from standard practice, forecasts, and user inputs. Weather forecasts and mandi rates change; rates are shown with source and date for this reason.
9. **Free-tier hosting.** Streamlit Community Cloud can cold-start after inactivity, and the daily alert job depends on GitHub Actions scheduling. Alerts are email-only; there is no SMS or WhatsApp delivery yet, and delivery to a mistyped or unmonitored inbox cannot be detected.
10. **No accounts or history.** Without login, the app does not remember a farmer's fields, past diagnoses, or preferences between visits.

---

## 9. Future Work

Planned, in rough priority order. None of the following is a current feature:

1. **All-crops disease model.** A training notebook (`AgriMind_AllCrops_Training.ipynb`) is prepared for a 38-class, 14-crop model (PlantVillage-based; wheat stays on its dedicated model, and rice/cotton/onion are not in that dataset). It awaits a full Colab training run and evaluation before anything is claimed or shipped.
2. **Field-photo pilot.** Collect real field photographs with farmer consent, measure true field accuracy per crop, and use app feedback data to retrain and to publish honest field figures alongside validation figures.
3. **Domain HTTPS fix.** Replace the registrar redirect for agrimindai.me with a certificate-backed redirect so the short domain is safe to share.
4. **WhatsApp channel.** Let farmers ask questions, send leaf photos, and receive harvest alerts on WhatsApp — the channel many farmers already use daily — subject to WhatsApp Business Platform requirements.
5. **Satellite NDVI.** Add field-level vegetation-health indication from satellite imagery (NDVI) to complement leaf-level diagnosis, with clear explanation of its resolution limits for small plots.
6. **PWA / mobile app.** Package the experience as an installable Progressive Web App first (offline guide content, home-screen icon, camera capture), and evaluate a native app only if the pilot justifies it.
7. **Deeper localisation.** Complete Hindi and Gurmukhi long-form translations; continue improving Shahmukhi Punjabi voice quality.
8. **Accounts and field history** (only if farmers ask for it), so diagnoses, calendars, and alerts can be tied to a farmer's own fields — with the same minimal-data, insert-only-by-default privacy posture.

---

## Appendix A — Repository map

| Path | Contents |
|---|---|
| `app.py` | Streamlit user interface (ten pages, five languages, floating chat) |
| `agrimind_core.py` | Core logic: weather, advice, calculators, calendar, guides, Gemini, voice, mandi rates, Supabase inserts, model inference |
| `agrimind_wheat_model.keras` / `agrimind_maize_model.keras` | Trained MobileNetV2 disease models |
| `alert_worker.py` | Daily harvest-alert email worker |
| `.github/workflows/daily-alerts.yml` | GitHub Actions schedule (07:00 PKT) |
| `supabase_schema.sql` | Feedback and alerts tables with insert-only RLS policies |
| `AgriMind_Training*.ipynb`, `AgriMind_Maize_Training.ipynb`, `AgriMind_AllCrops_Training.ipynb` | Model training notebooks (Google Colab) |
| `requirements.txt` | Python dependencies |
| `README.md` | Project overview and deployment steps |

## Appendix B — References

- Live app: https://agrimind-ai-pk.streamlit.app
- Source: https://github.com/nomansiddique/AgriMind-AI
- Open-Meteo weather API; MET Norway weather API
- PlantVillage dataset (maize classes); Kaggle wheat leaf dataset by shamimkabirkazim (3,782 photos)
- MobileNetV2 (Sandler et al., 2018) via TensorFlow/Keras transfer learning
- Google Gemini API; ElevenLabs TTS; gTTS; Supabase; Resend; GitHub Actions; Streamlit

---

*AgriMind AI is a student-built, working prototype by Noman (BS AI, PUCIT, Lahore), shared in the spirit of learning in public: real models, real data sources, honest numbers, and clear limits. Feedback — especially Correct/Incorrect reports from real fields — is the most valuable contribution.*
