"""AgriMind AI core logic.

Prototype note: the disease check below is a transparent colour-based
prototype for demo/testing with real wheat photos. It is NOT a trained
medical/agricultural diagnosis model and must not be presented as one.
"""
from datetime import date, timedelta

from PIL import Image
import requests


def analyse_leaf_image(image: Image.Image) -> dict:
    """Estimate Healthy / Yellow Rust / Brown Rust from leaf colours."""
    img = image.convert("RGB").resize((220, 220))
    pixels = list(img.getdata())
    green = yellow = brown = total = 0
    for r, g, b in pixels:
        # Skip very dark / very bright background pixels.
        if max(r, g, b) < 35 or min(r, g, b) > 235:
            continue
        total += 1
        if g > r * 1.08 and g > b * 1.15:
            green += 1
        elif r > 90 and r > g * 1.25 and g > b and r < 230:
            # Check brown/orange rust before yellow: orange pustules also
            # match the yellow test below, which hid brown rust in testing.
            brown += 1
        elif r > 120 and g > 100 and b < 110 and abs(r - g) < 90:
            yellow += 1
    if total == 0:
        return {"label": "Photo clear nahi", "confidence": 0,
                "green": 0, "yellow": 0, "brown": 0,
                "advice": "Leaf ki clear, qareeb se photo dobara lo. Background simple rakho."}
    gp, yp, bp = green / total * 100, yellow / total * 100, brown / total * 100
    # Rust colours need a meaningful share before we warn.
    if bp >= 6 and bp >= yp * 0.5:
        label, conf = "Brown Rust ka shak", min(92, 55 + bp)
        advice = ("Leaf par brown/orange dhabbay nazar aa rahe hain. Bemaari wali "
                  "photo agriculture expert ko dikhao. Fungicide sirf expert ki "
                  "hidayat aur label dose ke mutabiq use karo, andaza se spray na karo.")
    elif yp >= 10 and yp > bp:
        label, conf = "Yellow Rust ka shak", min(92, 55 + yp)
        advice = ("Leaf par peelay rang ki patti/dhabbay nazar aa rahe hain. "
                  "Thandi aur nami wali hawa mein ye tezi se phail sakta hai. "
                  "Agriculture expert se confirm karke hi fungicide use karo.")
    else:
        label, conf = "Healthy lag raha hai", min(95, 60 + gp / 2)
        advice = "Photo mein leaf zyada tar green hai. Phir bhi har haftay khet check karo, khaas kar barish/nami ke baad."
    return {"label": label, "confidence": round(conf), "green": round(gp, 1),
            "yellow": round(yp, 1), "brown": round(bp, 1), "advice": advice}


def get_weather(city: str) -> dict:
    """Free Open-Meteo weather, no API key needed."""
    geo = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                       params={"name": city, "count": 5, "countryCode": "PK"},
                       timeout=15).json()
    if not geo.get("results"):
        raise ValueError("City nahi mila. Spelling check karo, maslan Lahore, Multan, Faisalabad.")
    # Prefer an exact name match: searching "Bahawalnagar" otherwise
    # returns Bahawalpur first.
    place = next((r for r in geo["results"]
                  if r["name"].lower() == city.strip().lower()),
                 geo["results"][0])
    data = requests.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "forecast_days": 3, "timezone": "Asia/Karachi"}, timeout=15).json()
    if "current" not in data:
        # Open-Meteo kabhi daily limit par error deta hai; backup source.
        return _weather_fallback(city, place)
    cur, daily = data["current"], data["daily"]
    warnings = []
    if max(daily["precipitation_probability_max"]) >= 60:
        warnings.append("🌧️ Agle 3 din mein barish ka zyada chance hai. Spray/fertilizer barish se pehle na karo.")
    if cur["relative_humidity_2m"] >= 75:
        warnings.append("💧 Hawa mein nami zyada hai. Wheat rust ka risk barh sakta hai, leaf check karo.")
    if max(daily["temperature_2m_max"]) >= 38:
        warnings.append("☀️ Zyada garmi expected hai. Irrigation subah ya shaam ko karo.")
    if not warnings:
        warnings.append("✅ Agle 3 din ke liye koi bara weather warning nahi.")
    return {"place": f'{place["name"]}, {place.get("admin1", "Pakistan")}',
            "temp": cur["temperature_2m"], "humidity": cur["relative_humidity_2m"],
            "rain_now": cur["precipitation"], "wind": cur["wind_speed_10m"],
            "days": list(zip(daily["time"], daily["temperature_2m_max"],
                             daily["temperature_2m_min"],
                             daily["precipitation_probability_max"])),
            "warnings": warnings}

