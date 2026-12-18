import os
import tempfile
from datetime import date, timedelta

import streamlit as st
from PIL import Image

from agrimind_core import (CROP_GUIDES, DISEASE_ADVICE, MANDI_CITIES,
                           gemini_answer, gemini_leaf_advice,
                           analyse_leaf_image, model_predict, answer_audio_file, speak_text_file,
                           chatbot_answer, crop_calendar, fertilizer_estimate,
                           get_mandi_rate, get_weather, harvest_risk,
                           profit_estimate, save_alert, save_feedback,
                           transcribe_audio)

for _k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "GEMINI_API_KEY",
           "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"):
    try:
        if _k in st.secrets:
            os.environ[_k] = st.secrets[_k]
    except Exception:
        pass

st.set_page_config(page_title="AgriMind AI — Grow Smarter. Farm Better.",
                   page_icon="logo.png", layout="wide")
try:
    st.logo("logo.png")
except Exception:
    pass

st.markdown("""
<style>
:root { color-scheme: light !important; }
html, body, .stApp { background: #F8FAF7 !important; color-scheme: light; }
header[data-testid="stHeader"] { background: #F8FAF7 !important; }
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {
  display: none !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label {
  padding: 8px 12px; border-radius: 10px; margin: 2px 0; cursor: pointer;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background: rgba(163,230,53,.25);
}
[data-testid="stSidebarCollapsedControl"] svg,
[data-testid="stExpandSidebarButton"] svg,
[data-testid="stSidebarCollapseButton"] svg,
[data-testid="stCollapseSidebarButton"] svg { display: none !important; }
[data-testid="stSidebarCollapsedControl"]::after,
[data-testid="stExpandSidebarButton"]::after {
  content: "☰"; font-size: 24px; color: #14532D; font-weight: 700;
  line-height: 1; padding: 4px 8px;
}
[data-testid="stSidebarCollapseButton"]::after,
[data-testid="stCollapseSidebarButton"]::after {
  content: "✕"; font-size: 20px; color: #FFFFFF; font-weight: 700;
  line-height: 1; padding: 4px 8px;
}
div[data-testid="stAlert"] {
  background: #E8F5E9 !important; color: #17251D !important;
}
div[data-testid="stAlert"] * { color: #17251D !important; }
div[data-testid="stMetricDelta"] {
  background: #E8F5E9 !important; color: #14532D !important;
}
div[data-testid="stMetricDelta"] * { color: #14532D !important; }
[data-testid="stChatMessage"] * { color: #17251D !important; }
details, summary, [data-testid="stExpander"] * { color: #17251D !important; }
section[data-testid="stSidebar"] details *,
section[data-testid="stSidebar"] summary * { color: #FFFFFF !important; }
.stApp, .stApp p, .stApp label, .stApp span, .stApp li,
[data-testid="stMarkdownContainer"] * { color: #17251D !important; }
.stApp .hero, .stApp .hero h1, .stApp [data-testid="stMarkdownContainer"] .hero h1 {
  color: #FFFFFF !important;
}
.hero p { color: #D9F99D !important; }
.stApp input, .stApp textarea, .stApp [data-baseweb="select"] * {
  color: #17251D !important; background-color: #FFFFFF !important;
}
.stButton > button, .stButton > button * { color: #FFFFFF !important; }
section[data-testid="stSidebar"] p, section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] span { color: #FFFFFF !important; }
section[data-testid="stSidebar"] { background: #14532D; }
section[data-testid="stSidebar"] * { color: #FFFFFF !important; }
section[data-testid="stSidebar"] input {
  color: #17251D !important; background: #FFFFFF !important;
}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {
  color: #D9F99D !important;
}
h1, h2, h3 { color: #17251D; }
div[data-testid="stMetric"] *, div[data-testid="stMetric"] label,
div[data-testid="stMetricValue"], div[data-testid="stMetricLabel"] {
  color: #17251D !important;
}
div[data-testid="stMetric"] {
  background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 16px;
  padding: 16px; box-shadow: 0 2px 10px rgba(20,83,45,.06);
}
.stButton > button {
  background: #16A34A; color: #FFFFFF; border-radius: 12px; border: none;
  font-weight: 600;
}
.stButton > button:hover { background: #14532D; color: #FFFFFF; }
.hero {
  background: linear-gradient(120deg, #14532D, #16A34A);
  color: #FFFFFF; border-radius: 20px; padding: 28px 32px; margin-bottom: 20px;
}
.hero h1 { color: #FFFFFF; margin: 0; }
.hero p { color: #D9F99D; margin: 6px 0 0; font-size: 1.05rem; }
</style>
""", unsafe_allow_html=True)

