import os
import tempfile
from datetime import date, timedelta

import streamlit as st
from PIL import Image

from agrimind_core import (CROP_GUIDES, DISEASE_ADVICE, MANDI_CITIES,
                           analyse_leaf_image, answer_audio_file,
                           chatbot_answer, crop_calendar, fertilizer_estimate,
                           get_mandi_rate, get_weather, harvest_risk,
                           profit_estimate, save_alert, save_feedback,
                           transcribe_audio)

for _k in ("SUPABASE_URL", "SUPABASE_ANON_KEY"):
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
.stApp { background: #F8FAF7; }
.stApp, .stApp p, .stApp label, .stApp span, .stApp li,
[data-testid="stMarkdownContainer"] * { color: #17251D !important; }
.hero, .hero h1, .hero p { color: #FFFFFF !important; }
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

with st.sidebar:
    st.image("logo.png", width=90)
    st.markdown("## AgriMind AI")
    st.caption("Grow Smarter. Farm Better.")
    page = st.radio("Menu", PAGES, label_visibility="collapsed")
    st.divider()
    city = st.text_input("📍 Your city", value=st.session_state.get("city", "Lahore"))
    st.session_state["city"] = city
    st.caption("Your intelligent AI-powered agriculture companion, helping "
               "farmers make smarter farming decisions.")

if page == "🏠 Dashboard":
    st.markdown('<div class="hero"><h1>Good day, Farmer! 🌱</h1>'
                '<p>Your smart farming companion is ready to help.</p></div>',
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
    q1.info("📷 **Scan a Crop**\n\nUse Crop Disease Detection in the menu.")
    q2.info("🤖 **Ask AI Assistant**\n\nFarming questions in English or Urdu, with voice.")
    q3.info("🌱 **Explore Crop Guide**\n\nFull procedure for wheat, rice, maize and more.")
    q4.info("🔔 **Harvest Alerts**\n\nGet an email before bad weather threatens your ripe crop.")
    st.subheader("Farming Recommendations")
    st.write("- Scout wheat leaves weekly for rust, especially in cool, humid weather.")
    st.write("- Apply fertilizer by soil test where possible — it saves money and protects the crop.")
    st.write("- Register a harvest alert so bad weather never surprises a ripe crop.")

elif page == "🤖 AI Assistant":
    st.title("🤖 AI Assistant")
    st.write("**Hello! I'm AgriMind AI 🌱** Your intelligent farming companion. "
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
    for role, text in st.session_state["chat"]:
        with st.chat_message(role):
            st.write(text)
    question = st.chat_input("Ask a farming question (English / Urdu)…") or clicked
    if question:
        answer = chatbot_answer(question)
        st.session_state["chat"] += [("user", question), ("assistant", answer)]
        st.session_state["last_qa"] = (question, answer)
        st.rerun()
    st.subheader("🎙️ Ask by voice (Urdu)")
    audio = st.audio_input("Record your question") if hasattr(st, "audio_input") else None
    if audio is not None and st.button("Send voice question"):
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                f.write(audio.getvalue())
                path = f.name
            heard = transcribe_audio(path)
            answer = chatbot_answer(heard)
            st.write(f"**You asked:** {heard}")
            st.success(answer)
            out = os.path.join(tempfile.gettempdir(), "agrimind_answer.mp3")
            answer_audio_file(heard, out)
            st.audio(out)
            st.session_state["last_qa"] = (heard, answer)
        except Exception as e:
            st.error(f"Voice could not be processed: {e}")
    if "last_qa" in st.session_state:
        st.caption("Was the last answer correct?")
        fb = st.radio("Feedback", ["Correct ✅", "Incorrect ❌"], horizontal=True,
                      key="qa_fb", label_visibility="collapsed")
        if st.button("Send feedback", key="qa_fb_btn"):
            q, a = st.session_state["last_qa"]
            st.success(save_feedback("sawal_jawab", q, a, fb.startswith("Correct")))

elif page == "📷 Crop Disease Detection":
    st.title("📷 Crop Disease Detection")
    st.write("Upload a clear, close-up wheat leaf photo. This is a prototype "
             "colour-based estimate, not a trained diagnosis model — always "
             "confirm with an agriculture expert before spraying.")
    up = st.file_uploader("Choose a leaf photo", type=["jpg", "jpeg", "png"])
    if up is not None:
        img = Image.open(up)
        st.image(img, caption="Your leaf photo", width=360)
        if st.button("🔍 Analyze Image"):
            r = analyse_leaf_image(img)
            label = r["label"]
            st.session_state["last_disease"] = label
            advice = DISEASE_ADVICE.get(
                "Yellow Rust" if "Yellow" in label else
                "Brown Rust" if "Brown" in label else "Healthy")
            display = ("Possible Yellow Rust" if "Yellow" in label else
                       "Possible Brown Rust" if "Brown" in label else
                       "Looks Healthy" if "Healthy" in label else label)
            st.subheader(f"Result: {display} ({r['confidence']}% confidence)")
            st.write(f"Leaf colours — Green {r['green']}%, Yellow {r['yellow']}%, "
                     f"Brown {r['brown']}%")
            st.markdown("### 💡 Solution")
            st.write(advice["solution"])
            st.markdown("### 🛡️ Prevention")
            st.write(advice["prevention"])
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

st.divider()
st.caption("AgriMind AI · Grow Smarter. Farm Better. · Disease check is a "
           "prototype estimate — confirm with an agriculture expert before spraying.")