def _weather_fallback(city: str, place: dict) -> dict:
    """Backup weather source: MET Norway (free, no API key).

    Open-Meteo daily limit par error deta hai; ye source Google ke
    temperature/humidity ke qareeb data deta hai.
    """
    from datetime import datetime, timedelta, timezone
    d = requests.get(
        "https://api.met.no/weatherapi/locationforecast/2.0/compact",
        params={"lat": place["latitude"], "lon": place["longitude"]},
        headers={"User-Agent": "AgriMindAI/1.0 github.com/nomansiddique/AgriMind-AI"},
        timeout=20).json()
    series = d["properties"]["timeseries"]
    cur = series[0]["data"]["instant"]["details"]
    pkt = timezone(timedelta(hours=5))
    by_day = {}
    for entry in series:
        local = datetime.fromisoformat(
            entry["time"].replace("Z", "+00:00")).astimezone(pkt)
        day = by_day.setdefault(local.date().isoformat(),
                                {"temps": [], "rain": 0.0})
        day["temps"].append(entry["data"]["instant"]["details"]["air_temperature"])
        nxt = entry["data"].get("next_6_hours", {}).get("details", {})
        day["rain"] = max(day["rain"], nxt.get("precipitation_amount", 0.0))
    days = []
    for date in sorted(by_day)[:3]:
        info = by_day[date]
        chance = (5 if info["rain"] == 0 else 30 if info["rain"] < 1
                  else 60 if info["rain"] < 5 else 85)
        days.append((date, max(info["temps"]), min(info["temps"]), chance))
    warnings = []
    if max(day[3] for day in days) >= 60:
        warnings.append("🌧️ Agle 3 din mein barish ka zyada chance hai. Spray/fertilizer barish se pehle na karo.")
    if cur["relative_humidity"] >= 75:
        warnings.append("💧 Hawa mein nami zyada hai. Wheat rust ka risk barh sakta hai, leaf check karo.")
    if max(day[1] for day in days) >= 38:
        warnings.append("☀️ Zyada garmi expected hai. Irrigation subah ya shaam ko karo.")
    if not warnings:
        warnings.append("✅ Agle 3 din ke liye koi bara weather warning nahi.")
    rain_now = series[0]["data"].get("next_1_hours", {}).get(
        "details", {}).get("precipitation_amount", 0.0)
    return {"place": f'{place["name"]}, {place.get("admin1", "Pakistan")}',
            "temp": cur["air_temperature"],
            "humidity": round(cur["relative_humidity"]),
            "rain_now": rain_now, "wind": round(cur["wind_speed"] * 3.6, 1),
            "days": days, "warnings": warnings}

