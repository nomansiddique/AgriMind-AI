import base64
import hashlib
import io
import os
import re
import tempfile
import uuid
from datetime import date, timedelta

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageOps

from agrimind_core import (CROP_GUIDES, MANDI_CITIES, crop_guide,
                           disease_advice,
                           gemini_answer, gemini_leaf_advice,
                           analyse_leaf_image, model_predict, speak_text_file,
                           chatbot_answer, crop_calendar, fertilizer_estimate,
                           get_mandi_rate, get_weather, harvest_risk,
                           irrigation_advice, spray_advice,
                           profit_estimate, save_alert, save_feedback,
                           detect_language, transcribe_audio)

for _k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "GEMINI_API_KEY",
           "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID",
           "ELEVENLABS_VOICE_URDU", "ELEVENLABS_VOICE_PUNJABI",
           "ELEVENLABS_VOICE_HINDI", "ELEVENLABS_VOICE_ENGLISH",
           "ELEVENLABS_VOICE_ROMAN_URDU"):
    try:
        if _k in st.secrets:
            os.environ[_k] = st.secrets[_k]
    except Exception:
        pass

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_LOGO = os.path.join(_BASE_DIR, "logo.png")
_KISAN = os.path.join(_BASE_DIR, "kisan_dost.png")
st.set_page_config(page_title="AgriMind AI — Grow Smarter. Farm Better.",
                   page_icon=_LOGO if os.path.exists(_LOGO) else "🌱",
                   layout="wide")
try:
    if os.path.exists(_LOGO):
        st.logo(_LOGO)
except Exception:
    pass

st.markdown("""
<style>
:root { color-scheme: light !important; }
html, body, .stApp { background: #F8FAF7 !important; color-scheme: light; }
header[data-testid="stHeader"] { background: #F8FAF7 !important; }
/* Hide Streamlit Cloud's hosted-by / manage-app viewer badge when it is
   rendered inside the app document. */
[data-testid="stViewerBadge"],
[class*="viewerBadge_container"],
[class*="viewerBadge_link"],
[class*="viewerBadge"],
.viewerBadge_container__1QSob {
  display: none !important;
  visibility: hidden !important;
  opacity: 0 !important;
  pointer-events: none !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {
  display: none !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label {
  padding: 8px 12px; border-radius: 10px; margin: 2px 0; cursor: pointer;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background: rgba(163,230,53,.25);
}
/* Hide Streamlit's default » « arrow icons completely; only ☰ / ✕ show */
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapseButton"],
[data-testid="stCollapseSidebarButton"],
[data-testid="collapsedControl"] { font-size: 0 !important; }
[data-testid="stSidebarCollapsedControl"] *,
[data-testid="stExpandSidebarButton"] *,
[data-testid="stSidebarCollapseButton"] *,
[data-testid="stCollapseSidebarButton"] *,
[data-testid="collapsedControl"] * {
  display: none !important; visibility: hidden !important;
}
[data-testid="stSidebarCollapsedControl"]::after,
[data-testid="stExpandSidebarButton"]::after,
[data-testid="collapsedControl"]::after {
  content: "☰"; font-size: 24px; color: #14532D; font-weight: 700;
  line-height: 1; padding: 4px 8px; visibility: visible;
}
[data-testid="stSidebarCollapseButton"]::after,
[data-testid="stCollapseSidebarButton"]::after {
  content: "✕"; font-size: 20px; color: #FFFFFF; font-weight: 700;
  line-height: 1; padding: 4px 8px; visibility: visible;
}
/* Language dropdown must stay readable and open above the sidebar */
section[data-testid="stSidebar"] [data-baseweb="select"] {
  background: #FFFFFF !important; border-radius: 10px;
}
section[data-testid="stSidebar"] [data-baseweb="select"] * {
  color: #17251D !important;
}
div[data-baseweb="popover"] { z-index: 1000001 !important; }
div[data-baseweb="popover"] [role="option"] { color: #17251D !important; }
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

/* Readable type scale: comfortable on laptop/desktop, compact on mobile */
html { font-size: 18px; }
body, .stApp { font-size: 1rem; line-height: 1.6; }
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li {
  font-size: 1.125rem; line-height: 1.65;
}
[data-testid="stCaptionContainer"] p { font-size: 0.95rem; line-height: 1.5; }
.stApp h1, [data-testid="stMarkdownContainer"] h1 {
  font-size: 2.6rem; line-height: 1.2;
}
.stApp h2, [data-testid="stMarkdownContainer"] h2 {
  font-size: 2rem; line-height: 1.3;
}
.stApp h3, [data-testid="stMarkdownContainer"] h3 {
  font-size: 1.55rem; line-height: 1.35;
}
.hero h1 { font-size: 3rem; line-height: 1.15; }
.hero p { font-size: 1.25rem; line-height: 1.55; }

/* Sidebar navigation and supporting text */
section[data-testid="stSidebar"] div[role="radiogroup"] label {
  padding: 11px 14px;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label p,
section[data-testid="stSidebar"] div[role="radiogroup"] label span {
  font-size: 1.15rem !important; line-height: 1.45;
}
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
  font-size: 1.05rem; line-height: 1.55;
}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
  font-size: 0.95rem; line-height: 1.5;
}

/* Controls: larger labels, fields and tap targets */
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label {
  font-size: 1.1rem !important; line-height: 1.45; font-weight: 600;
}
.stButton > button,
[data-testid="stDownloadButton"] > button,
[data-testid="stFormSubmitButton"] > button {
  font-size: 1.1rem; line-height: 1.4; min-height: 3rem;
  padding: 0.7rem 1.25rem;
}
.stButton > button p,
[data-testid="stDownloadButton"] > button p,
[data-testid="stFormSubmitButton"] > button p {
  font-size: 1.1rem !important; line-height: 1.4;
}
.stApp input, .stApp textarea,
.stApp [data-baseweb="select"] *,
.stApp [data-baseweb="input"] * {
  font-size: 1.1rem !important; line-height: 1.5;
}
.stApp input, .stApp textarea { min-height: 3rem; }
div[data-baseweb="popover"] [role="option"] {
  font-size: 1.05rem; line-height: 1.5; padding-top: 0.65rem;
  padding-bottom: 0.65rem;
}
[data-testid="stTabs"] button p { font-size: 1.1rem !important; }
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p {
  font-size: 1.1rem !important; line-height: 1.5;
}
div[data-testid="stAlert"] p { font-size: 1.05rem; line-height: 1.55; }

/* Weather and other metric cards */
div[data-testid="stMetricLabel"] p {
  font-size: 1.05rem !important; line-height: 1.4;
}
div[data-testid="stMetricValue"] {
  font-size: 2.25rem !important; line-height: 1.2;
}
div[data-testid="stMetricDelta"] p { font-size: 1rem !important; }

/* Chat conversation and composer */
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li {
  font-size: 1.15rem; line-height: 1.65;
}
[data-testid="stChatInput"] textarea {
  font-size: 1.1rem !important; line-height: 1.5;
}

@media (max-width: 768px) {
  html { font-size: 16px; }
  [data-testid="stMarkdownContainer"] p,
  [data-testid="stMarkdownContainer"] li {
    font-size: 1rem; line-height: 1.6;
  }
  [data-testid="stCaptionContainer"] p { font-size: 0.875rem; }
  .stApp h1, [data-testid="stMarkdownContainer"] h1 { font-size: 2rem; }
  .stApp h2, [data-testid="stMarkdownContainer"] h2 { font-size: 1.6rem; }
  .stApp h3, [data-testid="stMarkdownContainer"] h3 { font-size: 1.35rem; }
  .hero { padding: 22px 20px; }
  .hero h1 { font-size: 2.1rem; }
  .hero p { font-size: 1.05rem; }
  section[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 9px 12px;
  }
  section[data-testid="stSidebar"] div[role="radiogroup"] label p,
  section[data-testid="stSidebar"] div[role="radiogroup"] label span {
    font-size: 1.05rem !important;
  }
  section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
    font-size: 1rem;
  }
  [data-testid="stWidgetLabel"] p,
  [data-testid="stWidgetLabel"] label { font-size: 1rem !important; }
  .stButton > button,
  [data-testid="stDownloadButton"] > button,
  [data-testid="stFormSubmitButton"] > button {
    font-size: 1rem; min-height: 2.75rem; padding: 0.6rem 1rem;
  }
  .stButton > button p,
  [data-testid="stDownloadButton"] > button p,
  [data-testid="stFormSubmitButton"] > button p {
    font-size: 1rem !important;
  }
  .stApp input, .stApp textarea,
  .stApp [data-baseweb="select"] *,
  .stApp [data-baseweb="input"] *,
  [data-testid="stChatInput"] textarea {
    font-size: 1rem !important;
  }
  .stApp input, .stApp textarea { min-height: 2.75rem; }
  [data-testid="stTabs"] button p,
  [data-testid="stExpander"] summary,
  [data-testid="stExpander"] summary p,
  div[data-testid="stAlert"] p { font-size: 1rem !important; }
  div[data-testid="stMetricLabel"] p { font-size: 0.95rem !important; }
  div[data-testid="stMetricValue"] { font-size: 1.75rem !important; }
  [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p,
  [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li {
    font-size: 1.05rem; line-height: 1.6;
  }
}
</style>
""", unsafe_allow_html=True)


# --- Floating Kisan Dost cartoon assistant ---
# Fixed bottom-right, lifted well above the chat/question input bar
# (which sits at the very bottom) so it never covers the input.
_kisan_uri = ""
try:
    if os.path.exists(_KISAN):
        with open(_KISAN, "rb") as _f:
            _kisan_uri = "data:image/png;base64," + base64.b64encode(
                _f.read()).decode()
except Exception:
    _kisan_uri = ""
st.markdown(f"""
<style>
.st-key-kisan_float {{
  position: fixed !important;
  right: 1.25rem !important;
  bottom: 7.5rem !important;   /* above the question/chat input bar */
  z-index: 1000000 !important;
  width: 76px !important;
}}
.st-key-kisan_float [data-testid="stPopover"] button {{
  width: 76px !important; height: 76px !important;
  border-radius: 50% !important;
  border: 3px solid #16A34A !important;
  background-color: #FEF9C3 !important;
  background-image: url("{_kisan_uri}") !important;
  background-size: cover !important;
  background-position: center !important;
  color: transparent !important;
  font-size: 0 !important;
  box-shadow: 0 6px 20px rgba(20,83,45,.35) !important;
  animation: kisan-bounce 2.2s ease-in-out infinite;
}}
.st-key-kisan_float [data-testid="stPopover"] button * {{
  color: transparent !important; font-size: 0 !important;
}}
.st-key-kisan_float [data-testid="stPopover"] button svg {{
  display: none !important;
}}
@keyframes kisan-bounce {{
  0%, 100% {{ transform: translateY(0); }}
  50% {{ transform: translateY(-8px); }}
}}
@media (max-width: 768px) {{
  .st-key-kisan_float {{
    right: 1rem !important; bottom: 6.75rem !important; width: 64px !important;
  }}
  .st-key-kisan_float [data-testid="stPopover"] button {{
    width: 64px !important; height: 64px !important;
  }}
}}
</style>
""", unsafe_allow_html=True)

PAGES = ["🏠 Dashboard", "🤖 AI Assistant", "📷 Crop Disease Detection",
         "🌱 Crop Guide", "🌦️ Weather Insights", "💧 Spray & Irrigation",
         "🧪 Fertilizer Guide",
         "💰 Market & Profit", "📅 Farming Calendar", "🔔 Harvest Alerts"]

