import os
import tempfile
from datetime import date

import streamlit as st
from PIL import Image
from agrimind_core import (MANDI_CITIES, analyse_leaf_image,
                           answer_audio_file, chatbot_answer, crop_calendar,
                           fertilizer_estimate, get_mandi_rate, get_weather,
                           profit_estimate, save_feedback, transcribe_audio)

# Supabase keys Streamlit Secrets se aati hain, code/GitHub mein nahi.
for _k in ("SUPABASE_URL", "SUPABASE_ANON_KEY"):
    try:
        if _k in st.secrets:
            os.environ[_k] = st.secrets[_k]
    except Exception:
        pass

st.set_page_config(page_title="AgriMind AI", page_icon="logo.png", layout="centered")
try:
    st.logo("logo.png")
except Exception:
    pass
st.title("🌾 AgriMind AI")
st.write("**Pakistani wheat farmer ke liye asaan Urdu/English madad** — bemaari check, sawal jawab (voice bhi), mausam, khad, munafa aur crop calendar, sab aik jagah.")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    ["📷 Bemaari Check", "💬 Sawal Jawab", "🌦️ Mausam", "🧪 Khad",
     "💰 Munafa", "📅 Crop Calendar"])

with tab1:
    st.header("Wheat leaf ki photo check karo")
    st.write("Leaf ki clear, qareeb se photo upload karo.")
    photo = st.file_uploader("Photo choose karo", type=["jpg", "jpeg", "png"])
    if photo:
        image = Image.open(photo)
        st.image(image, caption="Tumhari wheat leaf photo", use_container_width=True)
        if st.button("🔍 Bemaari Check Karo", type="primary"):
            r = analyse_leaf_image(image)
            st.subheader(r["label"])
            st.write(f"Confidence estimate: **{r['confidence']}%**")
            st.write(f"Green: {r['green']}% | Yellow: {r['yellow']}% | Brown: {r['brown']}%")
            st.info(r["advice"])
            st.caption("Note: Ye prototype colour-based estimate hai, final diagnosis nahi. Spray se pehle agriculture expert se confirm karo.")
            st.session_state["last_disease"] = r["label"]
    if st.session_state.get("last_disease"):
        st.divider()
        st.write("**Kya ye result sahi tha?** Tumhara jawab app ko behtar banaye ga.")
        fb = st.radio("Feedback", ["Sahi tha ✅", "Galat tha ❌"], horizontal=True,
                      key="disease_fb")
        correct_label = ""
        if fb.startswith("Galat"):
            correct_label = st.selectbox(
                "Asal mein kya tha?",
                ["Healthy", "Yellow Rust", "Brown Rust", "Koi aur bemaari"],
                key="disease_correct")
        if st.button("Feedback Bhejo", key="disease_fb_btn"):
            st.success(save_feedback("bemaari_check", "wheat leaf photo",
                                     st.session_state["last_disease"],
                                     fb.startswith("Sahi"), correct_label))

with tab2:
    st.header("Wheat ke baray mein poocho")
    st.write("Maslan: *Urea kab doon?* / *Yellow rust kya hai?* / *Pani kab doon?*")
    question = st.text_input("Apna sawal likho")
    if st.button("Jawab Do", type="primary") and question:
        st.session_state["last_qa"] = (question, chatbot_answer(question))
        st.success(st.session_state["last_qa"][1])
        try:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                answer_audio_file(question, f.name)
                st.audio(f.name, format="audio/mp3")
        except Exception:
            st.caption("Voice jawab abhi nahi ban saka, likha jawab upar hai.")
    st.divider()
    st.subheader("🎤 Bol kar poocho")
    st.write("Mic dabaa kar Urdu mein sawal bolo, maslan: *یوریا کب دوں؟*")
    if hasattr(st, "audio_input"):
        recording = st.audio_input("Apna sawal record karo")
        if recording is not None and st.button("🎤 Voice sawal ka jawab do"):
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    f.write(recording.getvalue())
                    heard = transcribe_audio(f.name)
                st.write(f"Tum ne poocha: **{heard}**")
                st.session_state["last_qa"] = (heard, chatbot_answer(heard))
                st.success(st.session_state["last_qa"][1])
                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                    answer_audio_file(heard, f.name)
                    st.audio(f.name, format="audio/mp3")
            except Exception:
                st.error("Awaz samajh nahi aayi. Dobara saaf bol kar record karo, ya sawal likh kar poocho.")
    else:
        st.caption("Is version mein voice recording available nahi, sawal likh kar poocho.")
    if st.session_state.get("last_qa"):
        st.divider()
        fb2 = st.radio("Kya jawab sahi tha?", ["Sahi tha ✅", "Galat tha ❌"],
                       horizontal=True, key="qa_fb")
        if st.button("Feedback Bhejo", key="qa_fb_btn"):
            q, a = st.session_state["last_qa"]
            st.success(save_feedback("sawal_jawab", q, a, fb2.startswith("Sahi")))