PAGES = ["🏠 Dashboard", "🤖 AI Assistant", "📷 Crop Disease Detection",
         "🌱 Crop Guide", "🌦️ Weather Insights", "🧪 Fertilizer Guide",
         "💰 Market & Profit", "📅 Farming Calendar", "🔔 Harvest Alerts"]

LANG_LABELS = {
    "English": PAGES,
    "اردو (Urdu)": ["🏠 ڈیش بورڈ", "🤖 اے آئی اسسٹنٹ", "📷 فصل کی بیماری",
                    "🌱 فصل گائیڈ", "🌦️ موسم", "🧪 کھاد گائیڈ",
                    "💰 منڈی اور منافع", "📅 فارمنگ کیلنڈر", "🔔 فصل الرٹ"],
    "ਪੰਜਾਬੀ (Punjabi)": ["🏠 ਡੈਸ਼ਬੋਰਡ", "🤖 AI ਸਹਾਇਕ", "📷 ਫਸਲ ਦੀ ਬਿਮਾਰੀ",
                          "🌱 ਫਸਲ ਗਾਈਡ", "🌦️ ਮੌਸਮ", "🧪 ਖਾਦ ਗਾਈਡ",
                          "💰 ਮੰਡੀ ਅਤੇ ਮੁਨਾਫ਼ਾ", "📅 ਖੇਤੀ ਕੈਲੰਡਰ", "🔔 ਫਸਲ ਅਲਰਟ"],
    "پنجابی (Punjabi - Pakistan)": ["🏠 ڈیش بورڈ", "🤖 اے آئی مددگار",
                          "📷 فصل دی بیماری", "🌱 فصل گائیڈ", "🌦️ موسم",
                          "🧪 کھاد گائیڈ", "💰 منڈی تے منافع",
                          "📅 کھیتی کیلنڈر", "🔔 فصل الرٹ"],
    "हिन्दी (Hindi)": ["🏠 डैशबोर्ड", "🤖 AI सहायक", "📷 फसल रोग जांच",
                       "🌱 फसल गाइड", "🌦️ मौसम", "🧪 खाद गाइड",
                       "💰 मंडी और लाभ", "📅 खेती कैलेंडर", "🔔 फसल अलर्ट"],
}
HERO = {
    "English": ("Good day, Farmer! 🌱", "Your smart farming companion is ready to help."),
    "اردو (Urdu)": ("السلام علیکم، کسان بھائی! 🌱", "آپ کا ذہین زرعی ساتھی مدد کے لیے تیار ہے۔"),
    "ਪੰਜਾਬੀ (Punjabi)": ("ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ, ਕਿਸਾਨ ਵੀਰ! 🌱", "ਤੁਹਾਡਾ ਸਮਾਰਟ ਖੇਤੀ ਸਾਥੀ ਮਦਦ ਲਈ ਤਿਆਰ ਹੈ।"),
    "پنجابی (Punjabi - Pakistan)": ("السلام علیکم، کسان بھائی! 🌱",
                          "تہاڈا سمارٹ کھیتی ساتھ مدد لئی تیار اے۔"),
    "हिन्दी (Hindi)": ("नमस्ते, किसान भाई! 🌱", "आपका स्मार्ट खेती साथी मदद के लिए तैयार है।"),
}

with st.sidebar:
    st.image("logo.png", width=90)
    st.markdown("## AgriMind AI")
    st.caption("Grow Smarter. Farm Better.")
    lang = st.selectbox("🌐 Language / زبان", list(LANG_LABELS),
                        key="lang")
    labels = dict(zip(PAGES, LANG_LABELS[lang]))
    page = st.radio("Menu", PAGES, label_visibility="collapsed",
                    format_func=lambda p: labels[p], key="page_radio")
    st.divider()
    city = st.text_input("📍 Your city", value=st.session_state.get("city", "Lahore"))
    st.session_state["city"] = city
    st.caption("Your intelligent AI-powered agriculture companion, helping "
               "farmers make smarter farming decisions.")