# Each topic: (keywords in Roman Urdu/English + Urdu script,
# Roman Urdu answer for reading, Urdu-script answer for voice/TTS).
ANSWERS = [
    (("makai", "maize", "surakh", "sundi", "مکئی", "سوراخ", "سنڈی"),
     "Makai ke patton mein surakh aksar sundi (fall armyworm) ki wajah se hote hain. Leaf ke darmiyan wali teh (whorl) khol kar dekho, wahan sundi aur us ka gand (frass) mile ga. Zyada nuqsan ho to agriculture expert se confirm karke hi spray karo, andaza se spray na karo. Note: AgriMind abhi khaas tor par wheat ke liye hai.",
     "مکئی کے پتوں میں سوراخ اکثر سنڈی کی وجہ سے ہوتے ہیں۔ پتے کی درمیانی تہہ کھول کر دیکھیں، وہاں سنڈی ملے گی۔ زیادہ نقصان ہو تو ماہر سے تصدیق کے بعد ہی سپرے کریں۔"),
    (("rust", "zang", "peela", "yellow", "brown", "dhabb", "رسٹ", "زنگ", "پیلا", "بیماری"),
     "Rust wheat ki fungal bemaari hai. Yellow rust mein peeli pattiyan aur brown rust mein brown/orange dhabbay bante hain. Photo AgriMind ke Bemaari Check tab mein check karo, phir agriculture expert se confirm karke hi fungicide use karo.",
     "رسٹ گندم کی پھپھوندی والی بیماری ہے۔ پیلے رسٹ میں پیلی پٹیاں اور بھورے رسٹ میں بھورے دھبے بنتے ہیں۔ پتے کی تصویر بیماری چیک میں دیکھیں اور ماہر سے تصدیق کے بعد ہی سپرے کریں۔"),
    (("urea", "dap", "khad", "fertilizer", "یوریا", "کھاد", "ڈی اے پی"),
     "Aam estimate: DAP sowing ke waqt aur urea 2 hisso mein di jati hai. Sahi miqdar soil test, zameen aur pehli fasal par depend karti hai. Khad tab mein acre likh kar estimate dekho.",
     "ڈی اے پی بوائی کے وقت اور یوریا دو حصوں میں دی جاتی ہے۔ پہلا حصہ پہلے پانی کے ساتھ اور دوسرا حصہ دوسرے پانی کے قریب دیں۔ صحیح مقدار مٹی کے ٹیسٹ پر منحصر ہے۔"),
    (("pani", "irrigation", "water", "پانی", "آبپاشی"),
     "Wheat ko khaas stages par pani chahiye: pehla pani aam tor par sowing ke 20-25 din baad, phir tillering, booting, flowering aur grain filling par. Barish aur zameen ki nami dekh kar faisla karo.",
     "گندم کو خاص مراحل پر پانی چاہیے۔ پہلا پانی عام طور پر بوائی کے بیس سے پچیس دن بعد دیں، پھر شاخیں نکلنے، بالی بننے، پھول آنے اور دانہ بھرنے کے مرحلے پر پانی دیں۔"),
    (("beej", "seed", "variety", "بیج", "قسم"),
     "Certified, saaf aur rust-resistant wheat seed use karo. Beej ki miqdar variety, sowing time aur zameen par depend karti hai; local agriculture office ki recommended variety best hai.",
     "تصدیق شدہ، صاف اور رسٹ کے خلاف مزاحم گندم کا بیج استعمال کریں۔ بیج کی مقدار قسم، بوائی کے وقت اور زمین پر منحصر ہے۔"),
    (("munafa", "profit", "kamai", "price", "qeemat", "منافع", "قیمت", "کمائی"),
     "Munafa tab mein acre, expected yield (maund/acre), price per maund aur tamam kharchay likho. AgriMind revenue, total cost, profit aur break-even yield bata dega.",
     "منافع والے حصے میں ایکڑ، متوقع پیداوار، فی من قیمت اور تمام خرچے لکھیں۔ ایگری مائنڈ کل آمدنی، کل خرچہ اور منافع بتا دے گا۔"),
    (("barish", "weather", "mausam", "بارش", "موسم"),
     "Mausam tab mein apna city likho. AgriMind temperature, nami, barish ka chance aur farming warning bata dega.",
     "موسم والے حصے میں اپنے شہر کا نام لکھیں۔ ایگری مائنڈ درجہ حرارت، نمی، بارش کا امکان اور کاشتکاری کی تنبیہ بتا دے گا۔"),
    (("keera", "aphid", "pest", "insect", "کیڑا", "کیڑے", "تيلا"),
     "Keeray pehle pehchano, har keeray par spray zaroori nahi. Leaf ke neechay check karo aur zyada nuqsan ho to agriculture expert se safe pesticide aur dose confirm karo.",
     "پہلے کیڑے کی پہچان کریں، ہر کیڑے پر سپرے ضروری نہیں۔ پتے کے نیچے دیکھیں اور زیادہ نقصان ہو تو ماہر سے محفوظ دوائی اور مقدار کی تصدیق کریں۔"),
]


def _topic(question: str):
    q = question.lower().strip()
    for keys, roman, urdu in ANSWERS:
        if any(k in q for k in keys):
            return roman, urdu
    return None


def chatbot_answer(question: str) -> str:
    found = _topic(question)
    if found:
        return found[0]
    return ("Main abhi wheat ke in topics par madad kar sakta hoon: rust/bemaari, "
            "khad (urea/DAP), pani, beej, mausam, keeray aur profit. "
            "Maslan poocho: 'Urea kab doon?' ya 'Yellow rust kya hai?'")