with tab3:
    st.header("Apne city ka mausam")
    city = st.text_input("City ka naam", value="Lahore")
    if st.button("🌦️ Mausam Dekho", type="primary"):
        try:
            w = get_weather(city)
            st.subheader(w["place"])
            c1, c2, c3 = st.columns(3)
            c1.metric("Temperature", f"{w['temp']}°C")
            c2.metric("Nami (Humidity)", f"{w['humidity']}%")
            c3.metric("Hawa", f"{w['wind']} km/h")
            for warning in w["warnings"]:
                st.warning(warning)
            st.write("**Agle 3 din:**")
            for day, tmax, tmin, rain in w["days"]:
                st.write(f"{day}: {tmin}°C – {tmax}°C, barish ka chance {rain}%")
        except Exception as e:
            st.error(str(e))

with tab4:
    st.header("Khad ka estimate")
    acres = st.number_input("Kitne acre wheat hai?", min_value=0.5, value=1.0, step=0.5)
    soil = st.selectbox("Zameen kaisi hai?", ["Kamzor", "Darmiyani", "Achi"], index=1)
    if st.button("🧪 Estimate Batao", type="primary"):
        r = fertilizer_estimate(acres, soil)
        st.success(f"DAP: lagbhag **{r['dap_bags']} bag** | Urea: lagbhag **{r['urea_bags']} bag**")
        st.info(r["note"])

with tab5:
    st.header("Munafa calculate karo")
    acres = st.number_input("Acre", min_value=0.5, value=1.0, step=0.5, key="p_acres")
    yld = st.number_input("Expected yield (maund per acre)", min_value=1.0, value=40.0)
    mandi_city = st.selectbox("Mandi city (live rate ke liye)", list(MANDI_CITIES))
    if st.button("📈 Aaj ka live mandi rate lao"):
        try:
            m = get_mandi_rate(mandi_city)
            st.session_state["mandi_price"] = float(m["price_per_maund"])
            st.success(f"{m['city']} mandi, {m['date']}: wheat **Rs {m['price_per_maund']:,} per maund**")
            st.caption(f"Source: {m['source']}. Rate mandi/quality ke hisab se badal sakta hai, bechne se pehle apni mandi se confirm karo.")
        except Exception as e:
            st.error(str(e))
    price = st.number_input("Price (Rs per maund)", min_value=1.0,
                            value=st.session_state.get("mandi_price", 3900.0))
    st.write("**Kharchay (Rs, total)**")
    costs = {
        "Seed": st.number_input("Beej", min_value=0.0, value=8000.0),
        "Fertilizer": st.number_input("Khad", min_value=0.0, value=30000.0),
        "Pesticide": st.number_input("Spray", min_value=0.0, value=5000.0),
        "Irrigation": st.number_input("Pani / diesel / bijli", min_value=0.0, value=12000.0),
        "Labour": st.number_input("Mazdoori", min_value=0.0, value=10000.0),
        "Harvest/Transport": st.number_input("Katai + transport", min_value=0.0, value=15000.0),
    }
    if st.button("💰 Munafa Batao", type="primary"):
        r = profit_estimate(acres, yld, price, costs)
        st.write(f"Total income: **Rs {r['revenue']:,.0f}**")
        st.write(f"Total kharcha: **Rs {r['total_cost']:,.0f}**")
        if r["profit"] >= 0:
            st.success(f"Expected munafa: **Rs {r['profit']:,.0f}** ({r['profit_per_acre']:,.0f} Rs/acre)")
        else:
            st.error(f"Expected nuqsan: **Rs {abs(r['profit']):,.0f}**")
        st.info(f"Break-even: kharcha pura karne ke liye kam az kam **{r['breakeven_yield']} maund/acre** chahiye.")


with tab6:
    st.header("Crop Calendar — fasal ka schedule")
    st.write("Wheat ki sowing (boai) ki date choose karo, AgriMind pura schedule bana dega.")
    sowing = st.date_input("Sowing ki date", value=date(2026, 11, 15))
    if st.button("📅 Schedule Batao", type="primary"):
        r = crop_calendar(sowing)
        if r["age_days"] < 0:
            st.warning("Sowing ki date abhi aayi nahi hai, schedule neeche hai.")
        else:
            st.success(f"Tumhari fasal aaj **{r['age_days']} din** ki hai.")
        if r["next_task"]:
            n = r["next_task"]
            st.info(f"**Agla kaam:** {n['title']} — {n['date'].strftime('%d %b %Y')} "
                    f"(sowing ke {n['days']} din baad)\n\n{n['detail']}")
        st.write("**Pura schedule:**")
        for s in r["schedule"]:
            st.write(f"- **{s['date'].strftime('%d %b %Y')}** (din {s['days']}): "
                     f"**{s['title']}** — {s['detail']}")
        st.caption(r["note"])