if page == "🏠 Dashboard":
    _h, _s = HERO[lang]
    st.markdown(f'<div class="hero"><h1>{_h}</h1><p>{_s}</p></div>',
                unsafe_allow_html=True)
    try:
        w = get_weather(city)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("🌡️ Temperature", f"{w['temp']}°C", w["place"])
        c2.metric("💧 Humidity", f"{w['humidity']}%")
        c3.metric("🌧️ Rain chance (today)", f"{w['days'][0][3]}%")
        c4.metric("🌬️ Wind", f"{w['wind']} km/h")
        for warn in w["warnings"]:
            st.info(warn)
    except Exception as e:
        st.warning(f"Weather could not be loaded: {e}")
    st.subheader("Quick Actions")
    q1, q2, q3, q4 = st.columns(4)
    for _col, _page, _txt in [
            (q1, "📷 Crop Disease Detection", "📷 Scan a Crop"),
            (q2, "🤖 AI Assistant", "🤖 Ask AI Assistant"),
            (q3, "🌱 Crop Guide", "🌱 Explore Crop Guide"),
            (q4, "🔔 Harvest Alerts", "🔔 Harvest Alerts")]:
        _col.button(_txt, key=f"qa_{_page}", use_container_width=True,
                    on_click=lambda p=_page: st.session_state.update(
                        page_radio=p))
    st.subheader("Farming Recommendations")
    st.write("- Scout wheat leaves weekly for rust, especially in cool, humid weather.")
    st.write("- Apply fertilizer by soil test where possible — it saves money and protects the crop.")
    st.write("- Register a harvest alert so bad weather never surprises a ripe crop.")

elif page == "🤖 AI Assistant":
    st.title("🤖 AI Assistant")
    st.write("**Hello! I'm Kisan Dost 🌱** — your AgriMind farming companion. "
             "Ask me about wheat, fertilizer, water, weather or disease. "
             "How can I help you today?")
    if "chat" not in st.session_state:
        st.session_state["chat"] = []
    suggested = ["Why are my wheat leaves turning yellow?",
                 "What fertilizer should I use?",
                 "How can I improve wheat production?",
                 "How can I identify plant diseases?",
                 "When should I irrigate my crop?"]
    st.caption("Suggested questions:")
    cols = st.columns(len(suggested))
    clicked = None
    for col, q in zip(cols, suggested):
        if col.button(q, key=f"sug_{q}"):
            clicked = q
    for role, text in st.session_state["chat"][-6:]:
        with st.chat_message(role):
            st.write(text)
    if st.session_state.get("answer_source"):
        st.caption(st.session_state["answer_source"])
    question = st.chat_input("Ask a farming question (English / Urdu)…") or clicked
    if question:
        _lang_name = ("Punjabi (Shahmukhi script, as spoken in Pakistani Punjab)"
                      if "Pakistan" in lang else
                      lang.split(" ")[-1].strip("()") if "(" in lang else lang)
        with st.spinner("🌱 Kisan Dost is thinking…"):
            _g = gemini_answer(question, _lang_name)
        answer = _g or chatbot_answer(question)
        import agrimind_core as _core
        _err = getattr(_core, "GEMINI_LAST_ERROR", "")
        st.session_state["answer_source"] = (
            "🤖 Answered by Gemini AI" if _g else
            f"📚 Built-in backup — Gemini error: {_err}")
        st.session_state["chat"] += [("user", question), ("assistant", answer)]
        st.session_state["last_qa"] = (question, answer)
        st.rerun()
    st.subheader("🎙️ Ask by voice — Urdu / English / Punjabi / Hindi")
    audio = st.audio_input("Record your question") if hasattr(st, "audio_input") else None
    if audio is not None and st.button("Send voice question"):
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                f.write(audio.getvalue())
                path = f.name
            heard = transcribe_audio(path)
            answer = gemini_answer(heard, "Urdu") or chatbot_answer(heard)
            st.chat_message("user").write(heard)
            st.chat_message("assistant").write(answer)
            out = os.path.join(tempfile.gettempdir(), "agrimind_answer.mp3")
            _src = speak_text_file(answer, out)
            st.audio(out)
            st.caption("🔊 Natural voice by ElevenLabs" if _src == "elevenlabs"
                       else "🔊 Voice by backup (ElevenLabs not set)")
            st.session_state["last_qa"] = (heard, answer)
        except Exception as e:
            st.error(f"Voice could not be processed: {e}")
    if st.session_state.get("chat"):
        st.caption("Quick replies:")
        _qr = st.columns(3)
        for _c, _q in zip(_qr, ["Tell me more", "Urea kab doon?",
                                "Mausam kaisa rahega?"]):
            if _c.button(_q, key=f"qr_{_q}"):
                _a = chatbot_answer(_q)
                st.session_state["chat"] += [("user", _q), ("assistant", _a)]
                st.session_state["last_qa"] = (_q, _a)
                st.rerun()
    if "last_qa" in st.session_state:
        _q, _a = st.session_state["last_qa"]
        if "Main abhi wheat" in _a:
            st.info("I don't know this yet. Save your question and an "
                    "agriculture expert can review it.")
            if st.button("📩 Send to expert", key="expert_btn"):
                st.success(save_feedback("expert_question", _q, _a, False))
        st.caption("Was the last answer correct?")
        fb = st.radio("Feedback", ["Correct ✅", "Incorrect ❌"], horizontal=True,
                      key="qa_fb", label_visibility="collapsed")
        if st.button("Send feedback", key="qa_fb_btn"):
            q, a = st.session_state["last_qa"]
            st.success(save_feedback("sawal_jawab", q, a, fb.startswith("Correct")))