LANG_LABELS = {
    "English": PAGES,
    "اردو (Urdu)": ["🏠 ڈیش بورڈ", "🤖 اے آئی اسسٹنٹ", "📷 فصل کی بیماری",
                    "🌱 فصل گائیڈ", "🌦️ موسم", "💧 اسپرے اور آبپاشی", "🧪 کھاد گائیڈ",
                    "💰 منڈی اور منافع", "📅 فارمنگ کیلنڈر", "🔔 فصل الرٹ"],
    "ਪੰਜਾਬੀ (Punjabi)": ["🏠 ਡੈਸ਼ਬੋਰਡ", "🤖 AI ਸਹਾਇਕ", "📷 ਫਸਲ ਦੀ ਬਿਮਾਰੀ",
                          "🌱 ਫਸਲ ਗਾਈਡ", "🌦️ ਮੌਸਮ", "💧 ਛਿੜਕਾਅ ਅਤੇ ਸਿੰਚਾਈ", "🧪 ਖਾਦ ਗਾਈਡ",
                          "💰 ਮੰਡੀ ਅਤੇ ਮੁਨਾਫ਼ਾ", "📅 ਖੇਤੀ ਕੈਲੰਡਰ", "🔔 ਫਸਲ ਅਲਰਟ"],
    "پنجابی (Punjabi - Pakistan)": ["🏠 ڈیش بورڈ", "🤖 اے آئی مددگار",
                          "📷 فصل دی بیماری", "🌱 فصل گائیڈ", "🌦️ موسم", "💧 سپرے تے پانی",
                          "🧪 کھاد گائیڈ", "💰 منڈی تے منافع",
                          "📅 کھیتی کیلنڈر", "🔔 فصل الرٹ"],
    "हिन्दी (Hindi)": ["🏠 डैशबोर्ड", "🤖 AI सहायक", "📷 फसल रोग जांच",
                       "🌱 फसल गाइड", "🌦️ मौसम", "💧 छिड़काव और सिंचाई", "🧪 खाद गाइड",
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

# --- UI translations (English default; crop-guide/disease-advice bodies,
# weather warnings and calendar task text come from agrimind_core) ---
TR = {
 "tagline": {"en":"Grow Smarter. Farm Better.","ur":"سمجھداری سے اگائیں، بہتر کھیتی کریں۔","pa_pk":"سمجھداری نال اگاؤ، ودھیا کھیتی کرو۔","hi":"समझदारी से उगाएं, बेहतर खेती करें।","pa":"ਸਮਝਦਾਰੀ ਨਾਲ ਉਗਾਓ, ਬਿਹਤਰ ਖੇਤੀ ਕਰੋ।"},
 "your_city": {"en":"📍 Your city","ur":"📍 آپ کا شہر","pa_pk":"📍 تہاڈا شہر","hi":"📍 आपका शहर","pa":"📍 ਤੁਹਾਡਾ ਸ਼ਹਿਰ"},
 "sidebar_caption": {"en":"Your intelligent AI-powered agriculture companion, helping farmers make smarter farming decisions.","ur":"آپ کا ذہین اے آئی زرعی ساتھی، کسانوں کو بہتر فیصلوں میں مدد دیتا ہے۔","pa_pk":"تہاڈا ذہین اے آئی کھیتی ساتھی، کساناں نوں ودھیا فیصلے کرن وچ مدد دیندا اے۔","hi":"आपका स्मार्ट AI खेती साथी, किसानों को बेहतर फैसलों में मदद करता है।","pa":"ਤੁਹਾਡਾ ਸਮਾਰਟ AI ਖੇਤੀ ਸਾਥੀ, ਕਿਸਾਨਾਂ ਨੂੰ ਬਿਹਤਰ ਫੈਸਲਿਆਂ ਵਿੱਚ ਮਦਦ ਕਰਦਾ ਹੈ।"},
 "temperature": {"en":"🌡️ Temperature","ur":"🌡️ درجہ حرارت","pa_pk":"🌡️ درجہ حرارت","hi":"🌡️ तापमान","pa":"🌡️ ਤਾਪਮਾਨ"},
 "humidity": {"en":"💧 Humidity","ur":"💧 نمی","pa_pk":"💧 نمی","hi":"💧 नमी","pa":"💧 ਨਮੀ"},
 "rain_chance": {"en":"🌧️ Rain chance (today)","ur":"🌧️ بارش کا امکان (آج)","pa_pk":"🌧️ مینہ دا امکان (اج)","hi":"🌧️ बारिश की संभावना (आज)","pa":"🌧️ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ (ਅੱਜ)"},
 "wind": {"en":"🌬️ Wind","ur":"🌬️ ہوا","pa_pk":"🌬️ ہوا","hi":"🌬️ हवा","pa":"🌬️ ਹਵਾ"},
 "weather_fail": {"en":"Weather could not be loaded","ur":"موسم لوڈ نہیں ہو سکا","pa_pk":"موسم لوڈ نہیں ہو سکیا","hi":"मौसम लोड नहीं हो सका","pa":"ਮੌਸਮ ਲੋਡ ਨਹੀਂ ਹੋ ਸਕਿਆ"},
 "quick_actions": {"en":"Quick Actions","ur":"فوری اقدامات","pa_pk":"فوری کم","hi":"त्वरित कार्य","pa":"ਤੁਰੰਤ ਕੰਮ"},
 "scan_crop": {"en":"📷 Scan a Crop","ur":"📷 فصل اسکین کریں","pa_pk":"📷 فصل سکین کرو","hi":"📷 फसल स्कैन करें","pa":"📷 ਫਸਲ ਸਕੈਨ ਕਰੋ"},
 "ask_ai": {"en":"🤖 Ask AI Assistant","ur":"🤖 اے آئی اسسٹنٹ سے پوچھیں","pa_pk":"🤖 اے آئی مددگار نوں پچھو","hi":"🤖 AI सहायक से पूछें","pa":"🤖 AI ਸਹਾਇਕ ਨੂੰ ਪੁੱਛੋ"},
 "explore_guide": {"en":"🌱 Explore Crop Guide","ur":"🌱 فصل گائیڈ دیکھیں","pa_pk":"🌱 فصل گائیڈ ویکھو","hi":"🌱 फसल गाइड देखें","pa":"🌱 ਫਸਲ ਗਾਈਡ ਦੇਖੋ"},
 "harvest_alerts": {"en":"🔔 Harvest Alerts","ur":"🔔 فصل الرٹ","pa_pk":"🔔 فصل الرٹ","hi":"🔔 फसल अलर्ट","pa":"🔔 ਫਸਲ ਅਲਰਟ"},
 "recommendations": {"en":"Farming Recommendations","ur":"زرعی مشورے","pa_pk":"کھیتی دے مشورے","hi":"खेती की सलाह","pa":"ਖੇਤੀ ਦੀ ਸਲਾਹ"},
 "rec1": {"en":"- Scout wheat leaves weekly for rust, especially in cool, humid weather.","ur":"- ہر ہفتے گندم کے پتوں پر زنگ دیکھیں، خاص طور پر ٹھنڈے اور مرطوب موسم میں۔","pa_pk":"- ہر ہفتے کنک دے پتیاں تے زنگ ویکھو، خاص کر ٹھنڈے تے نم موسم وچ۔","hi":"- हर हफ्ते गेहूं के पत्तों पर रतुआ देखें, खासकर ठंडे और नम मौसम में।","pa":"- ਹਰ ਹਫ਼ਤੇ ਕਣਕ ਦੇ ਪੱਤਿਆਂ 'ਤੇ ਕੁੰਗੀ ਦੇਖੋ, ਖਾਸ ਕਰਕੇ ਠੰਡੇ ਅਤੇ ਨਮ ਮੌਸਮ ਵਿੱਚ।"},
 "rec2": {"en":"- Apply fertilizer by soil test where possible — it saves money and protects the crop.","ur":"- ممکن ہو تو مٹی کے ٹیسٹ کے مطابق کھاد ڈالیں — پیسہ بچتا ہے اور فصل محفوظ رہتی ہے۔","pa_pk":"- ہو سکے تے مٹی دے ٹیسٹ مطابق کھاد پاؤ — پیسہ بچدا اے تے فصل محفوظ رہندی اے۔","hi":"- हो सके तो मिट्टी जांच के अनुसार खाद डालें — पैसा बचता है और फसल सुरक्षित रहती है।","pa":"- ਹੋ ਸਕੇ ਤਾਂ ਮਿੱਟੀ ਜਾਂਚ ਅਨੁਸਾਰ ਖਾਦ ਪਾਓ — ਪੈਸਾ ਬਚਦਾ ਹੈ ਅਤੇ ਫਸਲ ਸੁਰੱਖਿਅਤ ਰਹਿੰਦੀ ਹੈ।"},
 "rec3": {"en":"- Register a harvest alert so bad weather never surprises a ripe crop.","ur":"- فصل الرٹ رجسٹر کریں تاکہ خراب موسم پکی فصل کو نقصان نہ پہنچائے۔","pa_pk":"- فصل الرٹ رجسٹر کرو تاں جو خراب موسم پکی فصل نوں نقصان نہ پہنچائے۔","hi":"- फसल अलर्ट दर्ज करें ताकि खराब मौसम पकी फसल को नुकसान न पहुंचाए।","pa":"- ਫਸਲ ਅਲਰਟ ਦਰਜ ਕਰੋ ਤਾਂ ਜੋ ਖਰਾਬ ਮੌਸਮ ਪੱਕੀ ਫਸਲ ਨੂੰ ਨੁਕਸਾਨ ਨਾ ਪਹੁੰਚਾਏ।"},
 "ai_title": {"en":"🤖 AI Assistant","ur":"🤖 اے آئی اسسٹنٹ","pa_pk":"🤖 اے آئی مددگار","hi":"🤖 AI सहायक","pa":"🤖 AI ਸਹਾਇਕ"},
 "ai_greeting": {"en":"**Hello! I'm Kisan Dost 🌱** — your AgriMind farming companion. Ask me about wheat, fertilizer, water, weather or disease. How can I help you today?","ur":"**السلام علیکم! میں کسان دوست ہوں 🌱** — آپ کا ایگری مائنڈ ساتھی۔ گندم، کھاد، پانی، موسم یا بیماری کے بارے میں پوچھیں۔ آج میں آپ کی کیا مدد کر سکتا ہوں؟","pa_pk":"**السلام علیکم! میں کسان دوست آں 🌱** — تہاڈا ایگری مائنڈ ساتھی۔ کنک، کھاد، پانی، موسم یا بیماری بارے پچھو۔ اج میں تہاڈی کی مدد کر سکدا آں؟","hi":"**नमस्ते! मैं किसान दोस्त हूं 🌱** — आपका AgriMind साथी। गेहूं, खाद, पानी, मौसम या रोग के बारे में पूछें। आज मैं आपकी क्या मदद कर सकता हूं?","pa":"**ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਕਿਸਾਨ ਦੋਸਤ ਹਾਂ 🌱** — ਤੁਹਾਡਾ AgriMind ਸਾਥੀ। ਕਣਕ, ਖਾਦ, ਪਾਣੀ, ਮੌਸਮ ਜਾਂ ਬਿਮਾਰੀ ਬਾਰੇ ਪੁੱਛੋ। ਅੱਜ ਮੈਂ ਤੁਹਾਡੀ ਕੀ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ?"},
 "suggested_q": {"en":"Suggested questions:","ur":"تجویز کردہ سوالات:","pa_pk":"تجویز کیتے سوال:","hi":"सुझाए गए प्रश्न:","pa":"ਸੁਝਾਏ ਸਵਾਲ:"},
 "sug1": {"en":"Why are my wheat leaves turning yellow?","ur":"میرے گندم کے پتے پیلے کیوں ہو رہے ہیں؟","pa_pk":"میری کنک دے پتے پیلے کیوں ہو رہے نیں؟","hi":"मेरी गेहूं के पत्ते पीले क्यों हो रहे हैं?","pa":"ਮੇਰੀ ਕਣਕ ਦੇ ਪੱਤੇ ਪੀਲੇ ਕਿਉਂ ਹੋ ਰਹੇ ਹਨ?"},
 "sug2": {"en":"What fertilizer should I use?","ur":"مجھے کون سی کھاد استعمال کرنی چاہیے؟","pa_pk":"مینوں کیہڑی کھاد ورتنی چاہیدی اے؟","hi":"मुझे कौन सी खाद इस्तेमाल करनी चाहिए?","pa":"ਮੈਨੂੰ ਕਿਹੜੀ ਖਾਦ ਵਰਤਣੀ ਚਾਹੀਦੀ ਹੈ?"},
 "sug3": {"en":"How can I improve wheat production?","ur":"گندم کی پیداوار کیسے بڑھاؤں؟","pa_pk":"کنک دی پیداوار کویں ودھاواں؟","hi":"गेहूं का उत्पादन कैसे बढ़ाऊं?","pa":"ਕਣਕ ਦਾ ਉਤਪਾਦਨ ਕਿਵੇਂ ਵਧਾਵਾਂ?"},
 "sug4": {"en":"How can I identify plant diseases?","ur":"پودوں کی بیماریاں کیسے پہچانوں؟","pa_pk":"بوٹیاں دیاں بیماریاں کویں پچھاناں؟","hi":"पौधों के रोग कैसे पहचानूं?","pa":"ਪੌਦਿਆਂ ਦੀਆਂ ਬਿਮਾਰੀਆਂ ਕਿਵੇਂ ਪਛਾਣਾਂ?"},
 "sug5": {"en":"When should I irrigate my crop?","ur":"فصل کو پانی کب دوں؟","pa_pk":"فصل نوں پانی کدوں دیواں؟","hi":"फसल को पानी कब दूं?","pa":"ਫਸਲ ਨੂੰ ਪਾਣੀ ਕਦੋਂ ਦੇਵਾਂ?"},
 "chat_placeholder": {"en":"Ask a farming question (English / Urdu)…","ur":"زرعی سوال پوچھیں…","pa_pk":"کھیتی دا سوال پچھو…","hi":"खेती का प्रश्न पूछें…","pa":"ਖੇਤੀ ਦਾ ਸਵਾਲ ਪੁੱਛੋ…"},
 "thinking": {"en":"🌱 Kisan Dost is thinking…","ur":"🌱 کسان دوست سوچ رہا ہے…","pa_pk":"🌱 کسان دوست سوچ رہیا اے…","hi":"🌱 किसान दोस्त सोच रहा है…","pa":"🌱 ਕਿਸਾਨ ਦੋਸਤ ਸੋਚ ਰਿਹਾ ਹੈ…"},
 "answered_gemini": {"en":"🤖 Answered by Gemini AI","ur":"🤖 جواب جیمنی اے آئی نے دیا","pa_pk":"🤖 جواب جیمنی اے آئی نے دتا","hi":"🤖 जवाब Gemini AI ने दिया","pa":"🤖 ਜਵਾਬ Gemini AI ਨੇ ਦਿੱਤਾ"},
 "backup": {"en":"📚 Gemini is busy right now — answered by built-in backup","ur":"📚 جیمنی اس وقت مصروف ہے — جواب بلٹ اِن بیک اپ نے دیا","pa_pk":"📚 جیمنی ایس ویلے مصروف اے — جواب بلٹ اِن بیک اپ نے دتا","hi":"📚 Gemini अभी व्यस्त है — जवाब बिल्ट-इन बैकअप ने दिया","pa":"📚 Gemini ਹੁਣੇ ਰੁੱਝਿਆ ਹੈ — ਜਵਾਬ ਬਿਲਟ-ਇਨ ਬੈਕਅੱਪ ਨੇ ਦਿੱਤਾ"},
 "voice_heading": {"en":"🎙️ Ask by voice — Urdu / English / Punjabi / Hindi","ur":"🎙️ آواز سے پوچھیں — اردو / انگریزی / پنجابی / ہندی","pa_pk":"🎙️ آواز نال پچھو — اردو / انگریزی / پنجابی / ہندی","hi":"🎙️ आवाज़ से पूछें — उर्दू / अंग्रेज़ी / पंजाबी / हिंदी","pa":"🎙️ ਆਵਾਜ਼ ਨਾਲ ਪੁੱਛੋ — ਉਰਦੂ / ਅੰਗਰੇਜ਼ੀ / ਪੰਜਾਬੀ / ਹਿੰਦੀ"},
 "record_q": {"en":"Record your question","ur":"اپنا سوال ریکارڈ کریں","pa_pk":"اپنا سوال ریکارڈ کرو","hi":"अपना प्रश्न रिकॉर्ड करें","pa":"ਆਪਣਾ ਸਵਾਲ ਰਿਕਾਰਡ ਕਰੋ"},
 "send_voice": {"en":"Send voice question","ur":"آواز والا سوال بھیجیں","pa_pk":"آواز والا سوال بھیجو","hi":"आवाज़ वाला प्रश्न भेजें","pa":"ਆਵਾਜ਼ ਵਾਲਾ ਸਵਾਲ ਭੇਜੋ"},
 "voice_eleven": {"en":"🔊 Natural voice by ElevenLabs","ur":"🔊 قدرتی آواز — ElevenLabs","pa_pk":"🔊 قدرتی آواز — ElevenLabs","hi":"🔊 प्राकृतिक आवाज़ — ElevenLabs","pa":"🔊 ਕੁਦਰਤੀ ਆਵਾਜ਼ — ElevenLabs"},
 "voice_backup": {"en":"🔊 Voice by backup (ElevenLabs not set)","ur":"🔊 بیک اپ آواز (ElevenLabs نہیں لگا)","pa_pk":"🔊 بیک اپ آواز (ElevenLabs نہیں لگا)","hi":"🔊 बैकअप आवाज़ (ElevenLabs नहीं लगा)","pa":"🔊 ਬੈਕਅੱਪ ਆਵਾਜ਼ (ElevenLabs ਨਹੀਂ ਲੱਗਾ)"},
 "voice_fail": {"en":"Voice could not be processed","ur":"آواز پروسیس نہیں ہو سکی","pa_pk":"آواز پروسیس نہیں ہو سکی","hi":"आवाज़ प्रोसेस नहीं हो सकी","pa":"ਆਵਾਜ਼ ਪ੍ਰੋਸੈਸ ਨਹੀਂ ਹੋ ਸਕੀ"},
 "voice_repeat": {"en":"This recording was already answered. Please record a new question.","ur":"اس ریکارڈنگ کا جواب پہلے دیا جا چکا ہے۔ براہ کرم نیا سوال ریکارڈ کریں۔","pa_pk":"ایس ریکارڈنگ دا جواب پہلاں دتا جا چکیا اے۔ نواں سوال ریکارڈ کرو۔","hi":"इस रिकॉर्डिंग का जवाब पहले दिया जा चुका है। कृपया नया प्रश्न रिकॉर्ड करें।","pa":"ਇਸ ਰਿਕਾਰਡਿੰਗ ਦਾ ਜਵਾਬ ਪਹਿਲਾਂ ਦਿੱਤਾ ਜਾ ਚੁੱਕਾ ਹੈ। ਕਿਰਪਾ ਕਰਕੇ ਨਵਾਂ ਸਵਾਲ ਰਿਕਾਰਡ ਕਰੋ।"},
 "voice_heard": {"en":"🎧 I heard you say:","ur":"🎧 میں نے سنا:","pa_pk":"🎧 میں سنیا:","hi":"🎧 मैंने सुना:","pa":"🎧 ਮੈਂ ਸੁਣਿਆ:"},
 "quick_replies": {"en":"Quick replies:","ur":"فوری جوابات:","pa_pk":"فوری جواب:","hi":"त्वरित जवाब:","pa":"ਤੁਰੰਤ ਜਵਾਬ:"},
 "qr1": {"en":"Tell me more","ur":"مزید بتائیں","pa_pk":"ہور دسو","hi":"और बताएं","pa":"ਹੋਰ ਦੱਸੋ"},
 "qr2": {"en":"Urea kab doon?","ur":"یوریا کب دوں؟","pa_pk":"یوریا کدوں دیواں؟","hi":"यूरिया कब दूं?","pa":"ਯੂਰੀਆ ਕਦੋਂ ਦੇਵਾਂ?"},
 "qr3": {"en":"Mausam kaisa rahega?","ur":"موسم کیسا رہے گا؟","pa_pk":"موسم کیہو جیہا رہے گا؟","hi":"मौसम कैसा रहेगा?","pa":"ਮੌਸਮ ਕਿਹੋ ਜਿਹਾ ਰਹੇਗਾ?"},
 "dont_know": {"en":"I don't know this yet. Save your question and an agriculture expert can review it.","ur":"مجھے یہ ابھی معلوم نہیں۔ اپنا سوال محفوظ کریں، زرعی ماہر اسے دیکھے گا۔","pa_pk":"مینوں ایہہ حالے پتہ نہیں۔ اپنا سوال محفوظ کرو، کھیتی ماہر ویکھے گا۔","hi":"मुझे यह अभी नहीं पता। अपना प्रश्न सहेजें, कृषि विशेषज्ञ इसे देखेगा।","pa":"ਮੈਨੂੰ ਇਹ ਹਾਲੇ ਨਹੀਂ ਪਤਾ। ਆਪਣਾ ਸਵਾਲ ਸੰਭਾਲੋ, ਖੇਤੀ ਮਾਹਰ ਇਸਨੂੰ ਦੇਖੇਗਾ।"},
 "send_expert": {"en":"📩 Send to expert","ur":"📩 ماہر کو بھیجیں","pa_pk":"📩 ماہر نوں بھیجو","hi":"📩 विशेषज्ञ को भेजें","pa":"📩 ਮਾਹਰ ਨੂੰ ਭੇਜੋ"},
 "last_correct": {"en":"Was the last answer correct?","ur":"کیا آخری جواب درست تھا؟","pa_pk":"کی آخری جواب ٹھیک سی؟","hi":"क्या आखिरी जवाब सही था?","pa":"ਕੀ ਆਖਰੀ ਜਵਾਬ ਸਹੀ ਸੀ?"},
 "correct": {"en":"Correct ✅","ur":"درست ✅","pa_pk":"ٹھیک ✅","hi":"सही ✅","pa":"ਸਹੀ ✅"},
 "incorrect": {"en":"Incorrect ❌","ur":"غلط ❌","pa_pk":"غلط ❌","hi":"गलत ❌","pa":"ਗਲਤ ❌"},
 "send_feedback": {"en":"Send feedback","ur":"رائے بھیجیں","pa_pk":"رائے بھیجو","hi":"प्रतिक्रिया भेजें","pa":"ਰਾਏ ਭੇਜੋ"},
 "disease_title": {"en":"📷 Crop Disease Detection","ur":"📷 فصل کی بیماری کی جانچ","pa_pk":"📷 فصل دی بیماری دی جانچ","hi":"📷 फसल रोग जांच","pa":"📷 ਫਸਲ ਦੀ ਬਿਮਾਰੀ ਜਾਂਚ"},
 "disease_intro": {"en":"Upload a clear, close-up wheat photo. AgriMind uses a trained AI model that checks 5 conditions: Healthy, Yellow Rust, Brown Rust, Septoria and Loose Smut. It is not a lab diagnosis — always confirm with an agriculture expert before spraying.","ur":"گندم کی صاف، قریبی تصویر اپ لوڈ کریں۔ ایگری مائنڈ تربیت یافتہ اے آئی ماڈل استعمال کرتا ہے جو 5 حالتیں جانچتا ہے: صحت مند، پیلی زنگ، بھوری زنگ، سیپٹوریا اور کانگیاری۔ یہ لیب تشخیص نہیں — اسپرے سے پہلے زرعی ماہر سے تصدیق کریں۔","pa_pk":"کنک دی صاف، نیڑے دی تصویر اپ لوڈ کرو۔ ایگری مائنڈ تربیت یافتہ اے آئی ماڈل ورتدا اے جیہڑا 5 حالتاں جانچدا اے: صحت مند، پیلی زنگ، بھوری زنگ، سیپٹوریا تے کانگیاری۔ ایہہ لیب تشخیص نہیں — سپرے توں پہلاں کھیتی ماہر توں تصدیق کرو۔","hi":"गेहूं की साफ, नज़दीकी तस्वीर अपलोड करें। AgriMind प्रशिक्षित AI मॉडल उपयोग करता है जो 5 स्थितियां जांचता है: स्वस्थ, पीला रतुआ, भूरा रतुआ, सेप्टोरिया और लूज़ स्मट। यह लैब निदान नहीं है — छिड़काव से पहले कृषि विशेषज्ञ से पुष्टि करें।","pa":"ਕਣਕ ਦੀ ਸਾਫ਼, ਨੇੜੇ ਦੀ ਤਸਵੀਰ ਅਪਲੋਡ ਕਰੋ। AgriMind ਸਿਖਲਾਈ ਪ੍ਰਾਪਤ AI ਮਾਡਲ ਵਰਤਦਾ ਹੈ ਜੋ 5 ਹਾਲਤਾਂ ਜਾਂਚਦਾ ਹੈ: ਸਿਹਤਮੰਦ, ਪੀਲੀ ਕੁੰਗੀ, ਭੂਰੀ ਕੁੰਗੀ, ਸੈਪਟੋਰੀਆ ਅਤੇ ਲੂਜ਼ ਸਮਟ। ਇਹ ਲੈਬ ਨਿਦਾਨ ਨਹੀਂ ਹੈ — ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਖੇਤੀ ਮਾਹਰ ਤੋਂ ਪੁਸ਼ਟੀ ਕਰੋ।"},
 "upload_tab": {"en":"🖼️ Upload photo","ur":"🖼️ تصویر اپ لوڈ کریں","pa_pk":"🖼️ تصویر اپ لوڈ کرو","hi":"🖼️ तस्वीर अपलोड करें","pa":"🖼️ ਤਸਵੀਰ ਅਪਲੋਡ ਕਰੋ"},
 "camera_tab": {"en":"📷 Camera scan","ur":"📷 کیمرہ اسکین","pa_pk":"📷 کیمرہ سکین","hi":"📷 कैमरा स्कैन","pa":"📷 ਕੈਮਰਾ ਸਕੈਨ"},
 "choose_photo": {"en":"Choose a leaf photo","ur":"پتے کی تصویر منتخب کریں","pa_pk":"پتے دی تصویر چنو","hi":"पत्ते की तस्वीर चुनें","pa":"ਪੱਤੇ ਦੀ ਤਸਵੀਰ ਚੁਣੋ"},
 "photo_fail": {"en":"Photo could not be opened. Try another clear photo.","ur":"تصویر نہیں کھل سکی۔ کوئی اور واضح تصویر آزمائیں۔","pa_pk":"تصویر نہیں کھل سکی۔ کوئی ہور صاف تصویر آزماؤ۔","hi":"फोटो नहीं खुल सकी। कोई और साफ़ फोटो आज़माएं।","pa":"ਫੋਟੋ ਨਹੀਂ ਖੁੱਲ੍ਹ ਸਕੀ। ਕੋਈ ਹੋਰ ਸਾਫ਼ ਫੋਟੋ ਅਜ਼ਮਾਓ।"},
 "scan_camera": {"en":"Scan a leaf with your camera","ur":"کیمرے سے پتا اسکین کریں","pa_pk":"کیمرے نال پتہ سکین کرو","hi":"कैमरे से पत्ता स्कैन करें","pa":"ਕੈਮਰੇ ਨਾਲ ਪੱਤਾ ਸਕੈਨ ਕਰੋ"},
 "your_photo": {"en":"Your leaf photo","ur":"آپ کے پتے کی تصویر","pa_pk":"تہاڈے پتے دی تصویر","hi":"आपके पत्ते की तस्वीर","pa":"ਤੁਹਾਡੇ ਪੱਤੇ ਦੀ ਤਸਵੀਰ"},
 "analyze": {"en":"🔍 Analyze Image","ur":"🔍 تصویر جانچیں","pa_pk":"🔍 تصویر جانچو","hi":"🔍 तस्वीर जांचें","pa":"🔍 ਤਸਵੀਰ ਜਾਂਚੋ"},
 "scanning": {"en":"Scanning leaf…","ur":"پتا اسکین ہو رہا ہے…","pa_pk":"پتہ سکین ہو رہیا اے…","hi":"पत्ता स्कैन हो रहा है…","pa":"ਪੱਤਾ ਸਕੈਨ ਹੋ ਰਿਹਾ ਹੈ…"},
 "possible_yellow": {"en":"Possible Yellow Rust","ur":"ممکنہ پیلی زنگ (یلو رسٹ)","pa_pk":"ممکنہ پیلی زنگ (یلو رسٹ)","hi":"संभावित पीला रतुआ","pa":"ਸੰਭਾਵਿਤ ਪੀਲੀ ਕੁੰਗੀ"},
 "possible_brown": {"en":"Possible Brown Rust","ur":"ممکنہ بھوری زنگ (براؤن رسٹ)","pa_pk":"ممکنہ بھوری زنگ (براؤن رسٹ)","hi":"संभावित भूरा रतुआ","pa":"ਸੰਭਾਵਿਤ ਭੂਰੀ ਕੁੰਗੀ"},
 "possible_septoria": {"en":"Possible Septoria","ur":"ممکنہ سیپٹوریا","pa_pk":"ممکنہ سیپٹوریا","hi":"संभावित सेप्टोरिया","pa":"ਸੰਭਾਵਿਤ ਸੈਪਟੋਰੀਆ"},
 "possible_smut": {"en":"Possible Loose Smut","ur":"ممکنہ کانگیاری (لوز سمٹ)","pa_pk":"ممکنہ کانگیاری (لوز سمٹ)","hi":"संभावित लूज़ स्मट","pa":"ਸੰਭਾਵਿਤ ਲੂਜ਼ ਸਮਟ"},
 "looks_healthy": {"en":"Looks Healthy","ur":"صحت مند لگ رہا ہے","pa_pk":"صحت مند لگ رہیا اے","hi":"स्वस्थ लग रहा है","pa":"ਸਿਹਤਮੰਦ ਲੱਗ ਰਿਹਾ ਹੈ"},
 "disease_crop": {"en":"Select crop for disease check","ur":"بیماری جانچ کے لیے فصل منتخب کریں","pa_pk":"بیماری جانچ لئی فصل چنو","hi":"रोग जांच के लिए फसल चुनें","pa":"ਬਿਮਾਰੀ ਜਾਂਚ ਲਈ ਫਸਲ ਚੁਣੋ"},
 "crop_wheat": {"en":"🌾 Wheat","ur":"🌾 گندم","pa_pk":"🌾 کنک","hi":"🌾 गेहूं","pa":"🌾 ਕਣਕ"},
 "crop_maize": {"en":"🌽 Maize","ur":"🌽 مکئی","pa_pk":"🌽 مکئی","hi":"🌽 मक्का","pa":"🌽 ਮੱਕੀ"},
 "possible_common_rust": {"en":"Possible Common Rust","ur":"ممکنہ عام زنگ (کامن رسٹ)","pa_pk":"ممکنہ عام زنگ (کامن رسٹ)","hi":"संभावित कॉमन रस्ट","pa":"ਸੰਭਾਵਿਤ ਕਾਮਨ ਰਸਟ"},
 "possible_gray_spot": {"en":"Possible Gray Leaf Spot","ur":"ممکنہ گرے لیف سپاٹ","pa_pk":"ممکنہ گرے لیف سپاٹ","hi":"संभावित ग्रे लीफ स्पॉट","pa":"ਸੰਭਾਵਿਤ ਗ੍ਰੇ ਲੀਫ ਸਪਾਟ"},
 "possible_blight": {"en":"Possible Northern Leaf Blight","ur":"ممکنہ ناردرن لیف بلائٹ","pa_pk":"ممکنہ ناردرن لیف بلائٹ","hi":"संभावित नॉर्दर्न लीफ ब्लाइट","pa":"ਸੰਭਾਵਿਤ ਨਾਰਦਰਨ ਲੀਫ ਬਲਾਈਟ"},
 "disease_intro_maize": {"en":"Upload a clear, close-up maize leaf photo. AgriMind uses a trained AI model that checks 4 conditions: Healthy, Common Rust, Gray Leaf Spot and Northern Leaf Blight. It is not a lab diagnosis — always confirm with an agriculture expert before spraying.","ur":"مکئی کے پتے کی صاف، قریبی تصویر اپ لوڈ کریں۔ ایگری مائنڈ تربیت یافتہ اے آئی ماڈل استعمال کرتا ہے جو 4 حالتیں جانچتا ہے: صحت مند، عام زنگ، گرے لیف سپاٹ اور ناردرن لیف بلائٹ۔ یہ لیب تشخیص نہیں — اسپرے سے پہلے زرعی ماہر سے تصدیق کریں۔","pa_pk":"مکئی دے پتے دی صاف، نیڑے دی تصویر اپ لوڈ کرو۔ ایگری مائنڈ تربیت یافتہ اے آئی ماڈل ورتدا اے جیہڑا 4 حالتاں جانچدا اے: صحت مند، عام زنگ، گرے لیف سپاٹ تے ناردرن لیف بلائٹ۔ ایہہ لیب تشخیص نہیں — سپرے توں پہلاں کھیتی ماہر توں تصدیق کرو۔","hi":"मक्का के पत्ते की साफ, नज़दीकी तस्वीर अपलोड करें। AgriMind प्रशिक्षित AI मॉडल उपयोग करता है जो 4 स्थितियां जांचता है: स्वस्थ, कॉमन रस्ट, ग्रे लीफ स्पॉट और नॉर्दर्न लीफ ब्लाइट। यह लैब निदान नहीं है — छिड़काव से पहले कृषि विशेषज्ञ से पुष्टि करें।","pa":"ਮੱਕੀ ਦੇ ਪੱਤੇ ਦੀ ਸਾਫ਼, ਨੇੜੇ ਦੀ ਤਸਵੀਰ ਅਪਲੋਡ ਕਰੋ। AgriMind ਸਿਖਲਾਈ ਪ੍ਰਾਪਤ AI ਮਾਡਲ ਵਰਤਦਾ ਹੈ ਜੋ 4 ਹਾਲਤਾਂ ਜਾਂਚਦਾ ਹੈ: ਸਿਹਤਮੰਦ, ਕਾਮਨ ਰਸਟ, ਗ੍ਰੇ ਲੀਫ ਸਪਾਟ ਅਤੇ ਨਾਰਦਰਨ ਲੀਫ ਬਲਾਈਟ। ਇਹ ਲੈਬ ਨਿਦਾਨ ਨਹੀਂ ਹੈ — ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਖੇਤੀ ਮਾਹਰ ਤੋਂ ਪੁਸ਼ਟੀ ਕਰੋ।"},
 "confidence": {"en":"confidence","ur":"اعتماد","pa_pk":"اعتماد","hi":"विश्वास","pa":"ਭਰੋਸਾ"},
 "detected": {"en":"detected","ur":"پائی گئی","pa_pk":"لبھی","hi":"पाया गया","pa":"ਮਿਲਿਆ"},
 "sev_severe": {"en": "High confidence result — confirm with an expert today before spraying.", "ur": "نتیجے پر اعتماد زیادہ ہے — اسپرے سے پہلے آج ہی ماہر سے تصدیق کریں۔", "pa_pk": "نتیجے تے اعتماد ودھ اے — سپرے توں پہلاں اج ای ماہر توں تصدیق کرو۔", "hi": "परिणाम पर विश्वास अधिक है — छिड़काव से पहले आज ही विशेषज्ञ से पुष्टि करें।", "pa": "ਨਤੀਜੇ 'ਤੇ ਭਰੋਸਾ ਵੱਧ ਹੈ — ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਅੱਜ ਹੀ ਮਾਹਰ ਤੋਂ ਪੁਸ਼ਟੀ ਕਰੋ।"},
 "sev_moderate": {"en": "Lower confidence result — monitor closely and confirm with an expert.", "ur": "نتیجے پر اعتماد کم ہے — قریب سے نگرانی کریں اور ماہر سے تصدیق کریں۔", "pa_pk": "نتیجے تے اعتماد گھٹ اے — نیڑے توں نگرانی کرو تے ماہر توں تصدیق کرو۔", "hi": "परिणाम पर विश्वास कम है — करीब से निगरानी करें और विशेषज्ञ से पुष्टि करें।", "pa": "ਨਤੀਜੇ 'ਤੇ ਭਰੋਸਾ ਘੱਟ ਹੈ — ਨੇੜੇ ਤੋਂ ਨਿਗਰਾਨੀ ਕਰੋ ਅਤੇ ਮਾਹਰ ਤੋਂ ਪੁਸ਼ਟੀ ਕਰੋ।"},
 "sev_healthy": {"en":"No disease signs in this photo. Keep scouting weekly.","ur":"اس تصویر میں بیماری کی علامت نہیں۔ ہر ہفتے دیکھتے رہیں۔","pa_pk":"ایس تصویر وچ بیماری دی نشانی نہیں۔ ہر ہفتے ویکھدے رہو۔","hi":"इस तस्वीर में रोग के लक्षण नहीं हैं। हर हफ्ते देखते रहें।","pa":"ਇਸ ਤਸਵੀਰ ਵਿੱਚ ਬਿਮਾਰੀ ਦੇ ਲੱਛਣ ਨਹੀਂ ਹਨ। ਹਰ ਹਫ਼ਤੇ ਦੇਖਦੇ ਰਹੋ।"},
 "trained_model": {"en":"🤖 Trained model — ","ur":"🤖 تربیت یافتہ ماڈل — ","pa_pk":"🤖 تربیت یافتہ ماڈل — ","hi":"🤖 प्रशिक्षित मॉडल — ","pa":"🤖 ਸਿਖਲਾਈ ਪ੍ਰਾਪਤ ਮਾਡਲ — "},
 "leaf_colours": {"en":"Leaf colours — Green {g}%, Yellow {y}%, Brown {b}%","ur":"پتے کے رنگ — سبز {g}%، پیلا {y}%، بھورا {b}%","pa_pk":"پتے دے رنگ — ہرا {g}%، پیلا {y}%، بھورا {b}%","hi":"पत्ते के रंग — हरा {g}%, पीला {y}%, भूरा {b}%","pa":"ਪੱਤੇ ਦੇ ਰੰਗ — ਹਰਾ {g}%, ਪੀਲਾ {y}%, ਭੂਰਾ {b}%"},
 "solution": {"en":"### 💡 Solution","ur":"### 💡 حل","pa_pk":"### 💡 حل","hi":"### 💡 समाधान","pa":"### 💡 ਹੱਲ"},
 "prevention": {"en":"### 🛡️ Prevention","ur":"### 🛡️ بچاؤ","pa_pk":"### 🛡️ بچاؤ","hi":"### 🛡️ रोकथाम","pa":"### 🛡️ ਰੋਕਥਾਮ"},
 "ai_looking": {"en":"Kisan Dost AI is looking at your leaf…","ur":"کسان دوست اے آئی آپ کا پتا دیکھ رہا ہے…","pa_pk":"کسان دوست اے آئی تہاڈا پتہ ویکھ رہیا اے…","hi":"किसान दोस्त AI आपका पत्ता देख रहा है…","pa":"ਕਿਸਾਨ ਦੋਸਤ AI ਤੁਹਾਡਾ ਪੱਤਾ ਦੇਖ ਰਿਹਾ ਹੈ…"},
 "ai_opinion": {"en":"### 🤖 Kisan Dost AI opinion","ur":"### 🤖 کسان دوست اے آئی کی رائے","pa_pk":"### 🤖 کسان دوست اے آئی دی رائے","hi":"### 🤖 किसान दोस्त AI की राय","pa":"### 🤖 ਕਿਸਾਨ ਦੋਸਤ AI ਦੀ ਰਾਏ"},
 "ai_opinion_note": {"en":"AI opinion from the photo — not a lab diagnosis. Confirm with an agriculture expert before spraying.","ur":"تصویر سے اے آئی کی رائے — لیب تشخیص نہیں۔ اسپرے سے پہلے زرعی ماہر سے تصدیق کریں۔","pa_pk":"تصویر توں اے آئی دی رائے — لیب تشخیص نہیں۔ سپرے توں پہلاں کھیتی ماہر توں تصدیق کرو۔","hi":"तस्वीर से AI की राय — लैब निदान नहीं। छिड़काव से पहले कृषि विशेषज्ञ से पुष्टि करें।","pa":"ਤਸਵੀਰ ਤੋਂ AI ਦੀ ਰਾਏ — ਲੈਬ ਨਿਦਾਨ ਨਹੀਂ। ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਖੇਤੀ ਮਾਹਰ ਤੋਂ ਪੁਸ਼ਟੀ ਕਰੋ।"},
 "suggested_questions_h": {"en":"### ❓ Suggested questions","ur":"### ❓ تجویز کردہ سوالات","pa_pk":"### ❓ تجویز کیتے سوال","hi":"### ❓ सुझाए गए प्रश्न","pa":"### ❓ ਸੁਝਾਏ ਸਵਾਲ"},
 "ask_in_ai": {"en":"ask in **AI Assistant**","ur":"**اے آئی اسسٹنٹ** میں پوچھیں","pa_pk":"**اے آئی مددگار** وچ پچھو","hi":"**AI सहायक** में पूछें","pa":"**AI ਸਹਾਇਕ** ਵਿੱਚ ਪੁੱਛੋ"},
 "result_correct": {"en":"Was this result correct?","ur":"کیا یہ نتیجہ درست تھا؟","pa_pk":"کی ایہہ نتیجہ ٹھیک سی؟","hi":"क्या यह परिणाम सही था?","pa":"ਕੀ ਇਹ ਨਤੀਜਾ ਸਹੀ ਸੀ?"},
 "what_actual": {"en":"What was it actually?","ur":"اصل میں یہ کیا تھا؟","pa_pk":"اصل وچ ایہہ کی سی؟","hi":"असल में यह क्या था?","pa":"ਅਸਲ ਵਿੱਚ ਇਹ ਕੀ ਸੀ?"},
 "crop_guide_title": {"en":"🌱 Crop Guide — Full Procedure","ur":"🌱 فصل گائیڈ — مکمل طریقہ","pa_pk":"🌱 فصل گائیڈ — پورا طریقہ","hi":"🌱 फसल गाइड — पूरी प्रक्रिया","pa":"🌱 ਫਸਲ ਗਾਈਡ — ਪੂਰੀ ਪ੍ਰਕਿਰਿਆ"},
 "crop_guide_intro": {"en":"Complete step-by-step procedure for starting a crop. General guidance for Pakistan conditions — confirm doses with your local agriculture department and soil test.","ur":"فصل شروع کرنے کا مکمل مرحلہ وار طریقہ۔ پاکستان کے حالات کے لیے عمومی رہنمائی — خوراک مقامی زرعی محکمے اور مٹی ٹیسٹ سے تصدیق کریں۔","pa_pk":"فصل شروع کرن دا پورا مرحلہ وار طریقہ۔ پاکستان دے حالات لئی عمومی رہنمائی — خوراک مقامی کھیتی محکمے تے مٹی ٹیسٹ توں تصدیق کرو۔","hi":"फसल शुरू करने की पूरी चरण-दर-चरण प्रक्रिया। पाकिस्तान की स्थितियों के लिए सामान्य मार्गदर्शन — मात्रा स्थानीय कृषि विभाग और मिट्टी जांच से पुष्टि करें।","pa":"ਫਸਲ ਸ਼ੁਰੂ ਕਰਨ ਦੀ ਪੂਰੀ ਕਦਮ-ਦਰ-ਕਦਮ ਪ੍ਰਕਿਰਿਆ। ਪਾਕਿਸਤਾਨ ਦੀਆਂ ਹਾਲਤਾਂ ਲਈ ਆਮ ਮਾਰਗਦਰਸ਼ਨ — ਮਾਤਰਾ ਸਥਾਨਕ ਖੇਤੀ ਵਿਭਾਗ ਅਤੇ ਮਿੱਟੀ ਜਾਂਚ ਤੋਂ ਪੁਸ਼ਟੀ ਕਰੋ।"},
 "select_crop": {"en":"Select crop","ur":"فصل منتخب کریں","pa_pk":"فصل چنو","hi":"फसल चुनें","pa":"ਫਸਲ ਚੁਣੋ"},
 "step_season": {"en":"🗓️ Season","ur":"🗓️ موسم","pa_pk":"🗓️ موسم","hi":"🗓️ मौसम","pa":"🗓️ ਮੌਸਮ"},
 "step_land": {"en":"🚜 Land preparation & ploughing","ur":"🚜 زمین کی تیاری اور ہل چلانا","pa_pk":"🚜 زمین دی تیاری تے ہل واہنا","hi":"🚜 ज़मीन की तैयारी और जुताई","pa":"🚜 ਜ਼ਮੀਨ ਦੀ ਤਿਆਰੀ ਅਤੇ ਵਾਹੀ"},
 "step_seed": {"en":"🌰 Seed quantity","ur":"🌰 بیج کی مقدار","pa_pk":"🌰 بیج دی مقدار","hi":"🌰 बीज की मात्रा","pa":"🌰 ਬੀਜ ਦੀ ਮਾਤਰਾ"},
 "step_sowing": {"en":"🌱 Sowing method","ur":"🌱 بوائی کا طریقہ","pa_pk":"🌱 بجائی دا طریقہ","hi":"🌱 बुवाई का तरीका","pa":"🌱 ਬਿਜਾਈ ਦਾ ਤਰੀਕਾ"},
 "step_water": {"en":"💧 First irrigation","ur":"💧 پہلا پانی","pa_pk":"💧 پہلا پانی","hi":"💧 पहला पानी","pa":"💧 ਪਹਿਲਾ ਪਾਣੀ"},
 "step_fertilizer": {"en":"🧪 Fertilizer","ur":"🧪 کھاد","pa_pk":"🧪 کھاد","hi":"🧪 खाद","pa":"🧪 ਖਾਦ"},
 "step_care": {"en":"🛡️ Crop care & protection","ur":"🛡️ فصل کی دیکھ بھال اور حفاظت","pa_pk":"🛡️ فصل دی دیکھ بھال تے حفاظت","hi":"🛡️ फसल की देखभाल और सुरक्षा","pa":"🛡️ ਫਸਲ ਦੀ ਦੇਖਭਾਲ ਅਤੇ ਸੁਰੱਖਿਆ"},
 "step_harvest": {"en":"🌾 Harvest","ur":"🌾 کٹائی","pa_pk":"🌾 وڈھائی","hi":"🌾 कटाई","pa":"🌾 ਵਾਢੀ"},
 "weather_title": {"en":"🌦️ Weather Insights","ur":"🌦️ موسم کی تفصیل","pa_pk":"🌦️ موسم دی تفصیل","hi":"🌦️ मौसम विवरण","pa":"🌦️ ਮੌਸਮ ਵੇਰਵਾ"},
 "get_weather": {"en":"Get weather","ur":"موسم دیکھیں","pa_pk":"موسم ویکھو","hi":"मौसम देखें","pa":"ਮੌਸਮ ਦੇਖੋ"},
 "temp_plain": {"en":"Temperature","ur":"درجہ حرارت","pa_pk":"درجہ حرارت","hi":"तापमान","pa":"ਤਾਪਮਾਨ"},
 "humidity_plain": {"en":"Humidity","ur":"نمی","pa_pk":"نمی","hi":"नमी","pa":"ਨਮੀ"},
 "wind_plain": {"en":"Wind","ur":"ہوا","pa_pk":"ہوا","hi":"हवा","pa":"ਹਵਾ"},
 "next_3_days": {"en":"Next 3 days","ur":"اگلے 3 دن","pa_pk":"اگلے 3 دن","hi":"अगले 3 दिन","pa":"ਅਗਲੇ 3 ਦਿਨ"},
 "day_line": {"en":"Max {tmax}°C, Min {tmin}°C, Rain chance {rain}%","ur":"زیادہ سے زیادہ {tmax}°C، کم سے کم {tmin}°C، بارش کا امکان {rain}%","pa_pk":"ودھ توں ودھ {tmax}°C، گھٹ توں گھٹ {tmin}°C، مینہ دا امکان {rain}%","hi":"अधिकतम {tmax}°C, न्यूनतम {tmin}°C, बारिश की संभावना {rain}%","pa":"ਵੱਧ ਤੋਂ ਵੱਧ {tmax}°C, ਘੱਟ ਤੋਂ ਘੱਟ {tmin}°C, ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ {rain}%"},
 "fertilizer_title": {"en":"🧪 Fertilizer Guide","ur":"🧪 کھاد گائیڈ","pa_pk":"🧪 کھاد گائیڈ","hi":"🧪 खाद गाइड","pa":"🧪 ਖਾਦ ਗਾਈਡ"},
 "acres": {"en":"Acres","ur":"ایکڑ","pa_pk":"ایکڑ","hi":"एकड़","pa":"ਏਕੜ"},
 "soil_condition": {"en":"Soil condition","ur":"مٹی کی حالت","pa_pk":"مٹی دی حالت","hi":"मिट्टी की स्थिति","pa":"ਮਿੱਟੀ ਦੀ ਹਾਲਤ"},
 "soil_weak": {"en":"Kamzor (weak)","ur":"کمزور","pa_pk":"کمزور","hi":"कमज़ोर","pa":"ਕਮਜ਼ੋਰ"},
 "soil_medium": {"en":"Darmiyani (medium)","ur":"درمیانی","pa_pk":"درمیانی","hi":"मध्यम","pa":"ਦਰਮਿਆਨੀ"},
 "soil_good": {"en":"Achi (good)","ur":"اچھی","pa_pk":"چنگی","hi":"अच्छी","pa":"ਚੰਗੀ"},
 "calc_fertilizer": {"en":"Calculate fertilizer","ur":"کھاد کا حساب لگائیں","pa_pk":"کھاد دا حساب لاؤ","hi":"खाद की गणना करें","pa":"ਖਾਦ ਦੀ ਗਣਨਾ ਕਰੋ"},
 "fert_result": {"en":"DAP: about **{dap} bags** · Urea: about **{urea} bags** for {acres} acre(s).","ur":"ڈی اے پی: تقریباً **{dap} بوریاں** · یوریا: تقریباً **{urea} بوریاں**، {acres} ایکڑ کے لیے۔","pa_pk":"ڈی اے پی: لگ بھگ **{dap} بوریاں** · یوریا: لگ بھگ **{urea} بوریاں**، {acres} ایکڑ لئی۔","hi":"DAP: लगभग **{dap} बोरी** · यूरिया: लगभग **{urea} बोरी**, {acres} एकड़ के लिए।","pa":"DAP: ਲਗਭਗ **{dap} ਬੋਰੀਆਂ** · ਯੂਰੀਆ: ਲਗਭਗ **{urea} ਬੋਰੀਆਂ**, {acres} ਏਕੜ ਲਈ।"},
 "fert_note": {"en":"Apply DAP at sowing. Apply urea in two splits with irrigation. A soil test gives the most accurate dose.","ur":"ڈی اے پی بوائی پر ڈالیں۔ یوریا دو حصوں میں پانی کے ساتھ ڈالیں۔ مٹی کا ٹیسٹ سب سے درست خوراک دیتا ہے۔","pa_pk":"ڈی اے پی بجائی تے پاؤ۔ یوریا دو حصیاں وچ پانی نال پاؤ۔ مٹی دا ٹیسٹ سب توں ٹھیک خوراک دیندا اے۔","hi":"DAP बुवाई पर डालें। यूरिया दो भागों में पानी के साथ डालें। मिट्टी जांच सबसे सही मात्रा देती है।","pa":"DAP ਬਿਜਾਈ 'ਤੇ ਪਾਓ। ਯੂਰੀਆ ਦੋ ਹਿੱਸਿਆਂ ਵਿੱਚ ਪਾਣੀ ਨਾਲ ਪਾਓ। ਮਿੱਟੀ ਜਾਂਚ ਸਭ ਤੋਂ ਸਹੀ ਮਾਤਰਾ ਦਿੰਦੀ ਹੈ।"},
 "market_title": {"en":"💰 Market Insights & Profit Calculator","ur":"💰 منڈی اور منافع کیلکولیٹر","pa_pk":"💰 منڈی تے منافع کیلکولیٹر","hi":"💰 मंडी और लाभ कैलकुलेटर","pa":"💰 ਮੰਡੀ ਅਤੇ ਮੁਨਾਫ਼ਾ ਕੈਲਕੁਲੇਟਰ"},
 "mandi_city": {"en":"Mandi city","ur":"منڈی کا شہر","pa_pk":"منڈی دا شہر","hi":"मंडी का शहर","pa":"ਮੰਡੀ ਦਾ ਸ਼ਹਿਰ"},
 "get_rate": {"en":"📈 Get today's live mandi rate","ur":"📈 آج کا لائیو منڈی ریٹ دیکھیں","pa_pk":"📈 اج دا لائیو منڈی ریٹ ویکھو","hi":"📈 आज का लाइव मंडी भाव देखें","pa":"📈 ਅੱਜ ਦਾ ਲਾਈਵ ਮੰਡੀ ਭਾਅ ਦੇਖੋ"},
 "rate_line": {"en":"wheat **Rs {price:,} per maund** (source: {source})","ur":"گندم **{price:,} روپے فی من** (ماخذ: {source})","pa_pk":"کنک **{price:,} روپے فی من** (ماخذ: {source})","hi":"गेहूं **{price:,} रुपये प्रति मन** (स्रोत: {source})","pa":"ਕਣਕ **{price:,} ਰੁਪਏ ਪ੍ਰਤੀ ਮਣ** (ਸਰੋਤ: {source})"},
 "yield_label": {"en":"Expected yield (maund/acre)","ur":"متوقع پیداوار (من فی ایکڑ)","pa_pk":"متوقع پیداوار (من فی ایکڑ)","hi":"अपेक्षित उपज (मन प्रति एकड़)","pa":"ਅਪੇਖਿਤ ਉਪਜ (ਮਣ ਪ੍ਰਤੀ ਏਕੜ)"},
 "price_label": {"en":"Price (Rs/maund)","ur":"قیمت (روپے فی من)","pa_pk":"قیمت (روپے فی من)","hi":"कीमत (रुपये प्रति मन)","pa":"ਕੀਮਤ (ਰੁਪਏ ਪ੍ਰਤੀ ਮਣ)"},
 "cost_label": {"en":"Total cost (Rs)","ur":"کل لاگت (روپے)","pa_pk":"کل لاگت (روپے)","hi":"कुल लागत (रुपये)","pa":"ਕੁੱਲ ਲਾਗਤ (ਰੁਪਏ)"},
 "calc_profit": {"en":"Calculate profit","ur":"منافع کا حساب لگائیں","pa_pk":"منافع دا حساب لاؤ","hi":"लाभ की गणना करें","pa":"ਮੁਨਾਫ਼ੇ ਦੀ ਗਣਨਾ ਕਰੋ"},
 "total_income": {"en":"Total income","ur":"کل آمدنی","pa_pk":"کل آمدنی","hi":"कुल आय","pa":"ਕੁੱਲ ਆਮਦਨ"},
 "total_cost": {"en":"Total cost","ur":"کل لاگت","pa_pk":"کل لاگت","hi":"कुल लागत","pa":"ਕੁੱਲ ਲਾਗਤ"},
 "expected_profit": {"en":"Expected profit","ur":"متوقع منافع","pa_pk":"متوقع منافع","hi":"अपेक्षित लाभ","pa":"ਅਪੇਖਿਤ ਮੁਨਾਫ਼ਾ"},
 "breakeven": {"en":"Break-even yield: **{y} maund/acre**","ur":"برابری کی پیداوار: **{y} من فی ایکڑ**","pa_pk":"برابری دی پیداوار: **{y} من فی ایکڑ**","hi":"बराबरी उपज: **{y} मन प्रति एकड़**","pa":"ਬਰਾਬਰੀ ਉਪਜ: **{y} ਮਣ ਪ੍ਰਤੀ ਏਕੜ**"},
 "calendar_title": {"en":"📅 Farming Calendar","ur":"📅 فارمنگ کیلنڈر","pa_pk":"📅 کھیتی کیلنڈر","hi":"📅 खेती कैलेंडर","pa":"📅 ਖੇਤੀ ਕੈਲੰਡਰ"},
 "sowing_date": {"en":"Sowing date","ur":"بوائی کی تاریخ","pa_pk":"بجائی دی تاریخ","hi":"बुवाई की तारीख","pa":"ਬਿਜਾਈ ਦੀ ਤਾਰੀਖ਼"},
 "show_schedule": {"en":"Show schedule","ur":"شیڈول دکھائیں","pa_pk":"شیڈول وکھاؤ","hi":"शेड्यूल दिखाएं","pa":"ਸ਼ਡਿਊਲ ਦਿਖਾਓ"},
 "crop_age": {"en":"Crop age: **{d} days**","ur":"فصل کی عمر: **{d} دن**","pa_pk":"فصل دی عمر: **{d} دن**","hi":"फसल की उम्र: **{d} दिन**","pa":"ਫਸਲ ਦੀ ਉਮਰ: **{d} ਦਿਨ**"},
 "next_task": {"en":"Next task","ur":"اگلا کام","pa_pk":"اگلا کم","hi":"अगला काम","pa":"ਅਗਲਾ ਕੰਮ"},
 "on_word": {"en":"on","ur":"کو","pa_pk":"نوں","hi":"को","pa":"ਨੂੰ"},
 "day_word": {"en":"day","ur":"دن","pa_pk":"دن","hi":"दिन","pa":"ਦਿਨ"},
 "alerts_title": {"en":"🔔 Harvest Weather Alerts","ur":"🔔 فصل کے موسم الرٹ","pa_pk":"🔔 فصل دے موسم الرٹ","hi":"🔔 फसल मौसम अलर्ट","pa":"🔔 ਫਸਲ ਮੌਸਮ ਅਲਰਟ"},
 "alerts_intro": {"en":"When your crop is ripe and bad weather is coming, AgriMind can warn you before the damage happens. Register once — we check the forecast for your city.","ur":"جب فصل پک جائے اور خراب موسم آ رہا ہو تو ایگری مائنڈ نقصان سے پہلے خبردار کر سکتا ہے۔ ایک بار رجسٹر کریں — ہم آپ کے شہر کی پیش گوئی دیکھتے رہیں گے۔","pa_pk":"جدوں فصل پک جاوے تے خراب موسم آ رہیا ہووے تے ایگری مائنڈ نقصان توں پہلاں خبردار کر سکدا اے۔ اک واری رجسٹر کرو — اسی تہاڈے شہر دی پیش گوئی ویکھدے رہواں گے۔","hi":"जब फसल पक जाए और खराब मौसम आ रहा हो तो AgriMind नुकसान से पहले चेतावनी दे सकता है। एक बार दर्ज करें — हम आपके शहर का पूर्वानुमान देखते रहेंगे।","pa":"ਜਦੋਂ ਫਸਲ ਪੱਕ ਜਾਵੇ ਅਤੇ ਖਰਾਬ ਮੌਸਮ ਆ ਰਿਹਾ ਹੋਵੇ ਤਾਂ AgriMind ਨੁਕਸਾਨ ਤੋਂ ਪਹਿਲਾਂ ਚੇਤਾਵਨੀ ਦੇ ਸਕਦਾ ਹੈ। ਇੱਕ ਵਾਰ ਦਰਜ ਕਰੋ — ਅਸੀਂ ਤੁਹਾਡੇ ਸ਼ਹਿਰ ਦਾ ਪੂਰਵ ਅਨੁਮਾਨ ਦੇਖਦੇ ਰਹਾਂਗੇ।"},
 "your_email": {"en":"Your email","ur":"آپ کی ای میل","pa_pk":"تہاڈی ای میل","hi":"आपका ईमेल","pa":"ਤੁਹਾਡਾ ਈਮੇਲ"},
 "crop_label": {"en":"Crop","ur":"فصل","pa_pk":"فصل","hi":"फसल","pa":"ਫਸਲ"},
 "harvest_date": {"en":"Expected harvest date","ur":"کٹائی کی متوقع تاریخ","pa_pk":"وڈھائی دی متوقع تاریخ","hi":"कटाई की अपेक्षित तारीख","pa":"ਵਾਢੀ ਦੀ ਅਪੇਖਿਤ ਤਾਰੀਖ਼"},
 "register_alert": {"en":"Register email alert","ur":"ای میل الرٹ رجسٹر کریں","pa_pk":"ای میل الرٹ رجسٹر کرو","hi":"ईमेल अलर्ट दर्ज करें","pa":"ਈਮੇਲ ਅਲਰਟ ਦਰਜ ਕਰੋ"},
 "valid_email": {"en":"Please enter a valid email address.","ur":"براہ کرم درست ای میل لکھیں۔","pa_pk":"مہربانی کر کے ٹھیک ای میل لکھو۔","hi":"कृपया सही ईमेल लिखें।","pa":"ਕਿਰਪਾ ਕਰਕੇ ਸਹੀ ਈਮੇਲ ਲਿਖੋ।"},
 "check_risk_h": {"en":"Check harvest risk right now","ur":"ابھی فصل کا خطرہ دیکھیں","pa_pk":"ہنے فصل دا خطرہ ویکھو","hi":"अभी फसल का खतरा देखें","pa":"ਹੁਣੇ ਫਸਲ ਦਾ ਖਤਰਾ ਦੇਖੋ"},
 "check_risk": {"en":"Check risk for my city","ur":"میرے شہر کا خطرہ دیکھیں","pa_pk":"میرے شہر دا خطرہ ویکھو","hi":"मेरे शहर का खतरा देखें","pa":"ਮੇਰੇ ਸ਼ਹਿਰ ਦਾ ਖਤਰਾ ਦੇਖੋ"},
 "could_not_check": {"en":"Could not check","ur":"جانچ نہیں ہو سکی","pa_pk":"جانچ نہیں ہو سکی","hi":"जांच नहीं हो सकी","pa":"ਜਾਂਚ ਨਹੀਂ ਹੋ ਸਕੀ"},
 "chat_help": {"en":"Chat with Kisan Dost","ur":"کسان دوست سے بات کریں","pa_pk":"کسان دوست نال گل کرو","hi":"किसान दोस्त से बात करें","pa":"ਕਿਸਾਨ ਦੋਸਤ ਨਾਲ ਗੱਲ ਕਰੋ"},
 "float_greeting": {"en":"**Hello! I am Kisan Dost 🌱**","ur":"**السلام علیکم! میں کسان دوست ہوں 🌱**","pa_pk":"**السلام علیکم! میں کسان دوست آں 🌱**","hi":"**नमस्ते! मैं किसान दोस्त हूं 🌱**","pa":"**ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ! ਮੈਂ ਕਿਸਾਨ ਦੋਸਤ ਹਾਂ 🌱**"},
 "float_caption": {"en":"Ask me about crops, fertilizer, water, weather or disease.","ur":"فصل، کھاد، پانی، موسم یا بیماری کے بارے میں پوچھیں۔","pa_pk":"فصل، کھاد، پانی، موسم یا بیماری بارے پچھو۔","hi":"फसल, खाद, पानी, मौसम या रोग के बारे में पूछें।","pa":"ਫਸਲ, ਖਾਦ, ਪਾਣੀ, ਮੌਸਮ ਜਾਂ ਬਿਮਾਰੀ ਬਾਰੇ ਪੁੱਛੋ।"},
 "float_placeholder": {"en":"Type your question…","ur":"اپنا سوال لکھیں…","pa_pk":"اپنا سوال لکھو…","hi":"अपना प्रश्न लिखें…","pa":"ਆਪਣਾ ਸਵਾਲ ਲਿਖੋ…"},
 "send": {"en":"Send ➤","ur":"بھیجیں ➤","pa_pk":"بھیجو ➤","hi":"भेजें ➤","pa":"ਭੇਜੋ ➤"},
 "footer": {"en":"AgriMind AI · Grow Smarter. Farm Better. · Disease check is a trained-model estimate, not a lab diagnosis — confirm with an agriculture expert before spraying.","ur":"ایگری مائنڈ اے آئی · سمجھداری سے اگائیں، بہتر کھیتی کریں۔ · بیماری کی جانچ تربیت یافتہ ماڈل کا اندازہ ہے — اسپرے سے پہلے زرعی ماہر سے تصدیق کریں۔","pa_pk":"ایگری مائنڈ اے آئی · سمجھداری نال اگاؤ، ودھیا کھیتی کرو۔ · بیماری دی جانچ تربیت یافتہ ماڈل دا اندازہ اے — سپرے توں پہلاں کھیتی ماہر توں تصدیق کرو۔","hi":"AgriMind AI · समझदारी से उगाएं, बेहतर खेती करें। · रोग जांच प्रशिक्षित मॉडल का अनुमान है — छिड़काव से पहले कृषि विशेषज्ञ से पुष्टि करें।","pa":"AgriMind AI · ਸਮਝਦਾਰੀ ਨਾਲ ਉਗਾਓ, ਬਿਹਤਰ ਖੇਤੀ ਕਰੋ। · ਬਿਮਾਰੀ ਜਾਂਚ ਸਿਖਲਾਈ ਪ੍ਰਾਪਤ ਮਾਡਲ ਦਾ ਅਨੁਮਾਨ ਹੈ — ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਖੇਤੀ ਮਾਹਰ ਤੋਂ ਪੁਸ਼ਟੀ ਕਰੋ।"},
 "spray_irr_title": {"en":"💧 Spray & Irrigation Advisor","ur":"💧 اسپرے اور آبپاشی مشیر","pa_pk":"💧 سپرے تے پانی مشیر","hi":"💧 छिड़काव और सिंचाई सलाहकार","pa":"💧 ਛਿੜਕਾਅ ਅਤੇ ਸਿੰਚਾਈ ਸਲਾਹਕਾਰ"},
 "spray_irr_intro": {"en":"Live weather decides the best spray window and whether irrigation can wait. This is weather guidance only — AgriMind has no soil sensor, so always check soil moisture and crop stage too.","ur":"لائیو موسم اسپرے کا بہترین وقت اور آبپاشی کا فیصلہ بتاتا ہے۔ یہ صرف موسم کی رہنمائی ہے — ایگری مائنڈ کے پاس مٹی کا سینسر نہیں، اس لیے مٹی کی نمی اور فصل کا مرحلہ بھی دیکھیں۔","pa_pk":"لائیو موسم سپرے دا ودھیا ویلا تے پانی دا فیصلہ دسدا اے۔ ایہہ صرف موسم دی رہنمائی اے — ایگری مائنڈ کول مٹی دا سینسر نہیں، اس لئی مٹی دی نمی تے فصل دا مرحلہ وی ویکھو۔","hi":"लाइव मौसम छिड़काव का सबसे अच्छा समय और सिंचाई का फैसला बताता है। यह केवल मौसम मार्गदर्शन है — AgriMind के पास मिट्टी सेंसर नहीं है, इसलिए मिट्टी की नमी और फसल की अवस्था भी देखें।","pa":"ਲਾਈਵ ਮੌਸਮ ਛਿੜਕਾਅ ਦਾ ਸਭ ਤੋਂ ਵਧੀਆ ਸਮਾਂ ਅਤੇ ਸਿੰਚਾਈ ਦਾ ਫੈਸਲਾ ਦੱਸਦਾ ਹੈ। ਇਹ ਸਿਰਫ਼ ਮੌਸਮ ਮਾਰਗਦਰਸ਼ਨ ਹੈ — AgriMind ਕੋਲ ਮਿੱਟੀ ਸੈਂਸਰ ਨਹੀਂ ਹੈ, ਇਸ ਲਈ ਮਿੱਟੀ ਦੀ ਨਮੀ ਅਤੇ ਫਸਲ ਦੀ ਅਵਸਥਾ ਵੀ ਦੇਖੋ।"},
 "spray_heading": {"en":"🧴 Spray window","ur":"🧴 اسپرے کا وقت","pa_pk":"🧴 سپرے دا ویلا","hi":"🧴 छिड़काव का समय","pa":"🧴 ਛਿੜਕਾਅ ਦਾ ਸਮਾਂ"},
 "irr_heading": {"en":"💧 Irrigation","ur":"💧 آبپاشی","pa_pk":"💧 پانی","hi":"💧 सिंचाई","pa":"💧 ਸਿੰਚਾਈ"},
 "check_spray": {"en":"Check spray window","ur":"اسپرے کا وقت دیکھیں","pa_pk":"سپرے دا ویلا ویکھو","hi":"छिड़काव का समय देखें","pa":"ਛਿੜਕਾਅ ਦਾ ਸਮਾਂ ਦੇਖੋ"},
 "check_irrigation": {"en":"Check irrigation need","ur":"آبپاشی کی ضرورت دیکھیں","pa_pk":"پانی دی لوڑ ویکھو","hi":"सिंचाई की ज़रूरत देखें","pa":"ਸਿੰਚਾਈ ਦੀ ਲੋੜ ਦੇਖੋ"},
 "spray_good": {"en":"✅ Good time to spray — morning or evening is best.","ur":"✅ اسپرے کا اچھا وقت ہے — صبح یا شام بہترین ہے۔","pa_pk":"✅ سپرے دا چنگا ویلا اے — سویرے یا شام ودھیا اے۔","hi":"✅ छिड़काव का अच्छा समय है — सुबह या शाम सबसे अच्छी है।","pa":"✅ ਛਿੜਕਾਅ ਦਾ ਚੰਗਾ ਸਮਾਂ ਹੈ — ਸਵੇਰ ਜਾਂ ਸ਼ਾਮ ਸਭ ਤੋਂ ਵਧੀਆ ਹੈ।"},
 "spray_caution": {"en":"⚠️ Spray with caution — early morning is the safest window.","ur":"⚠️ احتیاط سے اسپرے کریں — صبح سویرے سب سے محفوظ وقت ہے۔","pa_pk":"⚠️ احتیاط نال سپرے کرو — سویرے سویرے سب توں محفوظ ویلا اے۔","hi":"⚠️ सावधानी से छिड़काव करें — सुबह जल्दी सबसे सुरक्षित समय है।","pa":"⚠️ ਸਾਵਧਾਨੀ ਨਾਲ ਛਿੜਕਾਅ ਕਰੋ — ਸਵੇਰੇ ਜਲਦੀ ਸਭ ਤੋਂ ਸੁਰੱਖਿਅਤ ਸਮਾਂ ਹੈ।"},
 "spray_avoid": {"en":"🚫 Do not spray now — wait for calmer, drier weather.","ur":"🚫 ابھی اسپرے نہ کریں — پرسکون، خشک موسم کا انتظار کریں۔","pa_pk":"🚫 ہنے سپرے نہ کرو — پرسکون، خشک موسم دی اڈیک کرو۔","hi":"🚫 अभी छिड़काव न करें — शांत, सूखे मौसम का इंतज़ार करें।","pa":"🚫 ਹੁਣੇ ਛਿੜਕਾਅ ਨਾ ਕਰੋ — ਸ਼ਾਂਤ, ਸੁੱਕੇ ਮੌਸਮ ਦੀ ਉਡੀਕ ਕਰੋ।"},
 "irr_needed": {"en":"💧 Irrigation likely needed soon — water in the morning or evening.","ur":"💧 آبپاشی جلد درکار لگتی ہے — صبح یا شام پانی دیں۔","pa_pk":"💧 پانی جلدی لوڑیندا لگدا اے — سویرے یا شام پانی دیو۔","hi":"💧 सिंचाई जल्द ज़रूरी लगती है — सुबह या शाम पानी दें।","pa":"💧 ਸਿੰਚਾਈ ਜਲਦੀ ਲੋੜੀਂਦੀ ਲੱਗਦੀ ਹੈ — ਸਵੇਰ ਜਾਂ ਸ਼ਾਮ ਪਾਣੀ ਦਿਓ।"},
 "irr_wait": {"en":"🌧️ Wait — rain is falling or likely soon.","ur":"🌧️ انتظار کریں — بارش ہو رہی ہے یا جلد امکان ہے۔","pa_pk":"🌧️ اڈیک کرو — مینہ پے رہیا اے یا جلدی امکان اے۔","hi":"🌧️ इंतज़ार करें — बारिश हो रही है या जल्द संभावना है।","pa":"🌧️ ਉਡੀਕ ਕਰੋ — ਮੀਂਹ ਪੈ ਰਿਹਾ ਹੈ ਜਾਂ ਜਲਦੀ ਸੰਭਾਵਨਾ ਹੈ।"},
 "irr_not_urgent": {"en":"✅ Irrigation does not look urgent — check soil moisture first.","ur":"✅ آبپاشی فوری نہیں لگتی — پہلے مٹی کی نمی دیکھیں۔","pa_pk":"✅ پانی فوری نہیں لگدا — پہلاں مٹی دی نمی ویکھو۔","hi":"✅ सिंचाई तत्काल नहीं लगती — पहले मिट्टी की नमी देखें।","pa":"✅ ਸਿੰਚਾਈ ਤੁਰੰਤ ਨਹੀਂ ਲੱਗਦੀ — ਪਹਿਲਾਂ ਮਿੱਟੀ ਦੀ ਨਮੀ ਦੇਖੋ।"},
 "irr_check_soil_v": {"en":"🔎 Check the soil moisture and crop stage, then decide.","ur":"🔎 مٹی کی نمی اور فصل کا مرحلہ دیکھ کر فیصلہ کریں۔","pa_pk":"🔎 مٹی دی نمی تے فصل دا مرحلہ ویکھ کے فیصلہ کرو۔","hi":"🔎 मिट्टी की नमी और फसल की अवस्था देखकर फैसला करें।","pa":"🔎 ਮਿੱਟੀ ਦੀ ਨਮੀ ਅਤੇ ਫਸਲ ਦੀ ਅਵਸਥਾ ਦੇਖ ਕੇ ਫੈਸਲਾ ਕਰੋ।"},
 "reasons_heading": {"en":"Why:","ur":"وجہ:","pa_pk":"وجہ:","hi":"कारण:","pa":"ਕਾਰਨ:"},
 "spray_raining_now": {"en":"It is raining now — spray would wash off the leaves.","ur":"ابھی بارش ہو رہی ہے — اسپرے پتوں سے دھل جائے گا۔","pa_pk":"ہنے مینہ پے رہیا اے — سپرے پتیاں توں دھل جاوے گا۔","hi":"अभी बारिश हो रही है — छिड़काव पत्तों से धुल जाएगा।","pa":"ਹੁਣੇ ਮੀਂਹ ਪੈ ਰਿਹਾ ਹੈ — ਛਿੜਕਾਅ ਪੱਤਿਆਂ ਤੋਂ ਧੁਲ ਜਾਵੇਗਾ।"},
 "spray_rain_high": {"en":"Rain chance today is {rain}% — spray may wash off before it works.","ur":"آج بارش کا امکان {rain}% ہے — اسپرے اثر سے پہلے دھل سکتا ہے۔","pa_pk":"اج مینہ دا امکان {rain}% اے — سپرے اثر توں پہلاں دھل سکدا اے۔","hi":"आज बारिश की संभावना {rain}% है — छिड़काव असर से पहले धुल सकता है।","pa":"ਅੱਜ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ {rain}% ਹੈ — ਛਿੜਕਾਅ ਅਸਰ ਤੋਂ ਪਹਿਲਾਂ ਧੁਲ ਸਕਦਾ ਹੈ।"},
 "spray_rain_medium": {"en":"Rain chance today is {rain}% — spray early and let it dry before any rain.","ur":"آج بارش کا امکان {rain}% ہے — جلدی اسپرے کریں اور بارش سے پہلے خشک ہونے دیں۔","pa_pk":"اج مینہ دا امکان {rain}% اے — جلدی سپرے کرو تے مینہ توں پہلاں سکن دیو۔","hi":"आज बारिश की संभावना {rain}% है — जल्दी छिड़काव करें और बारिश से पहले सूखने दें।","pa":"ਅੱਜ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ {rain}% ਹੈ — ਜਲਦੀ ਛਿੜਕਾਅ ਕਰੋ ਅਤੇ ਮੀਂਹ ਤੋਂ ਪਹਿਲਾਂ ਸੁੱਕਣ ਦਿਓ।"},
 "spray_rain_low": {"en":"Rain chance today is only {rain}% — spray will stay on the leaves.","ur":"آج بارش کا امکان صرف {rain}% ہے — اسپرے پتوں پر رہے گا۔","pa_pk":"اج مینہ دا امکان صرف {rain}% اے — سپرے پتیاں تے رہوے گا۔","hi":"आज बारिश की संभावना केवल {rain}% है — छिड़काव पत्तों पर रहेगा।","pa":"ਅੱਜ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ ਸਿਰਫ਼ {rain}% ਹੈ — ਛਿੜਕਾਅ ਪੱਤਿਆਂ 'ਤੇ ਰਹੇਗਾ।"},
 "spray_rain_tomorrow": {"en":"Rain chance tomorrow is {rain}% — finish spraying today if the crop needs it.","ur":"کل بارش کا امکان {rain}% ہے — ضرورت ہو تو اسپرے آج مکمل کریں۔","pa_pk":"کل مینہ دا امکان {rain}% اے — لوڑ ہووے تے سپرے اج مکمل کرو۔","hi":"कल बारिश की संभावना {rain}% है — ज़रूरत हो तो छिड़काव आज पूरा करें।","pa":"ਕੱਲ੍ਹ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ {rain}% ਹੈ — ਲੋੜ ਹੋਵੇ ਤਾਂ ਛਿੜਕਾਅ ਅੱਜ ਪੂਰਾ ਕਰੋ।"},
 "spray_wind_high": {"en":"Wind is {wind} km/h — spray will drift away and may harm nearby crops.","ur":"ہوا {wind} کلومیٹر فی گھنٹہ ہے — اسپرے اڑ جائے گا اور قریبی فصل کو نقصان پہنچ سکتا ہے۔","pa_pk":"ہوا {wind} کلومیٹر فی گھنٹہ اے — سپرے اڈ جاوے گا تے نیڑے دی فصل نوں نقصان ہو سکدا اے۔","hi":"हवा {wind} किमी/घंटा है — छिड़काव उड़ जाएगा और पास की फसल को नुकसान हो सकता है।","pa":"ਹਵਾ {wind} ਕਿਮੀ/ਘੰਟਾ ਹੈ — ਛਿੜਕਾਅ ਉੱਡ ਜਾਵੇਗਾ ਅਤੇ ਨੇੜੇ ਦੀ ਫਸਲ ਨੂੰ ਨੁਕਸਾਨ ਹੋ ਸਕਦਾ ਹੈ।"},
 "spray_wind_medium": {"en":"Wind is {wind} km/h — spray close to the crop and avoid drift.","ur":"ہوا {wind} کلومیٹر فی گھنٹہ ہے — فصل کے قریب اسپرے کریں اور اڑنے سے بچائیں۔","pa_pk":"ہوا {wind} کلومیٹر فی گھنٹہ اے — فصل دے نیڑے سپرے کرو تے اڈن توں بچاؤ۔","hi":"हवा {wind} किमी/घंटा है — फसल के पास छिड़काव करें और उड़ने से बचाएं।","pa":"ਹਵਾ {wind} ਕਿਮੀ/ਘੰਟਾ ਹੈ — ਫਸਲ ਦੇ ਨੇੜੇ ਛਿੜਕਾਅ ਕਰੋ ਅਤੇ ਉੱਡਣ ਤੋਂ ਬਚਾਓ।"},
 "spray_wind_calm": {"en":"Wind is only {wind} km/h — very calm air can keep spray hanging; a light breeze is safer.","ur":"ہوا صرف {wind} کلومیٹر فی گھنٹہ ہے — بہت پرسکون ہوا میں اسپرے ٹھہر سکتا ہے؛ ہلکی ہوا محفوظ ہے۔","pa_pk":"ہوا صرف {wind} کلومیٹر فی گھنٹہ اے — بہت پرسکون ہوا وچ سپرے ٹھہر سکدا اے؛ ہلکی ہوا محفوظ اے۔","hi":"हवा केवल {wind} किमी/घंटा है — बहुत शांत हवा में छिड़काव ठहर सकता है; हल्की हवा सुरक्षित है।","pa":"ਹਵਾ ਸਿਰਫ਼ {wind} ਕਿਮੀ/ਘੰਟਾ ਹੈ — ਬਹੁਤ ਸ਼ਾਂਤ ਹਵਾ ਵਿੱਚ ਛਿੜਕਾਅ ਠਹਿਰ ਸਕਦਾ ਹੈ; ਹਲਕੀ ਹਵਾ ਸੁਰੱਖਿਅਤ ਹੈ।"},
 "spray_wind_good": {"en":"Wind is {wind} km/h — good for even spray coverage.","ur":"ہوا {wind} کلومیٹر فی گھنٹہ ہے — یکساں اسپرے کے لیے اچھی ہے۔","pa_pk":"ہوا {wind} کلومیٹر فی گھنٹہ اے — یکساں سپرے لئی چنگی اے۔","hi":"हवा {wind} किमी/घंटा है — समान छिड़काव के लिए अच्छी है।","pa":"ਹਵਾ {wind} ਕਿਮੀ/ਘੰਟਾ ਹੈ — ਇਕਸਾਰ ਛਿੜਕਾਅ ਲਈ ਚੰਗੀ ਹੈ।"},
 "spray_heat_high": {"en":"Temperature is {temp}°C — spray evaporates fast and can scorch leaves. Wait for morning/evening.","ur":"درجہ حرارت {temp}°C ہے — اسپرے جلدی اڑتا ہے اور پتے جھلس سکتے ہیں۔ صبح/شام کا انتظار کریں۔","pa_pk":"درجہ حرارت {temp}°C اے — سپرے جلدی اڈدا اے تے پتے جھلس سکدے نیں۔ سویرے/شام دی اڈیک کرو۔","hi":"तापमान {temp}°C है — छिड़काव जल्दी उड़ता है और पत्ते झुलस सकते हैं। सुबह/शाम का इंतज़ार करें।","pa":"ਤਾਪਮਾਨ {temp}°C ਹੈ — ਛਿੜਕਾਅ ਜਲਦੀ ਉੱਡਦਾ ਹੈ ਅਤੇ ਪੱਤੇ ਝੁਲਸ ਸਕਦੇ ਹਨ। ਸਵੇਰ/ਸ਼ਾਮ ਦੀ ਉਡੀਕ ਕਰੋ।"},
 "spray_heat_medium": {"en":"Temperature is {temp}°C — spray in the morning or evening, not midday.","ur":"درجہ حرارت {temp}°C ہے — صبح یا شام اسپرے کریں، دوپہر کو نہیں۔","pa_pk":"درجہ حرارت {temp}°C اے — سویرے یا شام سپرے کرو، دوپہر نوں نہیں۔","hi":"तापमान {temp}°C है — सुबह या शाम छिड़काव करें, दोपहर को नहीं।","pa":"ਤਾਪਮਾਨ {temp}°C ਹੈ — ਸਵੇਰ ਜਾਂ ਸ਼ਾਮ ਛਿੜਕਾਅ ਕਰੋ, ਦੁਪਹਿਰ ਨੂੰ ਨਹੀਂ।"},
 "spray_humidity_low": {"en":"Humidity is {humidity}% — dry air makes spray droplets evaporate quickly.","ur":"نمی {humidity}% ہے — خشک ہوا اسپرے کے قطروں کو جلدی اڑا دیتی ہے۔","pa_pk":"نمی {humidity}% اے — خشک ہوا سپرے دے قطریاں نوں جلدی اڈا دیندی اے۔","hi":"नमी {humidity}% है — सूखी हवा छिड़काव की बूंदों को जल्दी उड़ा देती है।","pa":"ਨਮੀ {humidity}% ਹੈ — ਸੁੱਕੀ ਹਵਾ ਛਿੜਕਾਅ ਦੀਆਂ ਬੂੰਦਾਂ ਨੂੰ ਜਲਦੀ ਉਡਾ ਦਿੰਦੀ ਹੈ।"},
 "spray_humidity_high": {"en":"Humidity is {humidity}% — leaves may stay wet; disease risk rises, check leaves closely.","ur":"نمی {humidity}% ہے — پتے گیلے رہ سکتے ہیں؛ بیماری کا خطرہ بڑھتا ہے، پتے غور سے دیکھیں۔","pa_pk":"نمی {humidity}% اے — پتے گیلے رہ سکدے نیں؛ بیماری دا خطرہ ودھدا اے، پتے غور نال ویکھو۔","hi":"नमी {humidity}% है — पत्ते गीले रह सकते हैं; रोग का खतरा बढ़ता है, पत्ते ध्यान से देखें।","pa":"ਨਮੀ {humidity}% ਹੈ — ਪੱਤੇ ਗਿੱਲੇ ਰਹਿ ਸਕਦੇ ਹਨ; ਬਿਮਾਰੀ ਦਾ ਖਤਰਾ ਵਧਦਾ ਹੈ, ਪੱਤੇ ਧਿਆਨ ਨਾਲ ਦੇਖੋ।"},
 "irr_raining_now": {"en":"It is raining now — no need to irrigate.","ur":"ابھی بارش ہو رہی ہے — آبپاشی کی ضرورت نہیں۔","pa_pk":"ہنے مینہ پے رہیا اے — پانی دی لوڑ نہیں۔","hi":"अभी बारिश हो रही है — सिंचाई की ज़रूरत नहीं।","pa":"ਹੁਣੇ ਮੀਂਹ ਪੈ ਰਿਹਾ ਹੈ — ਸਿੰਚਾਈ ਦੀ ਲੋੜ ਨਹੀਂ।"},
 "irr_rain_coming": {"en":"Rain chance in the next 2 days is {rain}% — wait and save water.","ur":"اگلے 2 دن بارش کا امکان {rain}% ہے — انتظار کریں اور پانی بچائیں۔","pa_pk":"اگلے 2 دن مینہ دا امکان {rain}% اے — اڈیک کرو تے پانی بچاؤ۔","hi":"अगले 2 दिन बारिश की संभावना {rain}% है — इंतज़ार करें और पानी बचाएं।","pa":"ਅਗਲੇ 2 ਦਿਨ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ {rain}% ਹੈ — ਉਡੀਕ ਕਰੋ ਅਤੇ ਪਾਣੀ ਬਚਾਓ।"},
 "irr_heat_dry": {"en":"Hot and dry: max {tmax}°C, humidity {humidity}% — crop loses water fast.","ur":"گرم اور خشک: زیادہ سے زیادہ {tmax}°C، نمی {humidity}% — فصل کا پانی جلدی ختم ہوتا ہے۔","pa_pk":"گرم تے خشک: ودھ توں ودھ {tmax}°C، نمی {humidity}% — فصل دا پانی جلدی مکدا اے۔","hi":"गर्म और सूखा: अधिकतम {tmax}°C, नमी {humidity}% — फसल का पानी जल्दी खत्म होता है।","pa":"ਗਰਮ ਅਤੇ ਸੁੱਕਾ: ਵੱਧ ਤੋਂ ਵੱਧ {tmax}°C, ਨਮੀ {humidity}% — ਫਸਲ ਦਾ ਪਾਣੀ ਜਲਦੀ ਖਤਮ ਹੁੰਦਾ ਹੈ।"},
 "irr_rain_possible": {"en":"Rain chance in the next 2 days is {rain}% — if soil is still moist, wait a day.","ur":"اگلے 2 دن بارش کا امکان {rain}% ہے — مٹی میں نمی ہو تو ایک دن انتظار کریں۔","pa_pk":"اگلے 2 دن مینہ دا امکان {rain}% اے — مٹی وچ نمی ہووے تے اک دن اڈیک کرو۔","hi":"अगले 2 दिन बारिश की संभावना {rain}% है — मिट्टी में नमी हो तो एक दिन इंतज़ार करें।","pa":"ਅਗਲੇ 2 ਦਿਨ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ {rain}% ਹੈ — ਮਿੱਟੀ ਵਿੱਚ ਨਮੀ ਹੋਵੇ ਤਾਂ ਇੱਕ ਦਿਨ ਉਡੀਕ ਕਰੋ।"},
 "irr_humidity_high": {"en":"Humidity is {humidity}% — crop loses less water in humid air.","ur":"نمی {humidity}% ہے — مرطوب ہوا میں فصل کا پانی کم ختم ہوتا ہے۔","pa_pk":"نمی {humidity}% اے — مرطوب ہوا وچ فصل دا پانی گھٹ مکدا اے۔","hi":"नमी {humidity}% है — आर्द्र हवा में फसल का पानी कम खत्म होता है।","pa":"ਨਮੀ {humidity}% ਹੈ — ਨਮੀ ਵਾਲੀ ਹਵਾ ਵਿੱਚ ਫਸਲ ਦਾ ਪਾਣੀ ਘੱਟ ਖਤਮ ਹੁੰਦਾ ਹੈ।"},
 "irr_normal": {"en":"Temperature {temp}°C, humidity {humidity}% — no strong weather signal either way.","ur":"درجہ حرارت {temp}°C، نمی {humidity}% — موسم کا کوئی مضبوط اشارہ نہیں۔","pa_pk":"درجہ حرارت {temp}°C، نمی {humidity}% — موسم دا کوئی مضبوط اشارہ نہیں۔","hi":"तापमान {temp}°C, नमी {humidity}% — मौसम का कोई मजबूत संकेत नहीं।","pa":"ਤਾਪਮਾਨ {temp}°C, ਨਮੀ {humidity}% — ਮੌਸਮ ਦਾ ਕੋਈ ਮਜ਼ਬੂਤ ਸੰਕੇਤ ਨਹੀਂ।"},
 "irr_morning_evening": {"en":"Irrigate in the morning or evening to reduce evaporation loss.","ur":"بخارات کا نقصان کم کرنے کے لیے صبح یا شام آبپاشی کریں۔","pa_pk":"بخارات دا نقصان گھٹ کرن لئی سویرے یا شام پانی دیو۔","hi":"वाष्पीकरण नुकसान कम करने के लिए सुबह या शाम सिंचाई करें।","pa":"ਵਾਸ਼ਪੀਕਰਨ ਨੁਕਸਾਨ ਘੱਟ ਕਰਨ ਲਈ ਸਵੇਰ ਜਾਂ ਸ਼ਾਮ ਸਿੰਚਾਈ ਕਰੋ।"},
 "irr_check_soil_note": {"en":"Always confirm with soil moisture (dig 4-6 inches) and crop stage before irrigating.","ur":"آبپاشی سے پہلے ہمیشہ مٹی کی نمی (4-6 انچ کھود کر) اور فصل کا مرحلہ دیکھیں۔","pa_pk":"پانی توں پہلاں ہمیشہ مٹی دی نمی (4-6 انچ کھود کے) تے فصل دا مرحلہ ویکھو۔","hi":"सिंचाई से पहले हमेशा मिट्टी की नमी (4-6 इंच खोदकर) और फसल की अवस्था देखें।","pa":"ਸਿੰਚਾਈ ਤੋਂ ਪਹਿਲਾਂ ਹਮੇਸ਼ਾ ਮਿੱਟੀ ਦੀ ਨਮੀ (4-6 ਇੰਚ ਖੋਦ ਕੇ) ਅਤੇ ਫਸਲ ਦੀ ਅਵਸਥਾ ਦੇਖੋ।"},
 "advisor_disclaimer": {"en":"Weather-based guidance only. Follow the chemical label dose and confirm with an agriculture expert before spraying.","ur":"یہ صرف موسم پر مبنی رہنمائی ہے۔ اسپرے سے پہلے لیبل کی خوراک دیکھیں اور زرعی ماہر سے تصدیق کریں۔","pa_pk":"ایہہ صرف موسم تے مبنی رہنمائی اے۔ سپرے توں پہلاں لیبل دی خوراک ویکھو تے کھیتی ماہر توں تصدیق کرو۔","hi":"यह केवल मौसम-आधारित मार्गदर्शन है। छिड़काव से पहले लेबल की मात्रा देखें और कृषि विशेषज्ञ से पुष्टि करें।","pa":"ਇਹ ਸਿਰਫ਼ ਮੌਸਮ-ਅਧਾਰਤ ਮਾਰਗਦਰਸ਼ਨ ਹੈ। ਛਿੜਕਾਅ ਤੋਂ ਪਹਿਲਾਂ ਲੇਬਲ ਦੀ ਮਾਤਰਾ ਦੇਖੋ ਅਤੇ ਖੇਤੀ ਮਾਹਰ ਤੋਂ ਪੁਸ਼ਟੀ ਕਰੋ।"},
 "photo_unclear": {"en":"Photo is not clear enough","ur":"تصویر کافی واضح نہیں","pa_pk":"تصویر کافی صاف نہیں","hi":"तस्वीर काफी साफ नहीं है","pa":"ਤਸਵੀਰ ਕਾਫ਼ੀ ਸਾਫ਼ ਨਹੀਂ ਹੈ"},
 "photo_unclear_note": {"en":"Please take a clear, close-up photo of one leaf in good light, with a simple background, and try again. No disease result is shown for an unclear photo.","ur":"براہ کرم اچھی روشنی میں ایک پتے کی صاف، قریبی تصویر سادہ پس منظر کے ساتھ لیں اور دوبارہ کوشش کریں۔ غیر واضح تصویر پر بیماری کا نتیجہ نہیں دکھایا جاتا۔","pa_pk":"مہربانی کر کے چنگی روشنی وچ اک پتے دی صاف، نیڑے دی تصویر سادہ پس منظر نال لوو تے فیر کوشش کرو۔ غیر صاف تصویر تے بیماری دا نتیجہ نہیں وکھایا جاندا۔","hi":"कृपया अच्छी रोशनी में एक पत्ते की साफ, नज़दीकी तस्वीर साधारण पृष्ठभूमि के साथ लें और फिर कोशिश करें। अस्पष्ट तस्वीर पर रोग परिणाम नहीं दिखाया जाता।","pa":"ਕਿਰਪਾ ਕਰਕੇ ਚੰਗੀ ਰੌਸ਼ਨੀ ਵਿੱਚ ਇੱਕ ਪੱਤੇ ਦੀ ਸਾਫ਼, ਨੇੜੇ ਦੀ ਤਸਵੀਰ ਸਾਦੇ ਪਿਛੋਕੜ ਨਾਲ ਲਓ ਅਤੇ ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ। ਅਸਪਸ਼ਟ ਤਸਵੀਰ 'ਤੇ ਬਿਮਾਰੀ ਨਤੀਜਾ ਨਹੀਂ ਦਿਖਾਇਆ ਜਾਂਦਾ।"},
 "warn_rain": {"en":"🌧️ High rain chance in the next 3 days. Avoid spraying/fertilizer before rain.","ur":"🌧️ اگلے 3 دن بارش کا امکان زیادہ ہے۔ بارش سے پہلے اسپرے/کھاد سے بچیں۔","pa_pk":"🌧️ اگلے 3 دن مینہ دا امکان ودھ اے۔ مینہ توں پہلاں سپرے/کھاد توں بچو۔","hi":"🌧️ अगले 3 दिन बारिश की संभावना अधिक है। बारिश से पहले छिड़काव/खाद से बचें।","pa":"🌧️ ਅਗਲੇ 3 ਦਿਨ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ ਵੱਧ ਹੈ। ਮੀਂਹ ਤੋਂ ਪਹਿਲਾਂ ਛਿੜਕਾਅ/ਖਾਦ ਤੋਂ ਬਚੋ।"},
 "warn_humidity": {"en":"💧 High humidity. Wheat rust risk may increase — check the leaves.","ur":"💧 نمی زیادہ ہے۔ گندم کی زنگ کا خطرہ بڑھ سکتا ہے — پتے دیکھیں۔","pa_pk":"💧 نمی ودھ اے۔ کنک دی زنگ دا خطرہ ودھ سکدا اے — پتے ویکھو۔","hi":"💧 नमी अधिक है। गेहूं रतुआ का खतरा बढ़ सकता है — पत्ते देखें।","pa":"💧 ਨਮੀ ਵੱਧ ਹੈ। ਕਣਕ ਕੁੰਗੀ ਦਾ ਖਤਰਾ ਵੱਧ ਸਕਦਾ ਹੈ — ਪੱਤੇ ਦੇਖੋ।"},
 "warn_heat": {"en":"☀️ High heat expected. Irrigate in the morning or evening.","ur":"☀️ زیادہ گرمی متوقع ہے۔ صبح یا شام آبپاشی کریں۔","pa_pk":"☀️ ودھ گرمی متوقع اے۔ سویرے یا شام پانی دیو۔","hi":"☀️ अधिक गर्मी अपेक्षित है। सुबह या शाम सिंचाई करें।","pa":"☀️ ਵੱਧ ਗਰਮੀ ਅਪੇਖਿਤ ਹੈ। ਸਵੇਰ ਜਾਂ ਸ਼ਾਮ ਸਿੰਚਾਈ ਕਰੋ।"},
 "warn_none": {"en":"✅ No major weather warning for the next 3 days.","ur":"✅ اگلے 3 دن موسم کی کوئی بڑی تنبیہ نہیں۔","pa_pk":"✅ اگلے 3 دن موسم دی کوئی وڈی تنبیہ نہیں۔","hi":"✅ अगले 3 दिन मौसम की कोई बड़ी चेतावनी नहीं।","pa":"✅ ਅਗਲੇ 3 ਦਿਨ ਮੌਸਮ ਦੀ ਕੋਈ ਵੱਡੀ ਚੇਤਾਵਨੀ ਨਹੀਂ।"},
 "feedback_saved": {"en":"Thank you! Your feedback has been saved. ✅","ur":"شکریہ! آپ کی رائے محفوظ ہو گئی۔ ✅","pa_pk":"شکریہ! تہاڈی رائے محفوظ ہو گئی۔ ✅","hi":"धन्यवाद! आपकी प्रतिक्रिया सहेज ली गई। ✅","pa":"ਧੰਨਵਾਦ! ਤੁਹਾਡੀ ਰਾਏ ਸੰਭਾਲ ਲਈ ਗਈ। ✅"},
 "alert_registered": {"en":"✅ Alert registered. We will email you if bad weather threatens your harvest.","ur":"✅ الرٹ رجسٹر ہو گیا۔ خراب موسم فصل کے لیے خطرہ بنا تو ہم ای میل کریں گے۔","pa_pk":"✅ الرٹ رجسٹر ہو گیا۔ خراب موسم فصل لئی خطرہ بنیا تے اسی ای میل کراں گے۔","hi":"✅ अलर्ट दर्ज हो गया। खराब मौसम फसल के लिए खतरा बना तो हम ईमेल करेंगे।","pa":"✅ ਅਲਰਟ ਦਰਜ ਹੋ ਗਿਆ। ਖਰਾਬ ਮੌਸਮ ਫਸਲ ਲਈ ਖਤਰਾ ਬਣਿਆ ਤਾਂ ਅਸੀਂ ਈਮੇਲ ਕਰਾਂਗੇ।"},
 "risk_high": {"en":"⚠️ Rain chance {rain}% in the next 2 days and harvest is {days} days away. Consider harvesting early if the crop is ripe.","ur":"⚠️ اگلے 2 دن بارش کا امکان {rain}% ہے اور کٹائی میں {days} دن رہ گئے ہیں۔ فصل پکی ہو تو جلد کٹائی پر غور کریں۔","pa_pk":"⚠️ اگلے 2 دن مینہ دا امکان {rain}% اے تے وڈھائی وچ {days} دن رہ گئے نیں۔ فصل پکی ہووے تے چھیتی وڈھائی تے غور کرو۔","hi":"⚠️ अगले 2 दिन बारिश की संभावना {rain}% है और कटाई में {days} दिन रह गए हैं। फसल पकी हो तो जल्द कटाई पर विचार करें।","pa":"⚠️ ਅਗਲੇ 2 ਦਿਨ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ {rain}% ਹੈ ਅਤੇ ਵਾਢੀ ਵਿੱਚ {days} ਦਿਨ ਰਹਿ ਗਏ ਹਨ। ਫਸਲ ਪੱਕੀ ਹੋਵੇ ਤਾਂ ਜਲਦੀ ਵਾਢੀ 'ਤੇ ਵਿਚਾਰ ਕਰੋ।"},
 "risk_medium": {"en":"Rain chance {rain}% in the next 2 days. Keep an eye on the forecast and be ready to harvest.","ur":"اگلے 2 دن بارش کا امکان {rain}% ہے۔ پیش گوئی پر نظر رکھیں اور کٹائی کے لیے تیار رہیں۔","pa_pk":"اگلے 2 دن مینہ دا امکان {rain}% اے۔ پیش گوئی تے نظر رکھو تے وڈھائی لئی تیار رہو۔","hi":"अगले 2 दिन बारिश की संभावना {rain}% है। पूर्वानुमान पर नज़र रखें और कटाई के लिए तैयार रहें।","pa":"ਅਗਲੇ 2 ਦਿਨ ਮੀਂਹ ਦੀ ਸੰਭਾਵਨਾ {rain}% ਹੈ। ਪੂਰਵ ਅਨੁਮਾਨ 'ਤੇ ਨਜ਼ਰ ਰੱਖੋ ਅਤੇ ਵਾਢੀ ਲਈ ਤਿਆਰ ਰਹੋ।"},
 "risk_low": {"en":"No major harvest weather risk in the next 2 days.","ur":"اگلے 2 دن فصل کے موسم کا کوئی بڑا خطرہ نہیں۔","pa_pk":"اگلے 2 دن فصل دے موسم دا کوئی وڈا خطرہ نہیں۔","hi":"अगले 2 दिन फसल मौसम का कोई बड़ा खतरा नहीं।","pa":"ਅਗਲੇ 2 ਦਿਨ ਫਸਲ ਮੌਸਮ ਦਾ ਕੋਈ ਵੱਡਾ ਖਤਰਾ ਨਹੀਂ।"},
 "risk_past": {"en":"That harvest date has already passed. Enter the coming harvest date to check risk.","ur":"کٹائی کی یہ تاریخ گزر چکی ہے۔ خطرہ دیکھنے کے لیے آنے والی کٹائی کی تاریخ لکھیں۔","pa_pk":"وڈھائی دی ایہہ تاریخ لنگھ چکی اے۔ خطرہ ویکھن لئی آن والی وڈھائی دی تاریخ لکھو۔","hi":"कटाई की यह तारीख बीत चुकी है। खतरा देखने के लिए आने वाली कटाई की तारीख लिखें।","pa":"ਵਾਢੀ ਦੀ ਇਹ ਤਾਰੀਖ਼ ਲੰਘ ਚੁੱਕੀ ਹੈ। ਖਤਰਾ ਦੇਖਣ ਲਈ ਆਉਣ ਵਾਲੀ ਵਾਢੀ ਦੀ ਤਾਰੀਖ਼ ਲਿਖੋ।"},

}
_LANG_CODE = {"English": "en", "اردو (Urdu)": "ur",
              "پنجابی (Punjabi - Pakistan)": "pa_pk",
              "हिन्दी (Hindi)": "hi", "ਪੰਜਾਬੀ (Punjabi)": "pa"}

def lang_code():
    return _LANG_CODE.get(st.session_state.get("lang", "English"), "en")


def t(key, **kw):
    code = lang_code()
    text = TR.get(key, {}).get(code) or TR.get(key, {}).get("en", key)
    if not kw:
        return text
    try:
        return text.format(**kw)
    except Exception:
        return text


def ui_lang_name():
    """Gemini/chatbot language name for the selected UI language."""
    lang = st.session_state.get("lang", "English")
    if "Pakistan" in lang:
        return "Punjabi (Shahmukhi script, as spoken in Pakistani Punjab)"
    return lang.split(" ")[-1].strip("()") if "(" in lang else lang


def show_warnings(w, style="info"):
    """Weather warnings in the UI language (English text fallback)."""
    keys = w.get("warning_keys") or []
    texts = w.get("warnings") or []
    for i, warn in enumerate(texts):
        msg = t(keys[i]) if i < len(keys) and keys[i] in TR else warn
        (st.warning if style == "warning" else st.info)(msg)


def show_save_result(result):
    """Translated success message; failure detail kept as returned."""
    if str(result).startswith("✅") or "save ho gaya" in str(result) \
            and "NAHI" not in str(result):
        st.success(t("feedback_saved"))
    elif str(result).startswith("Shukriya"):
        st.success(t("feedback_saved"))
    else:
        st.warning(result)


def _sync_lang_from_sidebar():
    st.session_state["dashboard_lang"] = st.session_state.get("lang", "English")


def _sync_lang_from_dashboard():
    st.session_state["lang"] = st.session_state.get("dashboard_lang", "English")


if "lang" not in st.session_state:
    st.session_state["lang"] = "English"
if "dashboard_lang" not in st.session_state:
    st.session_state["dashboard_lang"] = st.session_state["lang"]

with st.sidebar:
    if os.path.exists(_LOGO):
        st.image(_LOGO, width=90)
    st.markdown("## AgriMind AI")
    st.caption(t("tagline"))
    lang = st.selectbox("🌐 Language / زبان", list(LANG_LABELS),
                        key="lang", on_change=_sync_lang_from_sidebar)
    labels = dict(zip(PAGES, LANG_LABELS[lang]))
    page = st.radio("Menu", PAGES, label_visibility="collapsed",
                    format_func=lambda p: labels[p], key="page_radio")
    st.divider()
    city = st.text_input(t("your_city"), value=st.session_state.get("city", "Lahore"))
    st.session_state["city"] = city
    st.caption(t("sidebar_caption"))

# Auto-close sidebar on mobile after choosing a section (best-effort:
# Streamlit has no official API, so click its collapse button via JS)
_prev_page = st.session_state.get("_prev_page")
st.session_state["_prev_page"] = page
if _prev_page is not None and _prev_page != page:
    components.html("""
<script>
try {
  const doc = window.parent.document;
  if (window.parent.innerWidth < 992) {
    setTimeout(() => {
      const btn = doc.querySelector(
        '[data-testid="stSidebarCollapseButton"] button, ' +
        '[data-testid="stCollapseSidebarButton"] button, ' +
        '[data-testid="stSidebarCollapseButton"], ' +
        '[data-testid="stCollapseSidebarButton"]');
      if (btn) btn.click();
    }, 350);
  }
} catch (e) {}
</script>
""", height=0)

if page == "🏠 Dashboard":
    _lang_col, _spacer = st.columns([1, 1])
    with _lang_col:
        st.selectbox("🌐 Language / زبان", list(LANG_LABELS),
                     key="dashboard_lang",
                     on_change=_sync_lang_from_dashboard)
    _h, _s = HERO.get(lang, HERO["English"])
    st.markdown(f'<div class="hero"><h1>{_h}</h1><p>{_s}</p></div>',
                unsafe_allow_html=True)
    # Weather cards removed from Dashboard/navbar area; full weather
    # now lives on the Weather Insights page.
    st.subheader(t("quick_actions"))
    q1, q2, q3, q4 = st.columns(4)
    for _col, _page, _txt in [
            (q1, "📷 Crop Disease Detection", t("scan_crop")),
            (q2, "🤖 AI Assistant", t("ask_ai")),
            (q3, "🌱 Crop Guide", t("explore_guide")),
            (q4, "🔔 Harvest Alerts", t("harvest_alerts"))]:
        _col.button(_txt, key=f"qa_{_page}", use_container_width=True,
                    on_click=lambda p=_page: st.session_state.update(
                        page_radio=p))
    st.subheader(t("recommendations"))
    st.write(t("rec1"))
    st.write(t("rec2"))
    st.write(t("rec3"))

elif page == "🤖 AI Assistant":
    st.title(t("ai_title"))
    st.write(t("ai_greeting"))
    if "chat" not in st.session_state:
        st.session_state["chat"] = []
    suggested = [t("sug1"), t("sug2"), t("sug3"), t("sug4"), t("sug5")]
    st.caption(t("suggested_q"))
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
    question = st.chat_input(t("chat_placeholder")) or clicked
    if question and question.strip():
        question = question.strip()
        _lang_name = ui_lang_name()
        with st.spinner(t("thinking")):
            _g = gemini_answer(question, _lang_name)
        answer = _g or chatbot_answer(question, _lang_name)
        # Raw Gemini errors (HTTP codes/model names) stay internal in
        # agrimind_core.GEMINI_LAST_ERROR; farmers only see a friendly note.
        st.session_state["answer_source"] = (
            t("answered_gemini") if _g else t("backup"))
        st.session_state["chat"] = (
            st.session_state["chat"]
            + [("user", question), ("assistant", answer)])[-40:]
        st.session_state["last_qa"] = (question, answer)
        st.rerun()
    st.subheader(t("voice_heading"))
    audio = st.audio_input(t("record_q")) if hasattr(st, "audio_input") else None
    if audio is not None and st.button(t("send_voice")):
        _audio_bytes = audio.getvalue()
        _audio_hash = hashlib.sha256(_audio_bytes).hexdigest()
        if _audio_hash == st.session_state.get("last_voice_hash"):
            st.info(t("voice_repeat"))
        else:
            path = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    f.write(_audio_bytes)
                    path = f.name
                heard = transcribe_audio(path, language=lang_code())
                # Answer in the language the farmer actually spoke,
                # overriding the UI language selection.
                _lang_name = detect_language(heard)
                with st.spinner(t("thinking")):
                    answer = (gemini_answer(heard, _lang_name)
                              or chatbot_answer(heard, _lang_name))
                st.success(f"{t('voice_heard')} {heard}")
                st.chat_message("user").write(heard)
                st.chat_message("assistant").write(answer)
                out = os.path.join(tempfile.gettempdir(),
                                   f"agrimind_answer_{uuid.uuid4().hex}.mp3")
                _src = speak_text_file(answer, out, language=_lang_name)
                if _src != "none" and os.path.exists(out) \
                        and os.path.getsize(out) > 0:
                    st.audio(out)
                    st.caption(t("voice_eleven") if _src == "elevenlabs"
                               else t("voice_backup"))
                st.session_state["last_voice_hash"] = _audio_hash
                st.session_state["last_qa"] = (heard, answer)
                # Keep the voice Q&A in history so it survives reruns.
                st.session_state["chat"] = (
                    st.session_state.get("chat", [])
                    + [("user", heard), ("assistant", answer)])[-40:]
            except Exception as e:
                st.error(f"{t('voice_fail')}: {e}")
            finally:
                if path and os.path.exists(path):
                    try:
                        os.unlink(path)
                    except OSError:
                        pass
    if st.session_state.get("chat"):
        st.caption(t("quick_replies"))
        _qr = st.columns(3)
        for _c, _q in zip(_qr, [t("qr1"), t("qr2"), t("qr3")]):
            if _c.button(_q, key=f"qr_{_q}"):
                _a = chatbot_answer(_q, detect_language(_q))
                st.session_state["chat"] = (
                    st.session_state["chat"]
                    + [("user", _q), ("assistant", _a)])[-40:]
                st.session_state["last_qa"] = (_q, _a)
                st.rerun()
    if "last_qa" in st.session_state:
        _q, _a = st.session_state["last_qa"]
        if ("Main in topics" in _a or "مینو ایہناں" in _a
                or "میں ان موضوعات" in _a
                or "I can help with these topics" in _a):
            st.info(t("dont_know"))
            _expert_sent = st.session_state.get("expert_sent_for") == (_q, _a)
            if st.button(t("send_expert"), key="expert_btn",
                         disabled=_expert_sent):
                show_save_result(save_feedback(
                    "expert_question", _q, _a, False))
                st.session_state["expert_sent_for"] = (_q, _a)
        st.caption(t("last_correct"))
        fb = st.radio("Feedback", ["Correct ✅", "Incorrect ❌"], horizontal=True,
                      key="qa_fb", label_visibility="collapsed",
                      format_func=lambda v: t("correct") if v.startswith("Correct") else t("incorrect"))
        _fb_sent = st.session_state.get("qa_fb_sent_for") == (
            st.session_state["last_qa"], fb)
        if st.button(t("send_feedback"), key="qa_fb_btn",
                     disabled=_fb_sent):
            q, a = st.session_state["last_qa"]
            show_save_result(save_feedback(
                "sawal_jawab", q, a, fb.startswith("Correct")))
            st.session_state["qa_fb_sent_for"] = (
                st.session_state["last_qa"], fb)

elif page == "📷 Crop Disease Detection":
    st.title(t("disease_title"))
    dz_crop = st.selectbox(
        t("disease_crop"), ["Wheat", "Maize"],
        format_func=lambda v: t("crop_wheat") if v == "Wheat" else t("crop_maize"))
    st.write(t("disease_intro") if dz_crop == "Wheat"
             else t("disease_intro_maize"))
    _tab1, _tab2 = st.tabs([t("upload_tab"), t("camera_tab")])
    with _tab1:
        _up_file = st.file_uploader(t("choose_photo"),
                                    type=["jpg", "jpeg", "png"])
    with _tab2:
        _cam_file = st.camera_input(t("scan_camera"))

    def _file_hash(f):
        try:
            return hashlib.sha256(f.getvalue()).hexdigest()
        except Exception:
            return None

    # Use whichever photo changed most recently. (Previously the camera
    # photo always won, so a new upload was silently ignored whenever
    # an old camera photo still existed.)
    _up_hash, _cam_hash = _file_hash(_up_file), _file_hash(_cam_file)
    _prev_up = st.session_state.get("_dz_prev_up_hash")
    _prev_cam = st.session_state.get("_dz_prev_cam_hash")
    if _up_hash and _up_hash != _prev_up and _cam_hash == _prev_cam:
        st.session_state["_dz_source"] = "upload"
    elif _cam_hash and _cam_hash != _prev_cam:
        st.session_state["_dz_source"] = "camera"
    st.session_state["_dz_prev_up_hash"] = _up_hash
    st.session_state["_dz_prev_cam_hash"] = _cam_hash
    if st.session_state.get("_dz_source") == "camera" and _cam_file:
        up, _photo_hash = _cam_file, _cam_hash
    elif _up_file:
        up, _photo_hash = _up_file, _up_hash
    else:
        up, _photo_hash = _cam_file, _cam_hash
    img = None
    if up is not None:
        try:
            img = Image.open(io.BytesIO(up.getvalue()))
            img.load()
            # Phone photos are often stored rotated (EXIF); show and
            # analyse them upright.
            img = ImageOps.exif_transpose(img).convert("RGB")
        except Exception:
            img = None
            st.error(t("photo_fail"))
    if img is not None:
        st.image(img, caption=t("your_photo"), width=360)
        if st.button(t("analyze")):
            import time as _time
            _bar = st.progress(0, text=t("scanning"))
            for _i in range(0, 101, 20):
                _bar.progress(_i, text=f"{t('scanning')} {_i}%")
                _time.sleep(0.15)
            _mp = model_predict(img, dz_crop)
            r = analyse_leaf_image(img)
            _unclear = False
            if _mp:
                r = {**r, "label": _mp["label"],
                     "confidence": _mp["confidence"], "probs": _mp["probs"]}
            elif dz_crop == "Maize" or "clear nahi" in r["label"]:
                # Colour fallback knows only wheat rust colours; never
                # present it as a maize diagnosis, and never present an
                # unclear photo as Healthy/diseased.
                _unclear = True
            label = r["label"]
            _ai = None
            if not _unclear:
                # Send Gemini a downscaled JPEG, not the full phone
                # photo (slow, and PNG bytes were labelled image/jpeg).
                try:
                    _thumb = img.copy()
                    _thumb.thumbnail((1024, 1024))
                    _buf = io.BytesIO()
                    _thumb.save(_buf, format="JPEG", quality=85)
                    with st.spinner(t("ai_looking")):
                        _ai = gemini_leaf_advice(_buf.getvalue(), mime="image/jpeg",
                                                 language=ui_lang_name())
                except Exception:
                    _ai = None
            # Persist the result: it used to vanish (with the Gemini
            # opinion) on the next rerun, e.g. touching feedback.
            st.session_state["disease_result"] = {
                "photo_hash": _photo_hash, "crop": dz_crop,
                "label": label, "confidence": r["confidence"],
                "probs": r.get("probs"), "green": r["green"],
                "yellow": r["yellow"], "brown": r["brown"],
                "unclear": _unclear, "ai": _ai,
                "lang": lang_code(),
            }
            st.session_state["last_disease"] = label
            st.session_state["last_disease_crop"] = dz_crop
    _res = st.session_state.get("disease_result")
    if img is not None and _res and _res.get("photo_hash") == _photo_hash \
            and _res.get("crop") == dz_crop:
        if _res["unclear"]:
            st.warning(f"⚠️ {t('photo_unclear')}")
            st.write(t("photo_unclear_note"))
            st.write(t("leaf_colours", g=_res["green"], y=_res["yellow"],
                       b=_res["brown"]))
        else:
            label = _res["label"]
            advice = disease_advice(
                label if label in ("Healthy", "Yellow Rust", "Brown Rust",
                                   "Septoria", "Loose Smut", "Common Rust",
                                   "Gray Leaf Spot",
                                   "Northern Leaf Blight") else
                "Yellow Rust" if "Yellow" in label else
                "Brown Rust" if "Brown" in label else "Healthy",
                lang_code())
            display = (t("possible_common_rust") if "Common" in label else
                       t("possible_gray_spot") if "Gray" in label else
                       t("possible_blight") if "Blight" in label else
                       t("possible_yellow") if "Yellow" in label else
                       t("possible_brown") if "Brown" in label else
                       t("possible_septoria") if "Septoria" in label else
                       t("possible_smut") if "Smut" in label else
                       t("looks_healthy") if "Healthy" in label else label)
            _healthy = "Healthy" in label
            _sev = (t("sev_severe")
                    if _res["confidence"] >= 70 and not _healthy else
                    t("sev_moderate") if not _healthy else t("sev_healthy"))
            if _healthy:
                st.success(f"✅ {display} — {_res['confidence']}% "
                           f"{t('confidence')}\n\n{_sev}")
            else:
                st.error(f"⚠️ {display} {t('detected')} — "
                         f"{_res['confidence']}% {t('confidence')}\n\n{_sev}")
            if _res.get("probs"):
                st.write(t("trained_model") + " · ".join(
                    f"{k} {v}%" for k, v in _res["probs"].items()))
            st.write(t("leaf_colours", g=_res["green"], y=_res["yellow"],
                       b=_res["brown"]))
            st.markdown(t("solution"))
            st.write(advice["solution"])
            st.markdown(t("prevention"))
            st.write(advice["prevention"])
            if _res.get("ai"):
                st.markdown(t("ai_opinion"))
                st.info(_res["ai"])
                st.caption(t("ai_opinion_note"))
            st.markdown(t("suggested_questions_h"))
            for q in advice["questions"]:
                st.write(f"- {q}  →  {t('ask_in_ai')}")
            st.caption(t("result_correct"))
            fb = st.radio("Feedback", ["Correct ✅", "Incorrect ❌"],
                          horizontal=True, key="dz_fb",
                          label_visibility="collapsed",
                          format_func=lambda v: t("correct")
                          if v.startswith("Correct") else t("incorrect"))
            correct_label = ""
            if fb.startswith("Incorrect"):
                correct_label = st.selectbox(
                    t("what_actual"),
                    (["Healthy", "Common Rust", "Gray Leaf Spot",
                      "Northern Leaf Blight", "Another disease"]
                     if dz_crop == "Maize" else
                     ["Healthy", "Yellow Rust", "Brown Rust", "Septoria",
                      "Loose Smut", "Another disease"]))
            _dz_sent = st.session_state.get("dz_fb_sent_for") == (
                _photo_hash, dz_crop, fb, correct_label)
            if st.button(t("send_feedback"), key="dz_fb_btn",
                         disabled=_dz_sent):
                show_save_result(save_feedback(
                    "bemaari_check", "leaf photo", label,
                    fb.startswith("Correct"), correct_label))
                st.session_state["dz_fb_sent_for"] = (
                    _photo_hash, dz_crop, fb, correct_label)

elif page == "🌱 Crop Guide":
    st.title(t("crop_guide_title"))
    st.write(t("crop_guide_intro"))
    crop = st.selectbox(t("select_crop"), list(CROP_GUIDES))
    g = crop_guide(crop, lang_code())
    steps = [(t("step_season"), g.get("season", "")),
             (t("step_land"), g.get("land_prep", "")),
             (t("step_seed"), g.get("seed", "")),
             (t("step_sowing"), g.get("sowing", "")),
             (t("step_water"), g.get("first_water", "")),
             (t("step_fertilizer"), g.get("fertilizer", "")),
             (t("step_care"), g.get("care", "")),
             (t("step_harvest"), g.get("harvest", ""))]
    for title, text in steps:
        with st.expander(title, expanded=True):
            st.write(text)

elif page == "🌦️ Weather Insights":
    st.title(t("weather_title"))
    st.button(t("get_weather"))  # refresh (weather also loads automatically)
    try:
        w = get_weather(city)
        st.subheader(w["place"])
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(t("temperature"), f"{w['temp']}°C", w["place"])
        c2.metric(t("humidity"), f"{w['humidity']}%")
        c3.metric(t("rain_chance"),
                  f"{w['days'][0][3]}%" if w.get("days") else "—")
        c4.metric(t("wind"), f"{w['wind']} km/h")
        show_warnings(w, style="warning")
        st.subheader(t("next_3_days"))
        for d, tmax, tmin, rain in w.get("days") or []:
            st.write(f"**{d}** — " + t("day_line", tmax=tmax, tmin=tmin, rain=rain))
    except Exception as e:
        st.error(f"{t('weather_fail')}: {e}")

elif page == "💧 Spray & Irrigation":
    st.title(t("spray_irr_title"))
    st.write(t("spray_irr_intro"))
    # Keep in step with the sidebar city (a keyed widget otherwise
    # keeps the first city forever); manual edits here still stick
    # until the sidebar city changes again.
    if st.session_state.get("_adv_city_synced") != city:
        st.session_state["adv_city"] = city
        st.session_state["_adv_city_synced"] = city
    adv_city = st.text_input(t("your_city"), key="adv_city")
    col_spray, col_irr = st.columns(2)
    with col_spray:
        st.subheader(t("spray_heading"))
        if st.button(t("check_spray")):
            try:
                r = spray_advice(adv_city)
                st.caption(r["place"])
                _msg = t("spray_" + r["verdict"])
                (st.success if r["verdict"] == "good" else
                 st.warning if r["verdict"] == "caution" else st.error)(_msg)
                st.write(f"**{t('reasons_heading')}**")
                for _key, _kw in r["reasons"]:
                    st.write(f"- {t(_key, **_kw)}")
            except Exception as e:
                st.error(f"{t('weather_fail')}: {e}")
    with col_irr:
        st.subheader(t("irr_heading"))
        if st.button(t("check_irrigation")):
            try:
                r = irrigation_advice(adv_city)
                st.caption(r["place"])
                _msg = t("irr_" + r["verdict"]) if r["verdict"] != "check_soil" \
                    else t("irr_check_soil_v")
                (st.success if r["verdict"] in ("needed", "not_urgent") else
                 st.warning if r["verdict"] == "wait" else st.info)(_msg)
                st.write(f"**{t('reasons_heading')}**")
                for _key, _kw in r["reasons"]:
                    st.write(f"- {t(_key, **_kw)}")
            except Exception as e:
                st.error(f"{t('weather_fail')}: {e}")
    st.caption(t("advisor_disclaimer"))

elif page == "🧪 Fertilizer Guide":
    st.title(t("fertilizer_title"))
    acres = st.number_input(t("acres"), min_value=0.5, max_value=10000.0,
                            value=1.0, step=0.5)
    soil = st.selectbox(t("soil_condition"),
                        ["Kamzor (weak)", "Darmiyani (medium)", "Achi (good)"],
                        format_func=lambda v: t({"Kamzor (weak)": "soil_weak",
                            "Darmiyani (medium)": "soil_medium"}.get(v, "soil_good")))
    soil_key = soil.split(" ")[0]
    if st.button(t("calc_fertilizer")):
        r = fertilizer_estimate(acres, soil_key)
        st.success(t("fert_result", dap=r["dap_bags"], urea=r["urea_bags"],
                     acres=acres))
        st.write(t("fert_note"))

elif page == "💰 Market & Profit":
    st.title(t("market_title"))
    mandi_city = st.selectbox(t("mandi_city"), MANDI_CITIES)
    if st.button(t("get_rate")):
        try:
            rate = get_mandi_rate(mandi_city)
            st.session_state["mandi_price"] = rate["price_per_maund"]
            st.session_state["p_price"] = float(rate["price_per_maund"])
            st.success(f"{rate['city']} — {rate['date']}: " + t(
                "rate_line", price=rate["price_per_maund"], source=rate["source"]))
        except Exception as e:
            st.error(str(e))
    acres = st.number_input(t("acres"), min_value=0.5, max_value=10000.0,
                            value=1.0, step=0.5, key="p_acres")
    yld = st.number_input(t("yield_label"), min_value=0.0, value=40.0)
    if "p_price" not in st.session_state:
        st.session_state["p_price"] = float(
            st.session_state.get("mandi_price", 3900))
    price = st.number_input(t("price_label"), min_value=0.0, key="p_price")
    cost = st.number_input(t("cost_label"), min_value=0.0, value=80000.0)
    if st.button(t("calc_profit")):
        r = profit_estimate(acres, yld, price, {"total": cost})
        c1, c2, c3 = st.columns(3)
        c1.metric(t("total_income"), f"Rs {r['revenue']:,.0f}")
        c2.metric(t("total_cost"), f"Rs {r['total_cost']:,.0f}")
        c3.metric(t("expected_profit"), f"Rs {r['profit']:,.0f}")
        st.write(t("breakeven", y=r["breakeven_yield"]))

elif page == "📅 Farming Calendar":
    st.title(t("calendar_title"))
    sowing = st.date_input(t("sowing_date"),
                           value=date.today() - timedelta(days=32),
                           max_value=date.today())
    if st.button(t("show_schedule")):
        cal = crop_calendar(sowing, lang=lang_code())
        st.write(t("crop_age", d=cal["age_days"]))
        if cal["next_task"]:
            nt = cal["next_task"]
            st.info(f"{t('next_task')}: **{nt['title']}** {t('on_word')} {nt['date']} — {nt['detail']}")
        for item in cal["schedule"]:
            st.write(f"**{item['date']}** ({t('day_word')} {item['days']}) — "
                     f"**{item['title']}**: {item['detail']}")
        st.caption(cal["note"])

elif page == "🔔 Harvest Alerts":
    st.title(t("alerts_title"))
    st.write(t("alerts_intro"))
    email = st.text_input(t("your_email"))
    alert_crop = st.selectbox(t("crop_label"), list(CROP_GUIDES))
    harvest = st.date_input(t("harvest_date"),
                            value=date.today() + timedelta(days=30),
                            min_value=date.today())
    if st.button(t("register_alert")):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",
                            email.strip()):
            st.error(t("valid_email"))
        else:
            _alert_result = save_alert(email.strip(), city,
                                       harvest.isoformat(), alert_crop)
            if str(_alert_result).startswith("✅"):
                st.success(t("alert_registered"))
            else:
                st.warning(_alert_result)
    st.divider()
    st.subheader(t("check_risk_h"))
    if st.button(t("check_risk")):
        try:
            risk = harvest_risk(city, harvest)
            if risk["days_left"] < 0:
                st.info(t("risk_past"))
            elif risk["level"] == "high":
                st.error(t("risk_high", rain=risk["rain_chance"],
                           days=risk["days_left"]))
            elif risk["level"] == "medium":
                st.warning(t("risk_medium", rain=risk["rain_chance"]))
            else:
                st.success(t("risk_low"))
        except Exception as e:
            st.error(f"{t('could_not_check')}: {e}")

# Floating Kisan Dost assistant (all pages, above the question bar)
with st.container(key="kisan_float"):
    with st.popover(t("chat_help"), help=t("chat_help"),
                    use_container_width=True):
        st.write(t("float_greeting"))
        st.caption(t("float_caption"))
        if "float_chat" not in st.session_state:
            st.session_state["float_chat"] = []
        for _role, _text in st.session_state["float_chat"][-6:]:
            with st.chat_message(_role):
                st.write(_text)
        with st.form("kisan_float_form", clear_on_submit=True):
            _fq = st.text_input(t("float_placeholder"),
                                label_visibility="collapsed",
                                placeholder=t("float_placeholder"))
            _send = st.form_submit_button(t("send"))
        if _send and _fq and _fq.strip():
            _fq = _fq.strip()
            _flang = detect_language(_fq)
            with st.spinner(t("thinking")):
                _fa = (gemini_answer(_fq, _flang)
                       or chatbot_answer(_fq, _flang))
            st.session_state["float_chat"] = (
                st.session_state["float_chat"]
                + [("user", _fq), ("assistant", _fa)])[-40:]
            st.rerun()

st.divider()
st.caption(t("footer"))