def chatbot_answer_urdu(question: str) -> str:
    """Urdu-script answer, for text-to-speech voice output."""
    found = _topic(question)
    if found:
        return found[1]
    return ("میں ابھی گندم کے ان موضوعات پر مدد کر سکتا ہوں: رسٹ اور بیماری، "
            "کھاد، پانی، بیج، موسم، کیڑے اور منافع۔ مثال کے طور پر پوچھیں: یوریا کب دوں؟")


def fertilizer_estimate(acres: float, soil: str) -> dict:
    factor = {"Kamzor": 1.15, "Darmiyani": 1.0, "Achi": 0.85}[soil]
    return {"dap_bags": round(acres * 1.0 * factor, 1),
            "urea_bags": round(acres * 2.0 * factor, 1),
            "note": ("Ye sirf aam estimate hai: DAP sowing par, urea 2 barabar hisso mein "
                     "(pehle pani aur doosre pani ke aas paas). Final faisla soil test "
                     "aur local agriculture expert ki hidayat se karo.")}


def profit_estimate(acres, yield_maund_per_acre, price_per_maund, costs: dict) -> dict:
    revenue = acres * yield_maund_per_acre * price_per_maund
    total_cost = sum(costs.values())
    profit = revenue - total_cost
    breakeven = total_cost / (acres * price_per_maund) if acres and price_per_maund else 0
    return {"revenue": revenue, "total_cost": total_cost, "profit": profit,
            "profit_per_acre": profit / acres if acres else 0,
            "breakeven_yield": round(breakeven, 1)}


# (days after sowing, title, detail) — general Punjab wheat guidance,
# always presented as an estimate, not a fixed prescription.
CROP_SCHEDULE = [
    (0, "Sowing (Boai)", "DAP sowing ke waqt do. Beej certified aur saaf rakho."),
    (20, "Pehla pani + Urea (pehla hissa)", "Sowing ke 20-25 din baad pehla pani do, saath urea ka pehla hissa."),
    (35, "Rust / keera check", "Leaf gaur se check karo: peeli pattiyan ya brown dhabbay to nahi? Photo Bemaari Check mein test karo."),
    (45, "Doosra pani + Urea (doosra hissa)", "Doosra pani do aur urea ka doosra hissa mukammal karo."),
    (65, "Booting stage pani", "Bali nikalne se pehle (booting) pani zaroor do, ye yield ke liye ahem hai."),
    (80, "Heading / flowering pani", "Bali aur phool ke stage par nami barqarar rakho, rust dobara check karo."),
    (100, "Grain filling pani", "Dana bharne ke stage par aakhri pani do, zyada dair na karo."),
    (125, "Katai ki tayyari", "Fasal sunahri ho jaye aur dana sakht ho to katai ki tayyari karo. Mausam dekh kar katai karo."),
]


def crop_calendar(sowing: date, today: date = None) -> dict:
    """Wheat schedule from sowing date: age, next task, full list."""
    today = today or date.today()
    age = (today - sowing).days
    schedule = [{"date": sowing + timedelta(days=days), "days": days,
                 "title": title, "detail": detail}
                for days, title, detail in CROP_SCHEDULE]
    upcoming = [s for s in schedule if s["date"] >= today]
    return {"age_days": age, "schedule": schedule,
            "next_task": upcoming[0] if upcoming else None,
            "note": ("Ye aam estimate hai. Variety, ilaqa, barish aur zameen ki nami "
                     "ke hisab se dates aage peeche ho sakti hain. Final faisla "
                     "local agriculture expert ki hidayat se karo.")}


def transcribe_audio(audio_path: str) -> str:
    """Urdu speech-to-text from a recorded audio file (needs internet)."""
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    with sr.AudioFile(audio_path) as source:
        audio = recognizer.record(source)
    try:
        return recognizer.recognize_google(audio, language="ur-PK")
    except sr.UnknownValueError:
        # Fall back to English/Roman recognition.
        return recognizer.recognize_google(audio, language="en-US")


def answer_audio_file(question: str, out_path: str) -> str:
    """Speak the Urdu answer for a question into an MP3 file (needs internet)."""
    from gtts import gTTS
    gTTS(text=chatbot_answer_urdu(question), lang="ur").save(out_path)
    return out_path