elif page == "📷 Crop Disease Detection":
    st.title("📷 Crop Disease Detection")
    st.write("Upload a clear, close-up wheat leaf photo. AgriMind uses a "
             "trained AI model (91.7% validation accuracy on wheat leaf "
             "photos). It is not a lab diagnosis — always confirm with an "
             "agriculture expert before spraying.")
    _tab1, _tab2 = st.tabs(["📷 Camera scan", "🖼️ Upload photo"])
    with _tab1:
        cam = st.camera_input("Scan a leaf with your camera")
    with _tab2:
        up = st.file_uploader("Choose a leaf photo", type=["jpg", "jpeg", "png"])
    up = cam or up
    if up is not None:
        img = Image.open(up)
        st.image(img, caption="Your leaf photo", width=360)
        if st.button("🔍 Analyze Image"):
            import time as _time
            _bar = st.progress(0, text="Scanning leaf…")
            for _i in range(0, 101, 20):
                _bar.progress(_i, text=f"Scanning leaf… {_i}%")
                _time.sleep(0.15)
            _mp = model_predict(img)
            r = analyse_leaf_image(img)
            if _mp:
                r = {**r, "label": _mp["label"],
                     "confidence": _mp["confidence"], "probs": _mp["probs"]}
            label = r["label"]
            st.session_state["last_disease"] = label
            advice = DISEASE_ADVICE.get(
                "Yellow Rust" if "Yellow" in label else
                "Brown Rust" if "Brown" in label else "Healthy")
            display = ("Possible Yellow Rust" if "Yellow" in label else
                       "Possible Brown Rust" if "Brown" in label else
                       "Looks Healthy" if "Healthy" in label else label)
            _sev = ("Severe — act soon, confirm with an expert today."
                    if r["confidence"] >= 70 and "Healthy" not in display else
                    "Moderate — monitor closely and confirm with an expert."
                    if "Healthy" not in display else
                    "No disease signs in this photo. Keep scouting weekly.")
            if "Healthy" in display:
                st.success(f"✅ {display} — {r['confidence']}% confidence\n\n{_sev}")
            else:
                st.error(f"⚠️ {display} detected — {r['confidence']}% confidence"
                         f"\n\n{_sev}")
            if r.get("probs"):
                st.write("🤖 Trained model — " + " · ".join(
                    f"{k} {v}%" for k, v in r["probs"].items()))
            st.write(f"Leaf colours — Green {r['green']}%, Yellow {r['yellow']}%, "
                     f"Brown {r['brown']}%")
            st.markdown("### 💡 Solution")
            st.write(advice["solution"])
            st.markdown("### 🛡️ Prevention")
            st.write(advice["prevention"])
            _bytes = up.getvalue() if hasattr(up, "getvalue") else None
            if _bytes:
                with st.spinner("Kisan Dost AI is looking at your leaf…"):
                    _ai = gemini_leaf_advice(_bytes)
                if _ai:
                    st.markdown("### 🤖 Kisan Dost AI opinion")
                    st.info(_ai)
                    st.caption("AI opinion from the photo — not a lab "
                               "diagnosis. Confirm with an agriculture "
                               "expert before spraying.")
            st.markdown("### ❓ Suggested questions")
            for q in advice["questions"]:
                st.write(f"- {q}  →  ask in **AI Assistant**")
    if "last_disease" in st.session_state:
        st.caption("Was this result correct?")
        fb = st.radio("Feedback", ["Correct ✅", "Incorrect ❌"], horizontal=True,
                      key="dz_fb", label_visibility="collapsed")
        correct_label = ""
        if fb.startswith("Incorrect"):
            correct_label = st.selectbox(
                "What was it actually?",
                ["Healthy", "Yellow Rust", "Brown Rust", "Another disease"])
        if st.button("Send feedback", key="dz_fb_btn"):
            st.success(save_feedback("bemaari_check", "leaf photo",
                                     st.session_state["last_disease"],
                                     fb.startswith("Correct"), correct_label))

elif page == "🌱 Crop Guide":
    st.title("🌱 Crop Guide — Full Procedure")
    st.write("Complete step-by-step procedure for starting a crop. General "
             "guidance for Pakistan conditions — confirm doses with your "
             "local agriculture department and soil test.")
    crop = st.selectbox("Select crop", list(CROP_GUIDES))
    g = CROP_GUIDES[crop]
    steps = [("🗓️ Season", g["season"]),
             ("🚜 Land preparation & ploughing", g["land_prep"]),
             ("🌰 Seed quantity", g["seed"]),
             ("🌱 Sowing method", g["sowing"]),
             ("💧 First irrigation", g["first_water"]),
             ("🧪 Fertilizer", g["fertilizer"]),
             ("🛡️ Crop care & protection", g["care"]),
             ("🌾 Harvest", g["harvest"])]
    for title, text in steps:
        with st.expander(title, expanded=True):
            st.write(text)

elif page == "🌦️ Weather Insights":
    st.title("🌦️ Weather Insights")
    if st.button("Get weather"):
        try:
            w = get_weather(city)
            st.subheader(w["place"])
            c1, c2, c3 = st.columns(3)
            c1.metric("Temperature", f"{w['temp']}°C")
            c2.metric("Humidity", f"{w['humidity']}%")
            c3.metric("Wind", f"{w['wind']} km/h")
            for warn in w["warnings"]:
                st.warning(warn)
            st.subheader("Next 3 days")
            for d, tmax, tmin, rain in w["days"]:
                st.write(f"**{d}** — Max {tmax}°C, Min {tmin}°C, Rain chance {rain}%")
        except Exception as e:
            st.error(f"Weather could not be loaded: {e}")

elif page == "🧪 Fertilizer Guide":
    st.title("🧪 Fertilizer Guide")
    acres = st.number_input("Acres", min_value=0.5, value=1.0, step=0.5)
    soil = st.selectbox("Soil condition", ["Kamzor (weak)", "Darmiyani (medium)",
                                           "Achi (good)"])
    soil_key = soil.split(" ")[0]
    if st.button("Calculate fertilizer"):
        r = fertilizer_estimate(acres, soil_key)
        st.success(f"DAP: about **{r['dap_bags']} bags** · "
                   f"Urea: about **{r['urea_bags']} bags** for {acres} acre(s).")
        st.write("Apply DAP at sowing. Apply urea in two splits with irrigation. "
                 "A soil test gives the most accurate dose.")

elif page == "💰 Market & Profit":
    st.title("💰 Market Insights & Profit Calculator")
    mandi_city = st.selectbox("Mandi city", MANDI_CITIES)
    if st.button("📈 Get today's live mandi rate"):
        try:
            rate = get_mandi_rate(mandi_city)
            st.session_state["mandi_price"] = rate["price_per_maund"]
            st.success(f"{rate['city']} — {rate['date']}: wheat "
                       f"**Rs {rate['price_per_maund']:,} per maund** (source: {rate['source']})")
        except Exception as e:
            st.error(str(e))
    acres = st.number_input("Acres", min_value=0.5, value=1.0, step=0.5, key="p_acres")
    yld = st.number_input("Expected yield (maund/acre)", value=40.0)
    price = st.number_input("Price (Rs/maund)",
                            value=float(st.session_state.get("mandi_price", 3900)))
    cost = st.number_input("Total cost (Rs)", value=80000.0)
    if st.button("Calculate profit"):
        r = profit_estimate(acres, yld, price, {"total": cost})
        c1, c2, c3 = st.columns(3)
        c1.metric("Total income", f"Rs {r['revenue']:,.0f}")
        c2.metric("Total cost", f"Rs {r['total_cost']:,.0f}")
        c3.metric("Expected profit", f"Rs {r['profit']:,.0f}")
        st.write(f"Break-even yield: **{r['breakeven_yield']} maund/acre**")