# --- Live mandi rate (wheat) ---
# No free official AMIS API was found, so this reads the daily public
# mandi page (compiled from AMIS bulletins) and always returns the
# source + date so the farmer can judge how fresh the rate is.
MANDI_CITIES = {
    "Lahore": "lahore", "Rawalpindi": "rawalpindi", "Karachi": "karachi",
    "Sargodha": "sargodha", "Gujrat": "gujrat", "Pakpattan": "pakpattan",
    "Sheikhupura": "sheikhupura", "Chiniot": "chiniot",
    "Rahim Yar Khan": "rahim-yar-khan", "Hyderabad": "hyderabad",
    "Mardan": "mardan", "Dera Ismail Khan": "di-khan",
}


def get_mandi_rate(city: str = "Lahore") -> dict:
    """Today's wheat rate (Rs per maund / 40 kg) for a mandi city."""
    import re
    slug = MANDI_CITIES.get(city, city.strip().lower().replace(" ", "-"))
    url = f"https://www.kisankapakistan.com.pk/prices/{slug}"
    html = requests.get(url, timeout=20,
                        headers={"User-Agent": "Mozilla/5.0 AgriMindAI"}).text
    text = re.sub(r"<[^>]+>", " ", html)  # strip tags/comments
    text = re.sub(r"\s+", " ", text)
    price = re.search(r"Rs\s*([\d,]+)\s*/\s*40\s*KG", text)
    if not price:
        raise ValueError("Aaj ka rate nahi mila. Thodi dair baad dobara try karo, "
                         "ya Munafa tab mein rate khud likh do.")
    date_match = re.search(r"Mandi\s*[•·]\s*([0-9]{1,2}\s+\w{3,9}\s+[0-9]{4})", text)
    return {"city": city, "price_per_maund": int(price.group(1).replace(",", "")),
            "date": date_match.group(1) if date_match else "date maloom nahi",
            "source": "Kisan Ka Pakistan (AMIS bulletins se compiled)", "url": url}


# --- Feedback system (Supabase, with local fallback) ---
def save_feedback(tool: str, input_text: str, result: str, correct: bool,
                  correct_label: str = "", city: str = "") -> str:
    """Save one feedback record.

    If SUPABASE_URL and SUPABASE_ANON_KEY are set (Streamlit secrets /
    Colab Secrets / environment), the record goes to the Supabase
    `feedback` table. Otherwise it is appended to a local
    feedback_log.jsonl so nothing is lost during testing.
    """
    import json
    import os
    from datetime import datetime, timezone
    record = {"tool": tool, "input_text": input_text[:1000],
              "result": result[:1000], "correct": bool(correct),
              "correct_label": correct_label, "city": city,
              "created_at": datetime.now(timezone.utc).isoformat()}
    # Project URL secret nahi hota, is liye default code mein hai.
    # SUPABASE_URL secret sirf tab chahiye jab project badalna ho.
    url = os.environ.get(
        "SUPABASE_URL", "https://ngynvdkfppdactbeojox.supabase.co").rstrip("/")
    # Publishable key secret nahi hoti (RLS se sirf feedback insert hota
    # hai), is liye default code mein hai. Secret key kabhi yahan nahi.
    key = os.environ.get(
        "SUPABASE_ANON_KEY",
        "sb_publishable_dDWK5vDPU-n3mQELS0psrw_0BUbovqq")
    if url and key:
        try:
            headers = {"apikey": key, "Content-Type": "application/json",
                       "Prefer": "return=minimal"}
            if not key.startswith("sb_publishable_"):
                # Purani anon key (JWT) ke liye Bearer bhi chahiye;
                # nayi publishable key sirf apikey header mein jati hai.
                headers["Authorization"] = f"Bearer {key}"
            resp = requests.post(f"{url}/rest/v1/feedback", json=record,
                                 timeout=15, headers=headers)
            if resp.status_code in (200, 201, 204):
                return "Shukriya! Feedback Supabase mein save ho gaya. ✅"
            fail = f"Supabase ne feedback reject kiya (error {resp.status_code})"
        except requests.RequestException:
            fail = "Supabase se connect nahi ho saka"
    else:
        fail = ""
    with open("feedback_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    if fail:
        return (f"⚠️ {fail}. Feedback local file mein save kar liya hai, "
                "lekin Supabase mein NAHI gaya. Secrets (SUPABASE_URL / "
                "SUPABASE_ANON_KEY) check karo.")
    return ("Shukriya! Feedback save ho gaya (abhi local file mein hai; "
            "Supabase connect honay par wahan jaye ga). ✅")