elif page == "📅 Farming Calendar":
    st.title("📅 Farming Calendar")
    sowing = st.date_input("Sowing date", value=date.today() - timedelta(days=32))
    if st.button("Show schedule"):
        cal = crop_calendar(sowing)
        st.write(f"Crop age: **{cal['age_days']} days**")
        if cal["next_task"]:
            nt = cal["next_task"]
            st.info(f"Next task: **{nt['title']}** on {nt['date']} — {nt['detail']}")
        for item in cal["schedule"]:
            st.write(f"**{item['date']}** (day {item['days']}) — "
                     f"**{item['title']}**: {item['detail']}")
        st.caption(cal["note"])

elif page == "🔔 Harvest Alerts":
    st.title("🔔 Harvest Weather Alerts")
    st.write("When your crop is ripe and bad weather is coming, AgriMind can "
             "warn you before the damage happens. Register once — we check "
             "the forecast for your city.")
    email = st.text_input("Your email")
    alert_crop = st.selectbox("Crop", list(CROP_GUIDES))
    harvest = st.date_input("Expected harvest date",
                            value=date.today() + timedelta(days=30))
    if st.button("Register email alert"):
        if "@" not in email:
            st.error("Please enter a valid email address.")
        else:
            st.info(save_alert(email, city, harvest.isoformat(), alert_crop))
    st.divider()
    st.subheader("Check harvest risk right now")
    if st.button("Check risk for my city"):
        try:
            risk = harvest_risk(city, harvest)
            if risk["level"] == "high":
                st.error(risk["message"])
            elif risk["level"] == "medium":
                st.warning(risk["message"])
            else:
                st.success(risk["message"])
        except Exception as e:
            st.error(f"Could not check: {e}")

# --- Floating Kisan Dost cartoon chat (bottom-right corner) ---
st.markdown("""
<style>
div[data-testid="stPopover"] {
  position: fixed !important; right: 18px; bottom: 86px; z-index: 9999;
  width: auto !important;
}
div[data-testid="stPopover"] button {
  width: 68px !important; height: 68px !important; border-radius: 50% !important;
  background: #FFFFFF url("https://raw.githubusercontent.com/nomansiddique/AgriMind-AI/main/kisan_dost.png") center/cover no-repeat !important;
  color: transparent !important;
  font-size: 30px !important; box-shadow: 0 6px 20px rgba(20,83,45,.45);
  border: 3px solid #FFFFFF !important;
  animation: kisanBounce 2.2s ease-in-out infinite;
}
div[data-testid="stPopover"] button:hover {
  animation: kisanWiggle .5s ease-in-out infinite;
}
@keyframes kisanBounce {
  0%, 100% { transform: translateY(0) scale(1); }
  50% { transform: translateY(-9px) scale(1.05); }
}
@keyframes kisanWiggle {
  0%, 100% { transform: rotate(-6deg) scale(1.08); }
  50% { transform: rotate(6deg) scale(1.08); }
}
div[data-testid="stPopover"] button svg { display: none !important; }
div[data-testid="stPopover"] button p { color: transparent !important; }
.kisan-thinking {
  display: inline-block; animation: kisanWiggle .45s ease-in-out infinite;
  font-size: 26px;
}
</style>
""", unsafe_allow_html=True)
with st.popover("🌱", help="Chat with Kisan Dost"):
    st.image("kisan_dost.png", width=110)
    st.markdown("**Hello! I am Kisan Dost 🌱**")
    st.caption("Ask me about crops, fertilizer, water, weather or disease.")
    if "float_chat" not in st.session_state:
        st.session_state["float_chat"] = []
    for _role, _text in st.session_state["float_chat"][-6:]:
        with st.chat_message(_role):
            st.write(_text)
    _fq = st.text_input("Type your question…", key="float_q")
    if st.button("Send ➤", key="float_send") and _fq:
        _lang_name = ("Punjabi (Shahmukhi script, as spoken in Pakistani Punjab)"
                      if "Pakistan" in lang else
                      lang.split(" ")[-1].strip("()") if "(" in lang else lang)
        with st.spinner("🌱 Kisan Dost is thinking…"):
            _fa = gemini_answer(_fq, _lang_name) or chatbot_answer(_fq)
        st.session_state["float_chat"] += [("user", _fq),
                                           ("assistant", _fa)]
        st.rerun()

st.divider()
st.caption("AgriMind AI · Grow Smarter. Farm Better. · Disease check is a "
           "prototype estimate — confirm with an agriculture expert before spraying.")
