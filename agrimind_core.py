"""AgriMind AI core logic.

Disease check: trained MobileNetV2 models (wheat/maize, see
model_predict) are the primary path; analyse_leaf_image below is only a
transparent colour-based fallback when a model cannot load. Neither is
a lab diagnosis and neither must be presented as one.
"""
import os
import re
from datetime import date, timedelta

from PIL import Image
import requests


def analyse_leaf_image(image: Image.Image) -> dict:
    """Estimate Healthy / Yellow Rust / Brown Rust from leaf colours."""
    try:
        img = image.convert("RGB").resize((220, 220))
    except Exception:
        return {"label": "Photo clear nahi", "confidence": 0,
                "green": 0, "yellow": 0, "brown": 0,
                "advice": "Photo khul nahi saki. Leaf ki clear photo dobara lo."}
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
    if gp + yp + bp < 20:
        # Mostly background / not a close-up leaf: never call this
        # "Healthy" (a grey wall previously scored Healthy at 60%).
        return {"label": "Photo clear nahi", "confidence": 0,
                "green": round(gp, 1), "yellow": round(yp, 1),
                "brown": round(bp, 1),
                "advice": "Leaf ki clear, qareeb se photo dobara lo. "
                          "Background simple rakho."}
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
    """Free Open-Meteo weather, no API key needed.

    Never raises KeyError/TypeError on odd API payloads (null rain
    probabilities, missing fields): falls back to MET Norway, and if
    that also fails raises a friendly ValueError callers already catch.
    """
    city = str(city or "").strip()
    if not city:
        raise ValueError("City ka naam likho, maslan Lahore, Multan, Faisalabad.")
    try:
        geo = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                           params={"name": city, "count": 5, "countryCode": "PK"},
                           timeout=15).json()
    except Exception:
        raise ValueError("Weather service se connect nahi ho saka. "
                         "Internet check karke dobara try karo.")
    results = [r for r in (geo.get("results") or [])
               if isinstance(r, dict) and r.get("name")
               and r.get("latitude") is not None
               and r.get("longitude") is not None] \
        if isinstance(geo, dict) else []
    if not results:
        raise ValueError("City nahi mila. Spelling check karo, maslan Lahore, Multan, Faisalabad.")
    # Prefer an exact name match: searching "Bahawalnagar" otherwise
    # returns Bahawalpur first.
    place = next((r for r in results
                  if r["name"].lower() == city.lower()), results[0])
    try:
        data = requests.get("https://api.open-meteo.com/v1/forecast", params={
            "latitude": place["latitude"], "longitude": place["longitude"],
            "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "forecast_days": 3, "timezone": "Asia/Karachi"}, timeout=15).json()
    except Exception:
        data = {}
    cur = data.get("current") if isinstance(data, dict) else None
    daily = data.get("daily") if isinstance(data, dict) else None
    if not isinstance(cur, dict) or not isinstance(daily, dict) \
            or cur.get("temperature_2m") is None:
        # Open-Meteo kabhi daily limit par error deta hai; backup source.
        try:
            return _weather_fallback(city, place)
        except Exception:
            raise ValueError("Weather abhi load nahi ho saka. "
                             "Thodi dair baad dobara try karo.")
    def _nums(key):
        return [v for v in (daily.get(key) or []) if isinstance(v, (int, float))]
    rain_probs = _nums("precipitation_probability_max")
    tmaxs = _nums("temperature_2m_max")
    humidity = cur.get("relative_humidity_2m") or 0
    warnings, warning_keys = [], []
    if rain_probs and max(rain_probs) >= 60:
        warnings.append("🌧️ High rain chance in the next 3 days. Avoid spraying/fertilizer before rain.")
        warning_keys.append("warn_rain")
    if humidity >= 75:
        warnings.append("💧 High humidity. Wheat rust risk may increase — check the leaves.")
        warning_keys.append("warn_humidity")
    if tmaxs and max(tmaxs) >= 38:
        warnings.append("☀️ High heat expected. Irrigate in the morning or evening.")
        warning_keys.append("warn_heat")
    if not warnings:
        warnings.append("✅ No major weather warning for the next 3 days.")
        warning_keys.append("warn_none")
    times = daily.get("time") or []
    days = []
    for i in range(min(3, len(times))):
        def _at(key, default=0):
            vals = daily.get(key) or []
            v = vals[i] if i < len(vals) else default
            return v if isinstance(v, (int, float)) else default
        days.append((times[i], _at("temperature_2m_max"),
                     _at("temperature_2m_min"),
                     _at("precipitation_probability_max")))
    if not days:
        days = [("Today", cur["temperature_2m"], cur["temperature_2m"],
                 rain_probs[0] if rain_probs else 0)]
    return {"place": f'{place["name"]}, {place.get("admin1") or "Pakistan"}',
            "temp": cur["temperature_2m"], "humidity": humidity,
            "rain_now": cur.get("precipitation") or 0,
            "wind": cur.get("wind_speed_10m") or 0,
            "days": days, "warnings": warnings,
            "warning_keys": warning_keys}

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
    series = ((d.get("properties") or {}).get("timeseries") or []) \
        if isinstance(d, dict) else []
    if not series:
        raise ValueError("Backup weather bhi nahi mila.")
    cur = series[0]["data"]["instant"]["details"]
    pkt = timezone(timedelta(hours=5))
    by_day = {}
    for entry in series:
        local = datetime.fromisoformat(
            entry["time"].replace("Z", "+00:00")).astimezone(pkt)
        day = by_day.setdefault(local.date().isoformat(),
                                {"temps": [], "rain": 0.0})
        _temp = (entry.get("data", {}).get("instant", {})
                 .get("details", {}).get("air_temperature"))
        if isinstance(_temp, (int, float)):
            day["temps"].append(_temp)
        nxt = ((entry.get("data") or {}).get("next_6_hours") or {}).get(
            "details") or {}
        _amt = nxt.get("precipitation_amount")
        if isinstance(_amt, (int, float)):
            day["rain"] = max(day["rain"], _amt)
    days = []
    for date in [d for d in sorted(by_day) if by_day[d]["temps"]][:3]:
        info = by_day[date]
        chance = (5 if info["rain"] == 0 else 30 if info["rain"] < 1
                  else 60 if info["rain"] < 5 else 85)
        days.append((date, max(info["temps"]), min(info["temps"]), chance))
    if not days:
        raise ValueError("Backup weather bhi nahi mila.")
    warnings, warning_keys = [], []
    if max(day[3] for day in days) >= 60:
        warnings.append("🌧️ High rain chance in the next 3 days. Avoid spraying/fertilizer before rain.")
        warning_keys.append("warn_rain")
    if (cur.get("relative_humidity") or 0) >= 75:
        warnings.append("💧 High humidity. Wheat rust risk may increase — check the leaves.")
        warning_keys.append("warn_humidity")
    if max(day[1] for day in days) >= 38:
        warnings.append("☀️ High heat expected. Irrigate in the morning or evening.")
        warning_keys.append("warn_heat")
    if not warnings:
        warnings.append("✅ No major weather warning for the next 3 days.")
        warning_keys.append("warn_none")
    rain_now = series[0]["data"].get("next_1_hours", {}).get(
        "details", {}).get("precipitation_amount", 0.0)
    return {"place": f'{place["name"]}, {place.get("admin1") or "Pakistan"}',
            "temp": cur.get("air_temperature", days[0][1]),
            "humidity": round(cur.get("relative_humidity") or 0),
            "rain_now": rain_now,
            "wind": round((cur.get("wind_speed") or 0) * 3.6, 1),
            "days": days, "warnings": warnings,
            "warning_keys": warning_keys}

def _spray_from_weather(w: dict) -> dict:
    """Spray window from weather only. Reasons are (key, params) pairs so
    the UI can translate them; 'summary' is a plain-English version."""
    rain_today = w["days"][0][3] if w["days"] else 0
    rain_tomorrow = w["days"][1][3] if len(w["days"]) > 1 else 0
    reasons, level = [], 0  # 0 good, 1 caution, 2 avoid
    def add(lvl, key, **kw):
        nonlocal level
        level = max(level, lvl)
        reasons.append((key, kw))
    if w["rain_now"] > 0:
        add(2, "spray_raining_now")
    if rain_today >= 60:
        add(2, "spray_rain_high", rain=rain_today)
    elif rain_today >= 30:
        add(1, "spray_rain_medium", rain=rain_today)
    else:
        add(0, "spray_rain_low", rain=rain_today)
    if rain_tomorrow >= 60 and rain_today < 60:
        add(1, "spray_rain_tomorrow", rain=rain_tomorrow)
    if w["wind"] > 20:
        add(2, "spray_wind_high", wind=w["wind"])
    elif w["wind"] > 15:
        add(1, "spray_wind_medium", wind=w["wind"])
    elif w["wind"] < 3:
        add(1, "spray_wind_calm", wind=w["wind"])
    else:
        add(0, "spray_wind_good", wind=w["wind"])
    if w["temp"] >= 38:
        add(2, "spray_heat_high", temp=w["temp"])
    elif w["temp"] >= 35:
        add(1, "spray_heat_medium", temp=w["temp"])
    if w["humidity"] < 40:
        add(1, "spray_humidity_low", humidity=w["humidity"])
    elif w["humidity"] >= 85:
        add(1, "spray_humidity_high", humidity=w["humidity"])
    verdict = {0: "good", 1: "caution", 2: "avoid"}[level]
    summary = {"good": "Good time to spray — calm wind and low rain chance. "
                       "Morning or evening is best.",
               "caution": "Spray with caution — check the reasons below; "
                          "early morning is the safest window.",
               "avoid": "Do not spray now — the spray may wash off or drift "
                        "away. Wait for calmer, drier weather."}[verdict]
    return {"place": w["place"], "verdict": verdict, "reasons": reasons,
            "summary": summary, "weather": w}


def spray_advice(city: str) -> dict:
    """Is now a good time to spray in this city? Uses live weather:
    rain chance today/tomorrow, wind, temperature and humidity."""
    return _spray_from_weather(get_weather(city))


def _irrigation_from_weather(w: dict) -> dict:
    """Irrigation need from weather only (no soil-moisture sensor).
    Reasons are (key, params) pairs for UI translation."""
    rain_soon = max((d[3] for d in w["days"][:2]), default=0)
    tmax = max((d[1] for d in w["days"]), default=w["temp"])
    reasons = []
    if w["rain_now"] > 0:
        verdict = "wait"
        reasons.append(("irr_raining_now", {}))
    elif rain_soon >= 60:
        verdict = "wait"
        reasons.append(("irr_rain_coming", {"rain": rain_soon}))
    elif tmax >= 38 and w["humidity"] < 55:
        verdict = "needed"
        reasons.append(("irr_heat_dry", {"tmax": tmax,
                                         "humidity": w["humidity"]}))
    elif rain_soon >= 30:
        verdict = "check_soil"
        reasons.append(("irr_rain_possible", {"rain": rain_soon}))
    elif w["humidity"] >= 75:
        verdict = "not_urgent"
        reasons.append(("irr_humidity_high", {"humidity": w["humidity"]}))
    else:
        verdict = "check_soil"
        reasons.append(("irr_normal", {"temp": w["temp"],
                                       "humidity": w["humidity"]}))
    if verdict == "needed":
        reasons.append(("irr_morning_evening", {}))
    reasons.append(("irr_check_soil_note", {}))
    summary = {"needed": "Irrigation is likely needed soon — hot and dry "
                         "weather. Water in the morning or evening.",
               "wait": "Wait — rain is falling or likely soon. Irrigating "
                       "now would waste water.",
               "not_urgent": "Irrigation does not look urgent — the air is "
                             "humid. Check soil moisture first.",
               "check_soil": "Weather alone cannot decide — check the soil "
                             "moisture and crop stage, then decide."}[verdict]
    return {"place": w["place"], "verdict": verdict, "reasons": reasons,
            "summary": summary, "weather": w}


def irrigation_advice(city: str) -> dict:
    """Does the crop likely need irrigation in this city? Uses live
    weather: rain chance, heat and humidity. Always confirm with soil
    moisture — AgriMind has no field sensor."""
    return _irrigation_from_weather(get_weather(city))


# Each topic: (keywords in Roman Urdu/English + Urdu script,
# Roman Urdu answer for reading, Urdu-script answer for voice/TTS).
ANSWERS = [
    (("improve wheat", "wheat production", "increase yield",
      "improve yield", "more yield", "yield", "paidawar", "paidavaar",
      "paidawar barha", "paidawar badha", "پیداوار", "پیداوار بڑھ",
      "پیداوار ودھ", "ودھاواں"),
     "Wheat ki paidawar barhane ke liye: 1) certified, rust-resistant beej waqt par boo; 2) soil test ke mutabiq balanced khad do — DAP sowing par, urea 2 hisso mein; 3) khaas stages (tillering, booting, flowering, grain filling) par pani do; 4) jari bootiyan waqt par khatam karo; 5) rust ke liye har hafta patte check karo aur bemaari confirm ho to expert ke mashware se spray karo; 6) fasal pakne par waqt par katai karo.",
     "گندم کی پیداوار بڑھانے کے لیے: 1) تصدیق شدہ، رسٹ کے خلاف مزاحم بیج وقت پر بوئیں؛ 2) مٹی کے ٹیسٹ کے مطابق متوازن کھاد دیں — ڈی اے پی بوائی پر اور یوریا دو حصوں میں؛ 3) خاص مراحل پر پانی دیں؛ 4) جڑی بوٹیاں وقت پر ختم کریں؛ 5) رسٹ کے لیے ہر ہفتے پتے دیکھیں اور بیماری کی تصدیق ہو تو ماہر کے مشورے سے سپرے کریں؛ 6) فصل پکنے پر وقت پر کٹائی کریں۔"),
    # Bare "maize/makai" is NOT a keyword here: it used to swallow every
    # maize question (incl. "maize rust") into the armyworm answer.
    (("surakh", "sundi", "armyworm", "holes in maize", "maize holes",
      "سوراخ", "سنڈی"),
     "Makai ke patton mein surakh aksar sundi (fall armyworm) ki wajah se hote hain. Leaf ke darmiyan wali teh (whorl) khol kar dekho, wahan sundi aur us ka gand (frass) mile ga. Zyada nuqsan ho to agriculture expert se confirm karke hi spray karo, andaza se spray na karo.",
     "مکئی کے پتوں میں سوراخ اکثر سنڈی کی وجہ سے ہوتے ہیں۔ پتے کی درمیانی تہہ کھول کر دیکھیں، وہاں سنڈی ملے گی۔ زیادہ نقصان ہو تو ماہر سے تصدیق کے بعد ہی سپرے کریں۔"),
    (("maize rust", "maize disease", "makai ki bemaari", "makai bemaari",
      "common rust", "gray leaf", "grey leaf", "leaf blight",
      "مکئی کی بیماری", "مکئی رسٹ"),
     "Makai ke patton par chotay brown danay common rust, lambay surmai dhabbay gray leaf spot ya northern leaf blight ho saktay hain. Photo AgriMind ke Bemaari Check mein Maize select karke check karo, phir agriculture expert se confirm karke hi spray karo.",
     "مکئی کے پتوں پر چھوٹے بھورے دانے کامن رسٹ، لمبے سرمئی دھبے گرے لیف سپاٹ یا ناردرن لیف بلائٹ ہو سکتے ہیں۔ تصویر بیماری چیک میں مکئی منتخب کر کے دیکھیں اور ماہر سے تصدیق کے بعد ہی سپرے کریں۔"),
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


# Punjabi (Shahmukhi, Pakistani Punjab) fallback answers, same order as
# ANSWERS above, so a Punjabi voice question still gets a Punjabi reply
# when Gemini is unavailable instead of Roman Urdu.
ANSWERS_PUNJABI_SHAHMUKHI = [
    "کنک دی پیداوار ودھان لئی: 1) تصدیق شدہ، رسٹ توں بچن والا بیج ویلے تے بوو؛ 2) مٹی دے ٹیسٹ دے مطابق متوازن کھاد دیو — ڈی اے پی بوائی ویلے تے یوریا دو حصیاں وچ؛ 3) خاص مرحلیاں تے پانی دیو؛ 4) جڑی بوٹیاں ویلے تے مکاو؛ 5) رسٹ لئی ہر ہفتے پتے ویکھو تے بیماری دی تصدیق ہووے تے ماہر دے مشورے نال سپرے کرو؛ 6) فصل پکن تے ویلے تے کٹائی کرو۔",
    "مکئی دے پتیاں وچ سوراخ اکثر سنڈی (فال آرمی ورم) دی وجہ توں ہوندے نیں۔ پتے دی وچلی تہہ کھول کے ویکھو، اوتھے سنڈی ملے گی۔ زیادہ نقصان ہووے تے ماہر توں تصدیق کر کے ای سپرے کرو، اندازے نال سپرے نہ کرو۔",
    "مکئی دے پتیاں تے نکے بھورے دانے کامن رسٹ، لمبے سرمئی دھبے گرے لیف سپاٹ یا ناردرن لیف بلائٹ ہو سکدے نیں۔ تصویر بیماری چیک وچ مکئی چن کے ویکھو تے ماہر توں تصدیق کر کے ای سپرے کرو۔",
    "رسٹ کنک دی پھپھوندی والی بیماری اے۔ پیلے رسٹ وچ پیلیاں پٹیاں تے بھورے رسٹ وچ بھورے دھبے بندے نیں۔ پتے دی تصویر بیماری چیک وچ ویکھو تے ماہر توں تصدیق کر کے ای سپرے کرو۔",
    "ڈی اے پی بوائی ویلے تے یوریا دو حصیاں وچ دتی جاندی اے۔ پہلا حصہ پہلے پانی نال تے دوجا حصہ دوجے پانی دے نیڑے دیو۔ صحیح مقدار مٹی دے ٹیسٹ تے منحصر اے۔",
    "کنک نوں خاص مرحلیاں تے پانی چاہیدا اے۔ پہلا پانی عام طور تے بوائی دے ویہہ توں پچی دن بعد دیو، فیر شاخاں نکلن، بالی بنن، پھل آن تے دانہ بھرن دے مرحلے تے پانی دیو۔",
    "تصدیق شدہ، صاف تے رسٹ توں بچن والا کنک دا بیج ورتو۔ بیج دی مقدار قسم، بوائی دے ویلے تے زمین تے منحصر اے۔",
    "منافع والے حصے وچ ایکڑ، متوقع پیداوار، فی من قیمت تے سارے خرچے لکھو۔ ایگری مائنڈ کل آمدنی، کل خرچہ تے منافع دس دے گا۔",
    "موسم والے حصے وچ اپنے شہر دا ناں لکھو۔ ایگری مائنڈ درجہ حرارت، نمی، بارش دا امکان تے کھیتی دی تنبیہ دس دے گا۔",
    "پہلاں کیڑے دی پچھان کرو، ہر کیڑے تے سپرے ضروری نئیں۔ پتے دے ہیٹھ ویکھو تے زیادہ نقصان ہووے تے ماہر توں محفوظ دوائی تے مقدار دی تصدیق کرو۔",
]


# English fallback answers, same order as ANSWERS, so an English
# question still gets an exact English reply when Gemini is busy.
ANSWERS_ENGLISH = [
    ("To improve wheat production: 1) sow certified, rust-resistant seed "
     "on time; 2) use balanced fertilizer based on a soil test — DAP at "
     "sowing and urea in two splits; 3) irrigate at key stages "
     "(tillering, booting, flowering and grain filling); 4) control "
     "weeds early; 5) check leaves weekly for rust and spray only after "
     "expert confirmation; 6) harvest on time when the crop is ripe."),
    ("Holes in maize leaves are often caused by fall armyworm. Open the "
     "leaf whorl and check for the caterpillar and its frass. If damage "
     "is heavy, confirm with an agriculture expert before spraying."),
    ("Small brown pustules on maize leaves may be common rust; long "
     "grey spots may be gray leaf spot or northern leaf blight. Check a "
     "photo in Crop Disease Detection with Maize selected and confirm "
     "with an expert before spraying."),
    ("Rust is a fungal wheat disease. Yellow rust makes yellow stripes; "
     "brown rust makes brown/orange spots. Check a leaf photo in Crop "
     "Disease Detection and confirm with an expert before spraying."),
    ("As a general estimate, DAP is applied at sowing and urea in two "
     "splits. The right quantity depends on a soil test, your land and "
     "the previous crop. Use the Fertilizer Guide for an estimate."),
    ("Wheat needs water at key stages: first irrigation usually 20-25 "
     "days after sowing, then at tillering, booting, flowering and grain "
     "filling. Decide using rainfall and soil moisture."),
    ("Use certified, clean, rust-resistant wheat seed. Seed quantity "
     "depends on variety, sowing time and land; the locally recommended "
     "variety is best."),
    ("In Market & Profit, enter acres, expected yield, price per maund "
     "and all costs. AgriMind will show revenue, total cost, profit and "
     "break-even yield."),
    ("Enter your city in Weather Insights. AgriMind shows temperature, "
     "humidity, rain chance and farming warnings."),
    ("Identify the pest first; not every pest needs spraying. Check "
     "under the leaves and, if damage is heavy, confirm a safe pesticide "
     "and dose with an agriculture expert."),
]


def _keyword_hit(keyword: str, q: str) -> bool:
    """Latin keywords match whole words/phrases only, so e.g. "water"
    does not fire inside "watermelon"; script keywords match as-is."""
    if keyword.isascii():
        return re.search(r"\b" + re.escape(keyword) + r"\b", q) is not None
    return keyword in q


def _topic(question: str):
    q = str(question or "").lower().strip()
    for keys, roman, urdu in ANSWERS:
        if any(_keyword_hit(k, q) for k in keys):
            return roman, urdu
    return None


def chatbot_answer(question: str, language: str = None) -> str:
    """Keyword fallback answer, in the farmer's language when known.

    Punjabi (Shahmukhi) and Urdu get script answers so voice/TTS stays
    clear; English gets the English answer; other languages keep the
    Roman Urdu answer.
    """
    lang = str(language or "").lower()
    q = str(question or "").lower().strip()
    # Shahmukhi answers only for Shahmukhi Punjabi. Gurmukhi Punjabi and
    # Hindi have no fallback texts yet, so they get the English answer
    # (documented fallback) instead of a wrong-script Shahmukhi one.
    shahmukhi = "shahmukhi" in lang
    english_fallback = lang in ("english", "hindi") or (
        "punjabi" in lang and not shahmukhi)
    for i, (keys, roman, urdu) in enumerate(ANSWERS):
        if any(_keyword_hit(k, q) for k in keys):
            if shahmukhi:
                return ANSWERS_PUNJABI_SHAHMUKHI[i]
            if lang == "urdu":
                return urdu
            if english_fallback:
                return ANSWERS_ENGLISH[i]
            return roman
    if english_fallback:
        return ("I can help with these topics: wheat yield, rust/disease, "
                "fertilizer (urea/DAP), water, seed, weather, pests and "
                "profit. For example, ask: 'How can I improve wheat "
                "production?' or 'When should I apply urea?'")
    if shahmukhi:
        return ("مینو ایہناں موضوعاں تے مدد کر سکدا واں: بیماری، کھاد، پانی، "
                "بیج، موسم، کیڑے تے منافع۔ مثال دے طور تے پچھو: یوریا کدوں دیواں؟")
    if lang == "urdu":
        return chatbot_answer_urdu(question)
    return ("Main in topics par madad kar sakta hoon: wheat paidawar, "
            "rust/bemaari, khad (urea/DAP), pani, beej, mausam, keeray "
            "aur profit. Maslan poocho: 'Wheat ki paidawar kaise "
            "barhaoon?' ya 'Urea kab doon?'")


def chatbot_answer_urdu(question: str) -> str:
    """Urdu-script answer, for text-to-speech voice output."""
    found = _topic(question)
    if found:
        return found[1]
    return ("میں ان موضوعات پر مدد کر سکتا ہوں: رسٹ اور بیماری، "
            "کھاد، پانی، بیج، موسم، کیڑے اور منافع۔ مثال کے طور پر پوچھیں: یوریا کب دوں؟")


def fertilizer_estimate(acres: float, soil: str) -> dict:
    try:
        acres = max(0.0, float(acres or 0))
    except (TypeError, ValueError):
        acres = 0.0
    factor = {"Kamzor": 1.15, "Darmiyani": 1.0, "Achi": 0.85}.get(
        str(soil or "").split(" ")[0], 1.0)
    return {"dap_bags": round(acres * 1.0 * factor, 1),
            "urea_bags": round(acres * 2.0 * factor, 1),
            "note": ("Ye sirf aam estimate hai: DAP sowing par, urea 2 barabar hisso mein "
                     "(pehle pani aur doosre pani ke aas paas). Final faisla soil test "
                     "aur local agriculture expert ki hidayat se karo.")}


def profit_estimate(acres, yield_maund_per_acre, price_per_maund, costs: dict) -> dict:
    def _nonneg(v):
        try:
            return max(0.0, float(v or 0))
        except (TypeError, ValueError):
            return 0.0
    acres = _nonneg(acres)
    yield_maund_per_acre = _nonneg(yield_maund_per_acre)
    price_per_maund = _nonneg(price_per_maund)
    revenue = acres * yield_maund_per_acre * price_per_maund
    total_cost = sum(_nonneg(v) for v in (costs or {}).values())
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


# Calendar text per UI language, same order as CROP_SCHEDULE.
# "en" is the English schedule; Roman Urdu stays the default fallback.
CROP_SCHEDULE_I18N = {
    "en": [
        ("Sowing", "Apply DAP at sowing. Use certified, clean seed."),
        ("First irrigation + urea (first half)", "Irrigate 20-25 days after sowing, with the first half of urea."),
        ("Rust / pest check", "Check leaves carefully: yellow stripes or brown spots? Test a photo in Crop Disease Detection."),
        ("Second irrigation + urea (second half)", "Give the second irrigation and complete the second half of urea."),
        ("Booting-stage irrigation", "Irrigate before the head emerges (booting); this stage matters for yield."),
        ("Heading / flowering irrigation", "Keep moisture at heading and flowering; check for rust again."),
        ("Grain-filling irrigation", "Give the last irrigation at grain filling; do not delay too long."),
        ("Harvest preparation", "Prepare to harvest when the crop is golden and grain is hard. Check the weather first."),
    ],
    "ur": [
        ("بوائی", "بوائی کے وقت ڈی اے پی ڈالیں۔ تصدیق شدہ، صاف بیج استعمال کریں۔"),
        ("پہلا پانی + یوریا (پہلا حصہ)", "بوائی کے 20-25 دن بعد پہلا پانی دیں، ساتھ یوریا کا پہلا حصہ۔"),
        ("زنگ / کیڑا جانچ", "پتے غور سے دیکھیں: پیلی دھاریاں یا بھورے دھبے تو نہیں؟ تصویر بیماری جانچ میں دیکھیں۔"),
        ("دوسرا پانی + یوریا (دوسرا حصہ)", "دوسرا پانی دیں اور یوریا کا دوسرا حصہ مکمل کریں۔"),
        ("بوٹنگ مرحلے کا پانی", "بالی نکلنے سے پہلے (بوٹنگ) پانی ضرور دیں، یہ پیداوار کے لیے اہم ہے۔"),
        ("بالی / پھول کا پانی", "بالی اور پھول کے مرحلے پر نمی برقرار رکھیں، زنگ دوبارہ دیکھیں۔"),
        ("دانہ بھرنے کا پانی", "دانہ بھرنے کے مرحلے پر آخری پانی دیں، زیادہ دیر نہ کریں۔"),
        ("کٹائی کی تیاری", "فصل سنہری ہو جائے اور دانہ سخت ہو تو کٹائی کی تیاری کریں۔ موسم دیکھ کر کٹائی کریں۔"),
    ],
    "pa_pk": [
        ("بجائی", "بجائی ویلے ڈی اے پی پاؤ۔ پکا (تصدیق شدہ)، صاف بیج ورتو۔"),
        ("پہلا پانی + یوریا (پہلا حصہ)", "بجائی توں 20-25 دن بعد پہلا پانی دیو، نال یوریا دا پہلا حصہ۔"),
        ("زنگ / کیڑا جانچ", "پتے غور نال ویکھو: پیلیاں دھاریاں یا بھورے دھبے تے نہیں؟ تصویر بیماری جانچ وچ ویکھو۔"),
        ("دوجا پانی + یوریا (دوجا حصہ)", "دوجا پانی دیو تے یوریا دا دوجا حصہ پورا کرو۔"),
        ("بوٹنگ مرحلے دا پانی", "بالی نکلن توں پہلاں (بوٹنگ) پانی ضرور دیو، ایہہ پیداوار لئی اہم اے۔"),
        ("بالی / پھل دا پانی", "بالی تے پھل دے مرحلے تے نمی برقرار رکھو، زنگ فیر ویکھو۔"),
        ("دانہ بھرن دا پانی", "دانہ بھرن دے مرحلے تے آخری پانی دیو، ودھ دیر نہ کرو۔"),
        ("وڈھائی دی تیاری", "فصل سنہری ہو جاوے تے دانہ سخت ہووے تے وڈھائی دی تیاری کرو۔ موسم ویکھ کے وڈھائی کرو۔"),
    ],
    "hi": [
        ("बुवाई", "बुवाई के समय DAP डालें। प्रमाणित, साफ बीज उपयोग करें।"),
        ("पहला पानी + यूरिया (पहला भाग)", "बुवाई के 20-25 दिन बाद पहला पानी दें, साथ यूरिया का पहला भाग।"),
        ("रतुआ / कीट जांच", "पत्ते ध्यान से देखें: पीली धारियां या भूरे धब्बे तो नहीं? तस्वीर रोग जांच में देखें।"),
        ("दूसरा पानी + यूरिया (दूसरा भाग)", "दूसरा पानी दें और यूरिया का दूसरा भाग पूरा करें।"),
        ("बूटिंग अवस्था का पानी", "बाली निकलने से पहले (बूटिंग) पानी ज़रूर दें, यह उपज के लिए महत्वपूर्ण है।"),
        ("बाली / फूल का पानी", "बाली और फूल की अवस्था पर नमी बनाए रखें, रतुआ फिर देखें।"),
        ("दाना भरने का पानी", "दाना भरने की अवस्था पर आखिरी पानी दें, ज़्यादा देर न करें।"),
        ("कटाई की तैयारी", "फसल सुनहरी हो जाए और दाना सख्त हो तो कटाई की तैयारी करें। मौसम देखकर कटाई करें।"),
    ],
    "pa": [
        ("ਬਿਜਾਈ", "ਬਿਜਾਈ ਵੇਲੇ DAP ਪਾਓ। ਪ੍ਰਮਾਣਿਤ, ਸਾਫ਼ ਬੀਜ ਵਰਤੋ।"),
        ("ਪਹਿਲਾ ਪਾਣੀ + ਯੂਰੀਆ (ਪਹਿਲਾ ਹਿੱਸਾ)", "ਬਿਜਾਈ ਤੋਂ 20-25 ਦਿਨ ਬਾਅਦ ਪਹਿਲਾ ਪਾਣੀ ਦਿਓ, ਨਾਲ ਯੂਰੀਆ ਦਾ ਪਹਿਲਾ ਹਿੱਸਾ।"),
        ("ਕੁੰਗੀ / ਕੀੜਾ ਜਾਂਚ", "ਪੱਤੇ ਧਿਆਨ ਨਾਲ ਦੇਖੋ: ਪੀਲੀਆਂ ਧਾਰੀਆਂ ਜਾਂ ਭੂਰੇ ਧੱਬੇ ਤਾਂ ਨਹੀਂ? ਤਸਵੀਰ ਬਿਮਾਰੀ ਜਾਂਚ ਵਿੱਚ ਦੇਖੋ।"),
        ("ਦੂਜਾ ਪਾਣੀ + ਯੂਰੀਆ (ਦੂਜਾ ਹਿੱਸਾ)", "ਦੂਜਾ ਪਾਣੀ ਦਿਓ ਅਤੇ ਯੂਰੀਆ ਦਾ ਦੂਜਾ ਹਿੱਸਾ ਪੂਰਾ ਕਰੋ।"),
        ("ਬੂਟਿੰਗ ਅਵਸਥਾ ਦਾ ਪਾਣੀ", "ਬਾਲੀ ਨਿਕਲਣ ਤੋਂ ਪਹਿਲਾਂ (ਬੂਟਿੰਗ) ਪਾਣੀ ਜ਼ਰੂਰ ਦਿਓ, ਇਹ ਉਪਜ ਲਈ ਮਹੱਤਵਪੂਰਨ ਹੈ।"),
        ("ਬਾਲੀ / ਫੁੱਲ ਦਾ ਪਾਣੀ", "ਬਾਲੀ ਅਤੇ ਫੁੱਲ ਦੀ ਅਵਸਥਾ 'ਤੇ ਨਮੀ ਬਣਾਈ ਰੱਖੋ, ਕੁੰਗੀ ਫਿਰ ਦੇਖੋ।"),
        ("ਦਾਣਾ ਭਰਨ ਦਾ ਪਾਣੀ", "ਦਾਣਾ ਭਰਨ ਦੀ ਅਵਸਥਾ 'ਤੇ ਆਖਰੀ ਪਾਣੀ ਦਿਓ, ਵੱਧ ਦੇਰ ਨਾ ਕਰੋ।"),
        ("ਵਾਢੀ ਦੀ ਤਿਆਰੀ", "ਫਸਲ ਸੁਨਹਿਰੀ ਹੋ ਜਾਵੇ ਅਤੇ ਦਾਣਾ ਸਖ਼ਤ ਹੋਵੇ ਤਾਂ ਵਾਢੀ ਦੀ ਤਿਆਰੀ ਕਰੋ। ਮੌਸਮ ਦੇਖ ਕੇ ਵਾਢੀ ਕਰੋ।"),
    ],
}
CROP_CALENDAR_NOTES = {
    "en": "This is a general estimate. Dates can shift with variety, area, rain and soil moisture. Confirm the final decision with a local agriculture expert.",
    "ur": "یہ عمومی اندازہ ہے۔ قسم، علاقے، بارش اور زمین کی نمی کے مطابق تاریخیں آگے پیچھے ہو سکتی ہیں۔ حتمی فیصلہ مقامی زرعی ماہر کی ہدایت سے کریں۔",
    "pa_pk": "ایہہ عمومی اندازہ اے۔ قسم، علاقے، مینہ تے زمین دی نمی مطابق تاریخاں اگے پچھے ہو سکدیاں نیں۔ آخری فیصلہ مقامی کھیتی ماہر دی ہدایت نال کرو۔",
    "hi": "यह सामान्य अनुमान है। किस्म, क्षेत्र, बारिश और मिट्टी की नमी के अनुसार तारीखें आगे-पीछे हो सकती हैं। अंतिम फैसला स्थानीय कृषि विशेषज्ञ की सलाह से करें।",
    "pa": "ਇਹ ਆਮ ਅਨੁਮਾਨ ਹੈ। ਕਿਸਮ, ਖੇਤਰ, ਮੀਂਹ ਅਤੇ ਮਿੱਟੀ ਦੀ ਨਮੀ ਅਨੁਸਾਰ ਤਾਰੀਖ਼ਾਂ ਅੱਗੇ-ਪਿੱਛੇ ਹੋ ਸਕਦੀਆਂ ਹਨ। ਆਖਰੀ ਫੈਸਲਾ ਸਥਾਨਕ ਖੇਤੀ ਮਾਹਰ ਦੀ ਸਲਾਹ ਨਾਲ ਕਰੋ।",
}


def crop_calendar(sowing: date, today: date = None, lang: str = "en") -> dict:
    """Wheat schedule from sowing date: age, next task, full list."""
    today = today or date.today()
    age = (today - sowing).days
    texts = CROP_SCHEDULE_I18N.get(lang)
    schedule = []
    for i, (days, title, detail) in enumerate(CROP_SCHEDULE):
        if texts and i < len(texts):
            title, detail = texts[i]
        schedule.append({"date": sowing + timedelta(days=days),
                         "days": days, "title": title, "detail": detail})
    upcoming = [s for s in schedule if s["date"] >= today]
    return {"age_days": age, "schedule": schedule,
            "next_task": upcoming[0] if upcoming else None,
            "note": CROP_CALENDAR_NOTES.get(
                lang,
                "Ye aam estimate hai. Variety, ilaqa, barish aur zameen ki "
                "nami ke hisab se dates aage peeche ho sakti hain. Final "
                "faisla local agriculture expert ki hidayat se karo.")}


def transcribe_audio(audio_path: str, language: str = None) -> str:
    """Speech-to-text from a recorded audio file (needs internet).

    The UI language is tried first: recognize_google rarely errors on
    the wrong language, it just returns gibberish in that script, so
    always trying Urdu first mis-heard English speakers.
    """
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    with sr.AudioFile(audio_path) as source:
        audio = recognizer.record(source)
    _first = {"en": "en-US", "ur": "ur-PK", "pa_pk": "ur-PK",
              "hi": "hi-IN", "pa": "pa-IN"}.get(
                  str(language or "").lower())
    _order = [_first] if _first else []
    _order += [c for c in ("ur-PK", "en-US", "hi-IN", "pa-IN")
               if c not in _order]
    for _lang in _order:
        try:
            return recognizer.recognize_google(audio, language=_lang)
        except Exception:
            # UnknownValueError (samajh nahi aayi) ya RequestError
            # (service/internet masla): agli language try karo.
            continue
    raise ValueError("Awaz samajh nahi aayi, dobara bol kar dekho.")


_ROMAN_URDU_WORDS = {
    "mera", "meri", "mere", "mujhe", "mujy", "mujhay", "kya", "kia",
    "hai", "hain", "kab", "kaise", "kese", "kesay", "karoon", "karu",
    "karo", "karna", "chahiye", "chahye", "gandum", "fasal", "paani",
    "pani", "khad", "beej", "zameen", "khet", "patte", "patton",
    "beemari", "bimari", "kabhi", "kyun", "kyon", "kitna",
    "kitni", "wala", "wali", "mein", "nahi", "nahin", "bhi",
    "aur", "kisan", "mausam", "barish", "sawal", "jawab", "batao",
    "batain", "dijiye", "doon", "dun", "lagao", "lagana", "aaya",
    "aayi", "gaya", "raha", "rahi", "hoon", "tha", "thi", "se",
    "ka", "ki", "ke", "ko", "par", "per", "yeh", "ye", "woh", "wo",
}



# Shahmukhi Punjabi marker words. Strong markers are distinctly Punjabi;
# weak ones (دے, اے) also occur in Urdu, so they only count in pairs.
# Token matching (not substring) avoids false hits inside other words.
_PUNJABI_STRONG_MARKERS = {
    "مینو", "مینوں", "تینو", "تینوں", "اونو", "اوہنوں", "اینو", "اینوں",
    "وچ", "نئیں", "کران", "کراں", "کیویں", "ہن", "ہُن", "کدوں",
    "کتھے", "ساڈا", "ساڈے", "ساڈی", "تہاڈا", "تہاڈے", "تہاڈی",
    "دسو", "دسّو", "ویکھو", "ہوندا", "ہوندی", "کردا", "کردی",
    "چاہیدا", "چاہیدی", "نیں", "اے", "تے", "نال", "توں", "لئی",
    "بھائی", "کھیتی", "فصل",
}
_PUNJABI_WEAK_MARKERS = {"دے", "اے", "تے", "نال", "توں", "لئی"}
# Remove weak/ambiguous words from the strong set.
_PUNJABI_STRONG_MARKERS -= _PUNJABI_WEAK_MARKERS
_PUNJABI_STRONG_MARKERS -= {"بھائی", "کھیتی", "فصل"}


def detect_language(text: str) -> str:
    """Detect question language so the answer comes back in the same one.

    Returns a language name suitable for the Gemini prompt:
    Shahmukhi Punjabi markers -> "Punjabi (Shahmukhi script, ...)",
    other Urdu script -> "Urdu", Devanagari -> "Hindi",
    Gurmukhi -> "Punjabi",
    Latin text with Roman Urdu keywords -> "Roman Urdu ...", else English.
    """
    if not text:
        return "English"
    if re.search(r"[\u0A00-\u0A7F]", text):      # Gurmukhi
        return "Punjabi"
    if re.search(r"[\u0900-\u097F]", text):      # Devanagari
        return "Hindi"
    if re.search(r"[\u0600-\u06FF]", text):      # Urdu / Shahmukhi script
        tokens = re.findall(r"[\u0600-\u06FF]+", text)
        strong = sum(1 for w in tokens if w in _PUNJABI_STRONG_MARKERS)
        weak = sum(1 for w in tokens if w in _PUNJABI_WEAK_MARKERS)
        if strong >= 1 or weak >= 2:
            return ("Punjabi (Shahmukhi script, as spoken in "
                    "Pakistani Punjab)")
        return "Urdu"
    words = re.findall(r"[a-z]+", text.lower())
    hits = sum(1 for w in words if w in _ROMAN_URDU_WORDS)
    if hits >= 2 or (hits == 1 and len(words) <= 4):
        return "Roman Urdu (Urdu written in English letters)"
    return "English"


def _gtts_lang(language: str) -> str:
    """Map a detect_language() name to a gTTS language code."""
    lang = (language or "").lower()
    if "hindi" in lang:
        return "hi"
    if "punjabi" in lang:
        return "pa"
    if "urdu" in lang:
        return "ur"
    return "en"


def clean_tts_text(text: str) -> str:
    """Strip markdown/emojis/bullets so TTS speaks clear words only."""
    if not text:
        return ""
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)   # markdown links
    t = re.sub(r"https?://\S+", "", t)                   # bare URLs
    t = re.sub(r"[*_`#>~|]", "", t)                      # markdown symbols
    t = re.sub(r"(?m)^\s*[-•·]\s+", "", t)               # bullet markers
    t = re.sub(r"(?m)^\s*\d+[.)]\s+", "", t)             # numbered lists
    # Emojis / pictographs / dingbats / variation selectors
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", t)
    t = t.replace("&", " and ")
    t = re.sub(r"\s+", " ", t)
    return t.strip()


# Per-language ElevenLabs premade voices: a different, clear speaker for
# each language so farmers can tell languages apart by voice. Honest note:
# these are English-native premade voices; the multilingual model makes
# them speak Urdu/Punjabi/Hindi, so a slight accent is possible. Override
# any one with ELEVENLABS_VOICE_URDU / _PUNJABI / _HINDI / _ENGLISH /
# _ROMAN_URDU in Streamlit Secrets.
VOICE_BY_LANGUAGE = {
    "Urdu": "pNInz6obpgDQGcFmaJgB",        # Adam - deep, clear male
    "Punjabi": "TxGEqnHWrfWFTfGW9XjX",     # Josh - young, clear male
    "Hindi": "onwK4e9ZLuTAKqWW03F9",       # Daniel - deep, clear male
    "English": "JBFqnCBsd6RMkjVDRZzb",     # George - warm male
    "Roman Urdu": "TX3LPaxmHKxFdv7VOQHJ",  # Liam - energetic, clear male
}

# ISO codes for ElevenLabs language enforcement. Roman Urdu text is Urdu
# written in Latin letters, so it uses the Urdu code.
LANGUAGE_CODE_BY_LANGUAGE = {
    "Urdu": "ur", "Punjabi": "pa", "Hindi": "hi",
    "English": "en", "Roman Urdu": "ur",
}


def _voice_language_key(language: str = None, text: str = "") -> str:
    """Normalise a language name to a VOICE_BY_LANGUAGE key."""
    lang = (language or detect_language(text)).lower()
    if "roman" in lang:
        return "Roman Urdu"
    if "punjabi" in lang:
        return "Punjabi"
    if "hindi" in lang:
        return "Hindi"
    if "urdu" in lang:
        return "Urdu"
    return "English"


def _truncate_sentences(text: str, limit: int) -> str:
    """Cut at the last sentence end within limit, not mid-word."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in ("۔ ", ". ", "? ", "! ", "؟ "):
        pos = cut.rfind(sep)
        if pos > limit // 2:
            return cut[:pos + 1].strip()
    return cut.rsplit(" ", 1)[0].strip()


def elevenlabs_audio(text: str, out_path: str, language: str = None) -> bool:
    """Natural voice via ElevenLabs if key set; False -> use gTTS.

    Voice is chosen per language. Model eleven_v3 is tried first because
    it is the ElevenLabs model that actually supports Urdu and Punjabi
    (eleven_multilingual_v2 covers Hindi/English but NOT Urdu/Punjabi,
    which made those answers unclear) and accepts language_code.
    If v3 is unavailable on the account, falls back to multilingual_v2
    without language_code (unsupported there).
    """
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    text = clean_tts_text(text)
    if not key or not text:
        return False
    lang_key = _voice_language_key(language, text)
    voice = (os.environ.get(
        "ELEVENLABS_VOICE_" + lang_key.upper().replace(" ", "_"), "").strip()
        or VOICE_BY_LANGUAGE[lang_key])
    settings = {"stability": 0.5, "similarity_boost": 0.75,
                "style": 0, "use_speaker_boost": True}
    attempts = [
        {"text": _truncate_sentences(text, 800), "model_id": "eleven_v3",
         "language_code": LANGUAGE_CODE_BY_LANGUAGE[lang_key],
         "voice_settings": settings},
        {"text": _truncate_sentences(text, 800), "model_id": "eleven_multilingual_v2",
         "voice_settings": settings},
    ]
    for payload in attempts:
        try:
            r = requests.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                headers={"xi-api-key": key,
                         "Content-Type": "application/json"},
                json=payload, timeout=25)
            if r.status_code == 200 and len(r.content) > 1000:
                with open(out_path, "wb") as f:
                    f.write(r.content)
                globals()["ELEVENLABS_LAST_VOICE"] = f"{lang_key} ({voice})"
                globals()["ELEVENLABS_LAST_MODEL"] = payload["model_id"]
                return True
            globals()["ELEVENLABS_LAST_ERROR"] = (
                f"{payload['model_id']} HTTP {r.status_code}")
        except Exception as e:
            globals()["ELEVENLABS_LAST_ERROR"] = str(e)
    return False


def speak_text_file(text: str, out_path: str, language: str = None) -> str:
    """Speak any text: ElevenLabs first, gTTS fallback in same language.

    `language` is a detect_language() name; when omitted it is detected
    from the text itself. gTTS code: Urdu/Roman Urdu -> ur, Hindi -> hi,
    Punjabi -> pa, English -> en.
    """
    if elevenlabs_audio(text, out_path, language=language):
        return "elevenlabs"
    spoken = _truncate_sentences(clean_tts_text(text), 500)
    if not spoken:
        return "none"
    try:
        from gtts import gTTS
        lang = _gtts_lang(language or detect_language(text))
        if lang == "pa" and re.search(r"[\u0600-\u06FF]", text):
            # gTTS "pa" expects Gurmukhi script; Shahmukhi text is read
            # clearly with the Urdu voice instead. (ElevenLabs above uses
            # language_code "pa" for Punjabi, which is the primary path.)
            lang = "ur"
        gTTS(text=spoken, lang=lang).save(out_path)
        return "gtts"
    except Exception:
        # Voice fail ho jaye to bhi text jawab screen par hai;
        # caller audio file ki maujoodgi check karke hi chalaye.
        return "none"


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
    slug = MANDI_CITIES.get(
        city, re.sub(r"[^a-z0-9-]", "",
                     str(city or "").strip().lower().replace(" ", "-")))
    url = f"https://www.kisankapakistan.com.pk/prices/{slug}"
    try:
        html = requests.get(url, timeout=20,
                            headers={"User-Agent": "Mozilla/5.0 AgriMindAI"}).text
    except Exception:
        raise ValueError("Mandi rate abhi load nahi ho saka. Internet "
                         "check karo, ya rate khud likh do.")
    text = re.sub(r"<[^>]+>", " ", html)  # strip tags/comments
    text = re.sub(r"\s+", " ", text)
    matches = list(re.finditer(r"Rs\s*([\d,]+)\s*/\s*40\s*KG", text))
    if not matches:
        raise ValueError("Aaj ka rate nahi mila. Thodi dair baad dobara try karo, "
                         "ya Munafa tab mein rate khud likh do.")
    # Prefer a price stated near "wheat/gandum" so another commodity's
    # rate on the same page is not presented as the wheat rate; fall
    # back to the first price (previous behaviour) if none is near.
    # Conservative wheat check: keep the first price (previous,
    # live-verified behaviour) unless it is explicitly labelled as a
    # different commodity and a later price is labelled wheat.
    def _before(i):
        return text[(matches[i - 1].end() if i else 0):matches[i].start()]

    _other = re.search(
        r"onion|potato|tomato|rice|maize|cotton|sugarcane|پیاز|آلو|ٹماٹر|"
        r"چاول|مکئی|کپاس", _before(0), re.IGNORECASE)
    _wheat_first = re.search(r"wheat|gandum|گندم", _before(0),
                             re.IGNORECASE)
    price = matches[0]
    if _other and not _wheat_first:
        price = next(
            (m for i, m in enumerate(matches)
             if i and re.search(r"wheat|gandum|گندم", _before(i),
                                re.IGNORECASE)),
            matches[0])
    _price = int(price.group(1).replace(",", ""))
    if not 1000 <= _price <= 15000:
        raise ValueError("Aaj ka rate nahi mila. Thodi dair baad dobara try karo, "
                         "ya Munafa tab mein rate khud likh do.")
    date_match = re.search(r"Mandi\s*[•·]\s*([0-9]{1,2}\s+\w{3,9}\s+[0-9]{4})", text)
    return {"city": city, "price_per_maund": _price,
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
    record = {"tool": str(tool or ""), "input_text": str(input_text or "")[:1000],
              "result": str(result or "")[:1000], "correct": bool(correct),
              "correct_label": str(correct_label or ""), "city": str(city or ""),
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
    try:
        with open("feedback_log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        return ("⚠️ Feedback abhi save nahi ho saka. Internet check "
                "karke dobara try karo.")
    if fail:
        return (f"⚠️ {fail}. Feedback local file mein save kar liya hai, "
                "lekin Supabase mein NAHI gaya. Secrets (SUPABASE_URL / "
                "SUPABASE_ANON_KEY) check karo.")
    return ("Shukriya! Feedback save ho gaya (abhi local file mein hai; "
            "Supabase connect honay par wahan jaye ga). ✅")


# ---------------- Crop guides (general guidance, verify locally) ----------------
CROP_GUIDES = {
    "Wheat": {
        "season": "Rabi (sow late Oct-Nov in Punjab)",
        "land_prep": "Plough 2-3 times, level the field, make bunds. Apply well-rotted farmyard manure if available.",
        "seed": "50 kg/acre certified seed; treat seed against smut before sowing.",
        "sowing": "Drill in rows 9 inches apart, depth 1.5-2 inches.",
        "first_water": "First irrigation 20-25 days after sowing (crown root stage) with first urea dose.",
        "fertilizer": "DAP 1 bag/acre at sowing; urea about 2 bags/acre in two splits (adjust by soil test).",
        "care": "Check leaves weekly for yellow/brown rust from February; spray only after expert confirmation.",
        "harvest": "Harvest when grain is hard and straw is golden, usually April. Avoid delay if rain is forecast.",
    },
    "Rice": {
        "season": "Kharif (nursery May-Jun, transplant Jun-Jul)",
        "land_prep": "Puddle the field 2-3 times and level carefully so water stands evenly.",
        "seed": "Nursery seed about 8-10 kg/acre (fine varieties); use treated, healthy seed.",
        "sowing": "Transplant 25-30 day seedlings, 2 plants per hill, 9x9 inch spacing.",
        "first_water": "Keep 2-3 inches standing water after transplanting; do not let the field dry in the first month.",
        "fertilizer": "DAP at puddling; urea in 3 splits; potash improves grain quality (soil test based).",
        "care": "Watch for stem borer and bacterial leaf blight; keep bunds strong.",
        "harvest": "Drain water 10-15 days before harvest; harvest when 80% grains are golden.",
    },
    "Maize": {
        "season": "Spring (Feb) and Autumn (Jul-Aug)",
        "land_prep": "Deep plough once, then 2 cultivations; make ridges 2.5 ft apart.",
        "seed": "Hybrid seed 8-10 kg/acre.",
        "sowing": "Sow on ridges, plant to plant 8-9 inches, depth 1.5 inches.",
        "first_water": "First irrigation about 15-20 days after sowing; maize is very sensitive to water stress at flowering.",
        "fertilizer": "DAP 1.5-2 bags/acre at sowing; urea in 2-3 splits up to tasseling.",
        "care": "Check leaf whorl for fall armyworm (holes + frass); confirm before spraying.",
        "harvest": "Harvest when husk dries and grain has a black layer at the base.",
    },
    "Cotton": {
        "season": "Kharif (sow Apr-May)",
        "land_prep": "Deep plough, level, make ridges 2.5 ft apart.",
        "seed": "Bt cotton seed about 6-8 kg/acre (delinted).",
        "sowing": "Sow on ridges, plant to plant 9-12 inches after thinning.",
        "first_water": "First irrigation 30-40 days after sowing, then every 12-15 days as needed.",
        "fertilizer": "DAP 1 bag/acre at sowing; urea in splits at flowering and boll formation.",
        "care": "Scout twice a week for whitefly, jassid and pink bollworm; use IPM, avoid calendar spraying.",
        "harvest": "Pick fully opened bolls in dry weather, in 3-4 pickings; keep seed cotton clean and dry.",
    },
    "Tomato": {
        "season": "Nursery Aug-Sep and Jan-Feb (region dependent)",
        "land_prep": "Raised beds with well-rotted manure; good drainage is essential.",
        "seed": "Nursery seed about 100-150 g/acre for hybrids.",
        "sowing": "Transplant 4-5 week seedlings, row spacing 2.5 ft, plant spacing 1.5 ft; stake plants.",
        "first_water": "Water immediately after transplanting, then keep soil evenly moist, not flooded.",
        "fertilizer": "Balanced NPK with calcium; excess nitrogen causes soft fruit and disease.",
        "care": "Watch for early blight and fruit borer; remove infected leaves; mulch helps.",
        "harvest": "Pick at breaker stage for market, fully red for home use.",
    },
    "Potato": {
        "season": "Autumn (Oct) and Spring (Jan) in Punjab",
        "land_prep": "Fine, loose soil; ridges 2.25 ft apart; add well-rotted manure.",
        "seed": "Certified seed tubers 800-1000 kg/acre, 35-55 mm size.",
        "sowing": "Plant tubers 8-9 inches apart on ridges, cover with soil.",
        "first_water": "First irrigation soon after planting; keep ridges moist, never waterlogged.",
        "fertilizer": "DAP + potash at planting; urea in splits at earthing up.",
        "care": "Earth up at 30-40 days; watch for late blight in foggy weather.",
        "harvest": "Stop irrigation 10 days before digging; cure tubers in shade before storage.",
    },
    "Onion": {
        "season": "Nursery Oct-Nov, transplant Dec-Jan (Punjab)",
        "land_prep": "Fine level beds with manure; onion needs a smooth, weed-free bed.",
        "seed": "Nursery seed about 3-4 kg/acre.",
        "sowing": "Transplant 6-8 week seedlings, 4-6 inches apart in rows.",
        "first_water": "Water immediately after transplanting, then every 7-10 days.",
        "fertilizer": "DAP at bed preparation; urea in small splits; sulphur improves bulb quality.",
        "care": "Keep weed-free; watch for thrips and purple blotch.",
        "harvest": "Harvest when tops fall over; cure bulbs in shade with tops for 7-10 days.",
    },
}

DISEASE_ADVICE = {
    "Healthy": {
        "solution": "No disease signs detected. Keep monitoring weekly, especially in humid weather.",
        "prevention": "Balanced fertilizer, clean seed, and avoid excess irrigation late in the season.",
        "questions": ["How often should I check my crop for disease?",
                      "What fertilizer schedule keeps my crop healthy?",
                      "When should I give the next irrigation?"],
    },
    "Yellow Rust": {
        "solution": "Yellow stripes on leaves suggest yellow (stripe) rust. Confirm with a local agriculture expert, then spray a recommended fungicide (e.g. triazole group) at label dose. Do not delay if stripes are spreading.",
        "prevention": "Grow rust-resistant varieties, avoid excess nitrogen, and scout from February in cool humid weather.",
        "questions": ["Which fungicide is used for yellow rust?",
                      "How fast does yellow rust spread?",
                      "Should I spray the whole field or only patches?"],
    },
    "Brown Rust": {
        "solution": "Brown/orange pustules suggest brown (leaf) rust. Confirm with a local agriculture expert, then spray a recommended fungicide at label dose if pustules are increasing on upper leaves.",
        "prevention": "Resistant varieties, balanced fertilizer, and early scouting in warm humid weather.",
        "questions": ["What is the difference between yellow and brown rust?",
                      "When is spraying worth the cost?",
                      "How do I protect next season's crop?"],
    },
    "Septoria": {
        "solution": "Brown blotches with tiny black dots suggest Septoria leaf blotch. Confirm with a local agriculture expert, then spray a recommended fungicide at label dose, especially if blotches reach the flag leaf. Remove heavily infected leaves where practical.",
        "prevention": "Clean certified seed, crop rotation, avoid dense sowing and excess nitrogen, and scout lower leaves in wet weather.",
        "questions": ["How does Septoria spread in wet weather?",
                      "Which fungicide is used for Septoria?",
                      "Should I remove infected leaves?"],
    },
    "Common Rust": {
        "solution": "Small reddish-brown pustules on both leaf surfaces suggest common rust of maize. Confirm with a local agriculture expert; spraying is usually worthwhile only early and when pustules are spreading on young plants, using a recommended fungicide at label dose.",
        "prevention": "Grow resistant hybrids, sow on time, avoid excess nitrogen, and scout in cool humid weather.",
        "questions": ["When is spraying worth it for common rust?",
                      "Which hybrid resists common rust?",
                      "How fast does common rust spread?"],
    },
    "Gray Leaf Spot": {
        "solution": "Long grey-brown rectangular spots between leaf veins suggest gray leaf spot. Confirm with a local agriculture expert, then spray a recommended fungicide at label dose if spots are reaching upper leaves before grain filling.",
        "prevention": "Rotate crops, bury infected residue, avoid dense sowing, and choose resistant hybrids.",
        "questions": ["How does gray leaf spot spread?",
                      "Which fungicide is used for gray leaf spot?",
                      "Should I remove infected leaves?"],
    },
    "Northern Leaf Blight": {
        "solution": "Long cigar-shaped grey-green lesions suggest northern leaf blight. Confirm with a local agriculture expert, then spray a recommended fungicide at label dose if lesions are spreading to upper leaves around flowering.",
        "prevention": "Resistant hybrids, crop rotation, bury residue, and balanced fertilizer.",
        "questions": ["How does northern leaf blight spread?",
                      "Which fungicide is used for northern leaf blight?",
                      "When should I spray maize for blight?"],
    },
    "Loose Smut": {
        "solution": "Black powdery heads suggest loose smut. Spraying now will not cure infected heads. Confirm with a local agriculture expert, remove and destroy smutted heads before they burst, and do not keep seed from this crop.",
        "prevention": "Use certified seed treated with a recommended systemic seed-treatment fungicide before sowing, and avoid seed from smut-infected fields.",
        "questions": ["Why does spray not cure loose smut?",
                      "Which seed treatment prevents loose smut?",
                      "Can I keep seed from this crop?"],
    },
}


# Urdu / Pakistani Punjabi (Shahmukhi) body translations.
# Missing language/crop/field falls back to the English text above.
CROP_GUIDES_I18N = {
    "ur": {
        "Wheat": {
            "season": "ربیع (پنجاب میں اکتوبر کے آخر سے نومبر تک بوائی)",
            "land_prep": "2-3 بار ہل چلائیں، زمین ہموار کریں اور وٹیں بنائیں۔ دستیاب ہو تو گلی سڑی گوبر کی کھاد ڈالیں۔",
            "seed": "50 کلوگرام فی ایکڑ تصدیق شدہ بیج؛ بوائی سے پہلے بیج کو کانگیاری (سمٹ) سے بچاؤ کی دوا لگائیں۔",
            "sowing": "ڈرل سے 9 انچ فاصلے کی قطاروں میں بوئیں، گہرائی 1.5-2 انچ رکھیں۔",
            "first_water": "پہلا پانی بوائی کے 20-25 دن بعد (تاج جڑ کے مرحلے پر) یوریا کی پہلی خوراک کے ساتھ دیں۔",
            "fertilizer": "بوائی پر ڈی اے پی 1 بوری فی ایکڑ؛ یوریا تقریباً 2 بوریاں فی ایکڑ دو حصوں میں (مٹی ٹیسٹ کے مطابق تبدیلی کریں)۔",
            "care": "فروری سے ہر ہفتے پتوں پر پیلی/بھوری زنگ دیکھیں؛ اسپرے صرف ماہر کی تصدیق کے بعد کریں۔",
            "harvest": "جب دانہ سخت اور بھوسا سنہرا ہو جائے تو کٹائی کریں، عام طور پر اپریل میں۔ بارش کی پیش گوئی ہو تو تاخیر نہ کریں۔",
        },
        "Rice": {
            "season": "خریف (پنیری مئی-جون، منتقلی جون-جولائی)",
            "land_prep": "زمین میں 2-3 بار کدّو (پڈلنگ) کریں اور اچھی طرح ہموار کریں تاکہ پانی برابر کھڑا ہو۔",
            "seed": "پنیری کے لیے تقریباً 8-10 کلوگرام فی ایکڑ بیج (باریک اقسام)؛ دوا لگا صحت مند بیج استعمال کریں۔",
            "sowing": "25-30 دن کی پنیری لگائیں، فی گچھا 2 پودے، فاصلہ 9x9 انچ۔",
            "first_water": "منتقلی کے بعد 2-3 انچ پانی کھڑا رکھیں؛ پہلے مہینے زمین خشک نہ ہونے دیں۔",
            "fertilizer": "کدّو کے وقت ڈی اے پی؛ یوریا 3 حصوں میں؛ پوٹاش دانے کا معیار بہتر کرتی ہے (مٹی ٹیسٹ کے مطابق)۔",
            "care": "تنے کی سنڈی اور پتوں کے جھلساؤ (بیکٹیریل بلائٹ) پر نظر رکھیں؛ وٹیں مضبوط رکھیں۔",
            "harvest": "کٹائی سے 10-15 دن پہلے پانی نکال دیں؛ جب 80 فیصد دانے سنہرے ہو جائیں تو کٹائی کریں۔",
        },
        "Maize": {
            "season": "بہار (فروری) اور خزاں (جولائی-اگست)",
            "land_prep": "ایک گہرا ہل، پھر 2 بار کلٹیویٹر؛ 2.5 فٹ فاصلے پر کھیلیاں بنائیں۔",
            "seed": "ہائبرڈ بیج 8-10 کلوگرام فی ایکڑ۔",
            "sowing": "کھیلیوں پر بوئیں، پودے سے پودا 8-9 انچ، گہرائی 1.5 انچ۔",
            "first_water": "پہلا پانی بوائی کے تقریباً 15-20 دن بعد؛ پھول آنے پر مکئی پانی کی کمی سے بہت متاثر ہوتی ہے۔",
            "fertilizer": "بوائی پر ڈی اے پی 1.5-2 بوریاں فی ایکڑ؛ یوریا 2-3 حصوں میں بھٹے بننے تک۔",
            "care": "پتوں کے گچھے میں فال آرمی ورم (سوراخ اور فضلہ) دیکھیں؛ اسپرے سے پہلے تصدیق کریں۔",
            "harvest": "جب چھلکا خشک ہو جائے اور دانے کی بنیاد پر کالی تہہ بن جائے تو کٹائی کریں۔",
        },
        "Cotton": {
            "season": "خریف (اپریل-مئی بوائی)",
            "land_prep": "گہرا ہل چلائیں، زمین ہموار کریں، 2.5 فٹ فاصلے پر کھیلیاں بنائیں۔",
            "seed": "بی ٹی کپاس کا بیج تقریباً 6-8 کلوگرام فی ایکڑ (روئی اترا ہوا)۔",
            "sowing": "کھیلیوں پر بوئیں؛ چھدرائی کے بعد پودے سے پودا 9-12 انچ رکھیں۔",
            "first_water": "پہلا پانی بوائی کے 30-40 دن بعد، پھر ضرورت کے مطابق ہر 12-15 دن بعد۔",
            "fertilizer": "بوائی پر ڈی اے پی 1 بوری فی ایکڑ؛ یوریا پھول اور ٹینڈے بننے پر حصوں میں دیں۔",
            "care": "ہفتے میں دو بار سفید مکھی، تیلہ اور گلابی سنڈی دیکھیں؛ مربوط انسداد (IPM) اپنائیں، مقررہ شیڈول پر اسپرے نہ کریں۔",
            "harvest": "خشک موسم میں مکمل کھلے ٹینڈے چنیں، 3-4 چنائیوں میں؛ پھٹی صاف اور خشک رکھیں۔",
        },
        "Tomato": {
            "season": "پنیری اگست-ستمبر اور جنوری-فروری (علاقے کے مطابق)",
            "land_prep": "اونچی کیاریاں گلی سڑی کھاد کے ساتھ بنائیں؛ پانی کی نکاسی بہت ضروری ہے۔",
            "seed": "ہائبرڈ کے لیے پنیری کا بیج تقریباً 100-150 گرام فی ایکڑ۔",
            "sowing": "4-5 ہفتے کی پنیری لگائیں، قطار کا فاصلہ 2.5 فٹ، پودے کا فاصلہ 1.5 فٹ؛ پودوں کو سہارا دیں۔",
            "first_water": "منتقلی کے فوراً بعد پانی دیں، پھر مٹی یکساں نم رکھیں، پانی کھڑا نہ کریں۔",
            "fertilizer": "کیلشیم کے ساتھ متوازن این پی کے؛ زیادہ نائٹروجن سے پھل نرم اور بیماری زیادہ ہوتی ہے۔",
            "care": "اگیتے جھلساؤ اور پھل کی سنڈی پر نظر رکھیں؛ متاثرہ پتے اتار دیں؛ ملچنگ مدد دیتی ہے۔",
            "harvest": "منڈی کے لیے ہلکا رنگ بدلنے پر چنیں، گھر کے لیے مکمل سرخ ہونے پر۔",
        },
        "Potato": {
            "season": "خزاں (اکتوبر) اور بہار (جنوری) پنجاب میں",
            "land_prep": "باریک، نرم مٹی؛ 2.25 فٹ فاصلے پر کھیلیاں؛ گلی سڑی کھاد ڈالیں۔",
            "seed": "تصدیق شدہ بیج آلو 800-1000 کلوگرام فی ایکڑ، سائز 35-55 ملی میٹر۔",
            "sowing": "کھیلیوں پر 8-9 انچ فاصلے پر آلو لگائیں اور مٹی سے ڈھانپ دیں۔",
            "first_water": "لگانے کے جلد بعد پہلا پانی؛ کھیلیاں نم رکھیں، پانی کھڑا نہ ہونے دیں۔",
            "fertilizer": "لگانے پر ڈی اے پی اور پوٹاش؛ مٹی چڑھانے پر یوریا حصوں میں دیں۔",
            "care": "30-40 دن پر مٹی چڑھائیں؛ دھند والے موسم میں پچھیتے جھلساؤ پر نظر رکھیں۔",
            "harvest": "کھدائی سے 10 دن پہلے پانی بند کر دیں؛ ذخیرہ کرنے سے پہلے آلو سائے میں خشک کریں۔",
        },
        "Onion": {
            "season": "پنیری اکتوبر-نومبر، منتقلی دسمبر-جنوری (پنجاب)",
            "land_prep": "کھاد کے ساتھ باریک ہموار کیاریاں؛ پیاز کو صاف، جڑی بوٹیوں سے پاک کیاری چاہیے۔",
            "seed": "پنیری کا بیج تقریباً 3-4 کلوگرام فی ایکڑ۔",
            "sowing": "6-8 ہفتے کی پنیری قطاروں میں 4-6 انچ فاصلے پر لگائیں۔",
            "first_water": "منتقلی کے فوراً بعد پانی دیں، پھر ہر 7-10 دن بعد۔",
            "fertilizer": "کیاری بناتے وقت ڈی اے پی؛ یوریا چھوٹے حصوں میں؛ گندھک گٹھے کا معیار بہتر کرتی ہے۔",
            "care": "جڑی بوٹیاں صاف رکھیں؛ تھرپس اور جامنی دھبے کی بیماری پر نظر رکھیں۔",
            "harvest": "جب اوپر کے پتے گر جائیں تو نکالیں؛ گٹھے پتوں سمیت سائے میں 7-10 دن خشک کریں۔",
        },
    },
    "pa_pk": {
        "Wheat": {
            "season": "ربیع (پنجاب وچ اکتوبر دے اخیر توں نومبر تک بجائی)",
            "land_prep": "2-3 واری ہل واہو، زمین پدھری کرو تے وٹاں بناؤ۔ ملے تے گلی سڑی روڑی دی کھاد پاؤ۔",
            "seed": "50 کلو فی ایکڑ پکا (تصدیق شدہ) بیج؛ بجائی توں پہلاں بیج نوں کانگیاری توں بچاؤ دی دوائی لاؤ۔",
            "sowing": "ڈرل نال 9 انچ فاصلے دیاں قطاراں وچ بیجو، ڈونگھائی 1.5-2 انچ رکھو۔",
            "first_water": "پہلا پانی بجائی توں 20-25 دن بعد (تاج جڑ والے مرحلے تے) یوریا دی پہلی خوراک نال دیو۔",
            "fertilizer": "بجائی تے ڈی اے پی 1 بوری فی ایکڑ؛ یوریا لگ بھگ 2 بوریاں فی ایکڑ دو حصیاں وچ (مٹی ٹیسٹ مطابق بدلو)۔",
            "care": "فروری توں ہر ہفتے پتیاں تے پیلی/بھوری زنگ ویکھو؛ سپرے صرف ماہر دی تصدیق بعد کرو۔",
            "harvest": "جدوں دانہ سخت تے بھوسا سنہرا ہو جاوے تے وڈھائی کرو، عام طور تے اپریل وچ۔ مینہ دی پیش گوئی ہووے تے دیر نہ کرو۔",
        },
        "Rice": {
            "season": "خریف (پنیری مئی-جون، منتقلی جون-جولائی)",
            "land_prep": "زمین وچ 2-3 واری کدو کرو تے چنگی طرح پدھری کرو تاں جو پانی برابر کھڑا ہووے۔",
            "seed": "پنیری لئی لگ بھگ 8-10 کلو فی ایکڑ بیج (باریک قسماں)؛ دوائی لگا صحت مند بیج ورتو۔",
            "sowing": "25-30 دن دی پنیری لاؤ، فی گچھا 2 بوٹے، فاصلہ 9x9 انچ۔",
            "first_water": "منتقلی بعد 2-3 انچ پانی کھڑا رکھو؛ پہلے مہینے زمین سکّن نہ دیو۔",
            "fertilizer": "کدو ویلے ڈی اے پی؛ یوریا 3 حصیاں وچ؛ پوٹاش دانے دا معیار ودھیا کردی اے (مٹی ٹیسٹ مطابق)۔",
            "care": "تنے دی سنڈی تے پتیاں دے جھلساؤ تے نظر رکھو؛ وٹاں مضبوط رکھو۔",
            "harvest": "وڈھائی توں 10-15 دن پہلاں پانی کڈھ دیو؛ جدوں 80 فیصد دانے سنہرے ہو جان تے وڈھائی کرو۔",
        },
        "Maize": {
            "season": "بہار (فروری) تے خزاں (جولائی-اگست)",
            "land_prep": "اک ڈونگھا ہل، فیر 2 واری کلٹیویٹر؛ 2.5 فٹ فاصلے تے کھیلیاں بناؤ۔",
            "seed": "ہائبرڈ بیج 8-10 کلو فی ایکڑ۔",
            "sowing": "کھیلیاں تے بیجو، بوٹے توں بوٹا 8-9 انچ، ڈونگھائی 1.5 انچ۔",
            "first_water": "پہلا پانی بجائی توں لگ بھگ 15-20 دن بعد؛ پھل آن ویلے مکئی پانی دی کمی نال بہت متاثر ہوندی اے۔",
            "fertilizer": "بجائی تے ڈی اے پی 1.5-2 بوریاں فی ایکڑ؛ یوریا 2-3 حصیاں وچ چھلی بنن تک۔",
            "care": "پتیاں دے گچھے وچ فال آرمی ورم (سوراخ تے فضلہ) ویکھو؛ سپرے توں پہلاں تصدیق کرو۔",
            "harvest": "جدوں چھلکا سک جاوے تے دانے دی بنیاد تے کالی تہہ بن جاوے تے وڈھائی کرو۔",
        },
        "Cotton": {
            "season": "خریف (اپریل-مئی بجائی)",
            "land_prep": "ڈونگھا ہل واہو، زمین پدھری کرو، 2.5 فٹ فاصلے تے کھیلیاں بناؤ۔",
            "seed": "بی ٹی کپاہ دا بیج لگ بھگ 6-8 کلو فی ایکڑ (روں لہی ہوئی)۔",
            "sowing": "کھیلیاں تے بیجو؛ چھدرائی بعد بوٹے توں بوٹا 9-12 انچ رکھو۔",
            "first_water": "پہلا پانی بجائی توں 30-40 دن بعد، فیر لوڑ مطابق ہر 12-15 دن بعد۔",
            "fertilizer": "بجائی تے ڈی اے پی 1 بوری فی ایکڑ؛ یوریا پھل تے ٹینڈے بنن ویلے حصیاں وچ دیو۔",
            "care": "ہفتے وچ دو واری چٹی مکھی، تیلہ تے گلابی سنڈی ویکھو؛ مربوط انسداد (IPM) اپناؤ، مقررہ شیڈول تے سپرے نہ کرو۔",
            "harvest": "سکے موسم وچ پورے کھلے ٹینڈے چنو، 3-4 چنائیاں وچ؛ پھٹی صاف تے سکی رکھو۔",
        },
        "Tomato": {
            "season": "پنیری اگست-ستمبر تے جنوری-فروری (علاقے مطابق)",
            "land_prep": "اچیاں کیاریاں گلی سڑی کھاد نال بناؤ؛ پانی دی نکاسی بہت ضروری اے۔",
            "seed": "ہائبرڈ لئی پنیری دا بیج لگ بھگ 100-150 گرام فی ایکڑ۔",
            "sowing": "4-5 ہفتے دی پنیری لاؤ، قطار دا فاصلہ 2.5 فٹ، بوٹے دا فاصلہ 1.5 فٹ؛ بوٹیاں نوں سہارا دیو۔",
            "first_water": "منتقلی دے فوراً بعد پانی دیو، فیر مٹی اکو جئی نم رکھو، پانی کھڑا نہ کرو۔",
            "fertilizer": "کیلشیم نال متوازن این پی کے؛ ودھ نائٹروجن نال پھل نرم تے بیماری ودھ ہوندی اے۔",
            "care": "اگیتے جھلساؤ تے پھل دی سنڈی تے نظر رکھو؛ متاثرہ پتے لاہ دیو؛ ملچنگ مدد دیندی اے۔",
            "harvest": "منڈی لئی ہلکا رنگ بدلن تے چنو، گھر لئی پورا لال ہون تے۔",
        },
        "Potato": {
            "season": "خزاں (اکتوبر) تے بہار (جنوری) پنجاب وچ",
            "land_prep": "باریک، نرم مٹی؛ 2.25 فٹ فاصلے تے کھیلیاں؛ گلی سڑی کھاد پاؤ۔",
            "seed": "پکے بیج آلو 800-1000 کلو فی ایکڑ، سائز 35-55 ملی میٹر۔",
            "sowing": "کھیلیاں تے 8-9 انچ فاصلے تے آلو لاؤ تے مٹی نال ڈھک دیو۔",
            "first_water": "لاؤن توں چھیتی بعد پہلا پانی؛ کھیلیاں نم رکھو، پانی کھڑا نہ ہون دیو۔",
            "fertilizer": "لاؤن تے ڈی اے پی تے پوٹاش؛ مٹی چاڑھن ویلے یوریا حصیاں وچ دیو۔",
            "care": "30-40 دن تے مٹی چاڑھو؛ دھند والے موسم وچ پچھیّتے جھلساؤ تے نظر رکھو۔",
            "harvest": "کھدائی توں 10 دن پہلاں پانی بند کر دیو؛ رکھن توں پہلاں آلو چھاں وچ سکاؤ۔",
        },
        "Onion": {
            "season": "پنیری اکتوبر-نومبر، منتقلی دسمبر-جنوری (پنجاب)",
            "land_prep": "کھاد نال باریک پدھریاں کیاریاں؛ پیاز نوں صاف، جڑی بوٹیاں توں پاک کیاری چاہیدی اے۔",
            "seed": "پنیری دا بیج لگ بھگ 3-4 کلو فی ایکڑ۔",
            "sowing": "6-8 ہفتے دی پنیری قطاراں وچ 4-6 انچ فاصلے تے لاؤ۔",
            "first_water": "منتقلی دے فوراً بعد پانی دیو، فیر ہر 7-10 دن بعد۔",
            "fertilizer": "کیاری بناؤن ویلے ڈی اے پی؛ یوریا نکیاں حصیاں وچ؛ گندھک گٹھے دا معیار ودھیا کردی اے۔",
            "care": "جڑی بوٹیاں صاف رکھو؛ تھرپس تے جامنی دھبے دی بیماری تے نظر رکھو۔",
            "harvest": "جدوں اتلے پتے ڈگ پین تے کڈھو؛ گٹھے پتیاں سمیت چھاں وچ 7-10 دن سکاؤ۔",
        },
    },
}

DISEASE_ADVICE_I18N = {
    "ur": {
        "Healthy": {
            "solution": "بیماری کی کوئی علامت نہیں ملی۔ ہر ہفتے نگرانی جاری رکھیں، خاص طور پر مرطوب موسم میں۔",
            "prevention": "متوازن کھاد، صاف بیج، اور موسم کے آخر میں زیادہ پانی سے پرہیز کریں۔",
            "questions": ["مجھے کتنی بار فصل پر زنگ دیکھنا چاہیے؟",
                          "کون سا کھاد شیڈول گندم کو صحت مند رکھتا ہے؟",
                          "اگلا پانی کب دوں؟"],
        },
        "Yellow Rust": {
            "solution": "پتوں پر پیلی دھاریاں پیلی زنگ (یلو رسٹ) کی نشانی ہو سکتی ہیں۔ مقامی زرعی ماہر سے تصدیق کریں، پھر تجویز کردہ پھپھوند کش دوا (مثلاً ٹرائازول گروپ) لیبل کی خوراک کے مطابق اسپرے کریں۔ دھاریاں پھیل رہی ہوں تو تاخیر نہ کریں۔",
            "prevention": "زنگ کے خلاف مزاحم اقسام لگائیں، زیادہ نائٹروجن سے بچیں، اور ٹھنڈے مرطوب موسم میں فروری سے نگرانی کریں۔",
            "questions": ["پیلی زنگ کے لیے کون سی پھپھوند کش دوا استعمال ہوتی ہے؟",
                          "پیلی زنگ کتنی تیزی سے پھیلتی ہے؟",
                          "پورے کھیت پر اسپرے کروں یا صرف متاثرہ حصوں پر؟"],
        },
        "Brown Rust": {
            "solution": "بھورے/نارنجی دانے بھوری زنگ (براؤن رسٹ) کی نشانی ہو سکتے ہیں۔ مقامی زرعی ماہر سے تصدیق کریں، پھر اگر اوپر والے پتوں پر دانے بڑھ رہے ہوں تو تجویز کردہ پھپھوند کش دوا لیبل کی خوراک کے مطابق اسپرے کریں۔",
            "prevention": "مزاحم اقسام، متوازن کھاد، اور گرم مرطوب موسم میں جلد نگرانی کریں۔",
            "questions": ["پیلی اور بھوری زنگ میں کیا فرق ہے؟",
                          "اسپرے کب خرچ کے قابل ہوتا ہے؟",
                          "اگلے موسم کی فصل کی حفاظت کیسے کروں؟"],
        },
        "Septoria": {
            "solution": "بھورے دھبے جن پر چھوٹے کالے نقطے ہوں، سیپٹوریا پتہ دھبہ بیماری کی نشانی ہو سکتے ہیں۔ مقامی زرعی ماہر سے تصدیق کریں، پھر تجویز کردہ پھپھوند کش دوا لیبل کی خوراک کے مطابق اسپرے کریں، خاص طور پر اگر دھبے اوپر والے (فلیگ) پتے تک پہنچ جائیں۔ جہاں ممکن ہو شدید متاثرہ پتے اتار دیں۔",
            "prevention": "صاف تصدیق شدہ بیج، فصل کی تبدیلی، گھنی بوائی اور زیادہ نائٹروجن سے پرہیز، اور بارش والے موسم میں نیچے کے پتوں کی نگرانی کریں۔",
            "questions": ["سیپٹوریا بارش والے موسم میں کیسے پھیلتی ہے؟",
                          "سیپٹوریا کے لیے کون سی پھپھوند کش دوا استعمال ہوتی ہے؟",
                          "کیا متاثرہ پتے اتار دوں؟"],
        },
        "Common Rust": {
            "solution": "پتوں کی دونوں سطحوں پر چھوٹے سرخی مائل بھورے دانے مکئی کی عام زنگ (کامن رسٹ) کی نشانی ہو سکتے ہیں۔ مقامی زرعی ماہر سے تصدیق کریں؛ اسپرے عام طور پر صرف شروع میں اور چھوٹے پودوں پر دانے پھیل رہے ہوں تو فائدہ مند ہوتا ہے، تجویز کردہ پھپھوند کش دوا لیبل کی خوراک کے مطابق استعمال کریں۔",
            "prevention": "مزاحم ہائبرڈ لگائیں، وقت پر بوائی کریں، زیادہ نائٹروجن سے بچیں، اور ٹھنڈے مرطوب موسم میں نگرانی کریں۔",
            "questions": ["عام زنگ کے لیے اسپرے کب فائدہ مند ہوتا ہے؟",
                          "کون سا ہائبرڈ عام زنگ کے خلاف مزاحم ہے؟",
                          "عام زنگ کتنی تیزی سے پھیلتی ہے؟"],
        },
        "Gray Leaf Spot": {
            "solution": "پتوں کی رگوں کے درمیان لمبے سرمئی بھورے مستطیل دھبے گرے لیف سپاٹ کی نشانی ہو سکتے ہیں۔ مقامی زرعی ماہر سے تصدیق کریں، پھر اگر دھبے دانہ بھرنے سے پہلے اوپر والے پتوں تک پہنچ رہے ہوں تو تجویز کردہ پھپھوند کش دوا لیبل کی خوراک کے مطابق اسپرے کریں۔",
            "prevention": "فصل کی تبدیلی کریں، متاثرہ باقیات دبائیں، گھنی بوائی سے بچیں، اور مزاحم ہائبرڈ منتخب کریں۔",
            "questions": ["گرے لیف سپاٹ کیسے پھیلتا ہے؟",
                          "گرے لیف سپاٹ کے لیے کون سی پھپھوند کش دوا استعمال ہوتی ہے؟",
                          "کیا متاثرہ پتے اتار دوں؟"],
        },
        "Northern Leaf Blight": {
            "solution": "لمبے سگار نما سرمئی سبز دھبے ناردرن لیف بلائٹ کی نشانی ہو سکتے ہیں۔ مقامی زرعی ماہر سے تصدیق کریں، پھر اگر پھول آنے کے آس پاس دھبے اوپر والے پتوں تک پھیل رہے ہوں تو تجویز کردہ پھپھوند کش دوا لیبل کی خوراک کے مطابق اسپرے کریں۔",
            "prevention": "مزاحم ہائبرڈ، فصل کی تبدیلی، باقیات دبانا، اور متوازن کھاد استعمال کریں۔",
            "questions": ["ناردرن لیف بلائٹ کیسے پھیلتا ہے؟",
                          "ناردرن لیف بلائٹ کے لیے کون سی پھپھوند کش دوا استعمال ہوتی ہے؟",
                          "مکئی پر بلائٹ کے لیے اسپرے کب کروں؟"],
        },
        "Loose Smut": {
            "solution": "کالے سفوف والے سٹے کانگیاری (لوز سمٹ) کی نشانی ہو سکتے ہیں۔ اب اسپرے سے متاثرہ سٹے ٹھیک نہیں ہوں گے۔ مقامی زرعی ماہر سے تصدیق کریں، کالے سٹے پھٹنے سے پہلے کاٹ کر تلف کریں، اور اس فصل کا بیج نہ رکھیں۔",
            "prevention": "تصدیق شدہ بیج استعمال کریں اور بوائی سے پہلے تجویز کردہ نظامی (سسٹمک) بیج علاج والی پھپھوند کش دوا لگائیں؛ کانگیاری والی فصل کا بیج نہ لیں۔",
            "questions": ["اسپرے سے کانگیاری کیوں ٹھیک نہیں ہوتی؟",
                          "کانگیاری سے بچاؤ کے لیے کون سا بیج علاج ہے؟",
                          "کیا اس فصل کا بیج رکھ سکتا ہوں؟"],
        },
    },
    "pa_pk": {
        "Healthy": {
            "solution": "بیماری دی کوئی نشانی نہیں لبھی۔ ہر ہفتے نگرانی جاری رکھو، خاص کر نم موسم وچ۔",
            "prevention": "متوازن کھاد، صاف بیج، تے موسم دے اخیر وچ ودھ پانی توں پرہیز کرو۔",
            "questions": ["مینوں کنی واری فصل تے زنگ ویکھنا چاہیدا اے؟",
                          "کیہڑا کھاد شیڈول کنک نوں صحت مند رکھدا اے؟",
                          "اگلا پانی کدوں دیواں؟"],
        },
        "Yellow Rust": {
            "solution": "پتیاں تے پیلیاں دھاریاں پیلی زنگ (یلو رسٹ) دی نشانی ہو سکدیاں نیں۔ مقامی کھیتی ماہر توں تصدیق کرو، فیر تجویز کیتی پھپھوند کش دوائی (مثلاً ٹرائازول گروپ) لیبل دی خوراک مطابق سپرے کرو۔ دھاریاں پھیل رہیاں ہون تے دیر نہ کرو۔",
            "prevention": "زنگ دے خلاف مزاحم قسماں لاؤ، ودھ نائٹروجن توں بچو، تے ٹھنڈے نم موسم وچ فروری توں نگرانی کرو۔",
            "questions": ["پیلی زنگ لئی کیہڑی پھپھوند کش دوائی ورتی جاندی اے؟",
                          "پیلی زنگ کنی تیزی نال پھیلدی اے؟",
                          "پورے کھیت تے سپرے کراں یا صرف متاثرہ حصیاں تے؟"],
        },
        "Brown Rust": {
            "solution": "بھورے/نارنجی دانے بھوری زنگ (براؤن رسٹ) دی نشانی ہو سکدے نیں۔ مقامی کھیتی ماہر توں تصدیق کرو، فیر جے اتلے پتیاں تے دانے ودھ رہے ہون تے تجویز کیتی پھپھوند کش دوائی لیبل دی خوراک مطابق سپرے کرو۔",
            "prevention": "مزاحم قسماں، متوازن کھاد، تے گرم نم موسم وچ چھیتی نگرانی کرو۔",
            "questions": ["پیلی تے بھوری زنگ وچ کی فرق اے؟",
                          "سپرے کدوں خرچ دے قابل ہوندا اے؟",
                          "اگلے موسم دی فصل دی حفاظت کویں کراں؟"],
        },
        "Septoria": {
            "solution": "بھورے دھبے جناں تے نکیاں کالیاں نقطیاں ہون، سیپٹوریا پتا دھبہ بیماری دی نشانی ہو سکدے نیں۔ مقامی کھیتی ماہر توں تصدیق کرو، فیر تجویز کیتی پھپھوند کش دوائی لیبل دی خوراک مطابق سپرے کرو، خاص کر جے دھبے اتلے (فلیگ) پتے تک اپڑ جان۔ جتھے ہو سکے ودھ متاثرہ پتے لاہ دیو۔",
            "prevention": "صاف پکا (تصدیق شدہ) بیج، فصل دی تبدیلی، سنگھنی بجائی تے ودھ نائٹروجن توں پرہیز، تے مینہ والے موسم وچ ہیٹھلے پتیاں دی نگرانی کرو۔",
            "questions": ["سیپٹوریا مینہ والے موسم وچ کویں پھیلدی اے؟",
                          "سیپٹوریا لئی کیہڑی پھپھوند کش دوائی ورتی جاندی اے؟",
                          "کی متاثرہ پتے لاہ دیواں؟"],
        },
        "Common Rust": {
            "solution": "پتیاں دیاں دوواں سطحاں تے نکیاں سرخی مائل بھوریاں دانے مکئی دی عام زنگ (کامن رسٹ) دی نشانی ہو سکدے نیں۔ مقامی کھیتی ماہر توں تصدیق کرو؛ سپرے عام طور تے صرف شروع وچ تے نکے بوٹیاں تے دانے پھیل رہے ہون تے فائدہ مند ہوندا اے، تجویز کیتی پھپھوند کش دوائی لیبل دی خوراک مطابق ورتو۔",
            "prevention": "مزاحم ہائبرڈ لاؤ، ویلے سر بجائی کرو، ودھ نائٹروجن توں بچو، تے ٹھنڈے نم موسم وچ نگرانی کرو۔",
            "questions": ["عام زنگ لئی سپرے کدوں فائدہ مند ہوندا اے؟",
                          "کیہڑا ہائبرڈ عام زنگ دے خلاف مزاحم اے؟",
                          "عام زنگ کنی تیزی نال پھیلدی اے؟"],
        },
        "Gray Leaf Spot": {
            "solution": "پتیاں دیاں رگاں دے وچکار لمبے سرمئی بھورے مستطیل دھبے گرے لیف سپاٹ دی نشانی ہو سکدے نیں۔ مقامی کھیتی ماہر توں تصدیق کرو، فیر جے دھبے دانہ بھرن توں پہلاں اتلے پتیاں تک اپڑ رہے ہون تے تجویز کیتی پھپھوند کش دوائی لیبل دی خوراک مطابق سپرے کرو۔",
            "prevention": "فصل دی تبدیلی کرو، متاثرہ باقیات دباؤ، سنگھنی بجائی توں بچو، تے مزاحم ہائبرڈ چنو۔",
            "questions": ["گرے لیف سپاٹ کویں پھیلدا اے؟",
                          "گرے لیف سپاٹ لئی کیہڑی پھپھوند کش دوائی ورتی جاندی اے؟",
                          "کی متاثرہ پتے لاہ دیواں؟"],
        },
        "Northern Leaf Blight": {
            "solution": "لمبے سگار ورگے سرمئی سبز دھبے ناردرن لیف بلائٹ دی نشانی ہو سکدے نیں۔ مقامی کھیتی ماہر توں تصدیق کرو، فیر جے پھل آن دے نیڑے دھبے اتلے پتیاں تک پھیل رہے ہون تے تجویز کیتی پھپھوند کش دوائی لیبل دی خوراک مطابق سپرے کرو۔",
            "prevention": "مزاحم ہائبرڈ، فصل دی تبدیلی، باقیات دبانا، تے متوازن کھاد ورتو۔",
            "questions": ["ناردرن لیف بلائٹ کویں پھیلدا اے؟",
                          "ناردرن لیف بلائٹ لئی کیہڑی پھپھوند کش دوائی ورتی جاندی اے؟",
                          "مکئی تے بلائٹ لئی سپرے کدوں کراں؟"],
        },
        "Loose Smut": {
            "solution": "کالے سفوف والے سٹے کانگیاری (لوز سمٹ) دی نشانی ہو سکدے نیں۔ ہن سپرے نال متاثرہ سٹے ٹھیک نہیں ہون گے۔ مقامی کھیتی ماہر توں تصدیق کرو، کالے سٹے پھٹن توں پہلاں وڈھ کے تلف کرو، تے ایس فصل دا بیج نہ رکھو۔",
            "prevention": "پکا (تصدیق شدہ) بیج ورتو تے بجائی توں پہلاں تجویز کیتی نظامی (سسٹمک) بیج علاج والی پھپھوند کش دوائی لاؤ؛ کانگیاری والی فصل دا بیج نہ لوو۔",
            "questions": ["سپرے نال کانگیاری کیوں ٹھیک نہیں ہوندی؟",
                          "کانگیاری توں بچاؤ لئی کیہڑا بیج علاج اے؟",
                          "کی ایس فصل دا بیج رکھ سکدا آں؟"],
        },
    },
}


def _i18n_code(lang):
    code = str(lang or "en").strip().lower().replace("-", "_")
    return {"urdu": "ur", "punjabi_pakistan": "pa_pk",
            "punjabi (pakistan)": "pa_pk", "pa_pk": "pa_pk"}.get(code, code)


def crop_guide(crop, lang="en"):
    """Crop guide in selected language, English fallback per field."""
    guide = dict(CROP_GUIDES.get(crop, {}))
    guide.update(CROP_GUIDES_I18N.get(_i18n_code(lang), {}).get(crop, {}))
    return guide


def disease_advice(label, lang="en"):
    """Disease advice in selected language, English fallback per field."""
    advice = dict(DISEASE_ADVICE.get(label, DISEASE_ADVICE["Healthy"]))
    advice.update(DISEASE_ADVICE_I18N.get(_i18n_code(lang), {}).get(label, {}))
    return advice


def save_alert(email: str, city: str, harvest_date: str, crop: str = "Wheat") -> str:
    """Register a harvest weather alert in Supabase (insert-only)."""
    import os
    url = os.environ.get("SUPABASE_URL", "https://ngynvdkfppdactbeojox.supabase.co").rstrip("/")
    key = os.environ.get("SUPABASE_ANON_KEY", "sb_publishable_dDWK5vDPU-n3mQELS0psrw_0BUbovqq")
    headers = {"apikey": key, "Content-Type": "application/json",
               "Prefer": "return=minimal"}
    if not key.startswith("sb_publishable_"):
        headers["Authorization"] = f"Bearer {key}"
    email = str(email or "").strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return "⚠️ Please enter a valid email address."
    record = {"email": email, "city": str(city or "").strip(),
              "crop": crop, "harvest_date": harvest_date}
    try:
        r = requests.post(f"{url}/rest/v1/alerts", json=record,
                          headers=headers, timeout=15)
        if r.status_code in (200, 201, 204):
            return "✅ Alert registered. We will email you if bad weather threatens your harvest."
        return (f"⚠️ Could not register (error {r.status_code}). "
                "The alerts table may not be set up yet.")
    except Exception:
        return ("⚠️ Could not register. Check your internet and "
                "try again.")


def harvest_risk(city: str, harvest_date) -> dict:
    """Decide harvest weather risk from the 3-day forecast."""
    from datetime import date as _date
    w = get_weather(city)
    days_left = (harvest_date - _date.today()).days
    rain_chance = max((d[3] for d in (w.get("days") or [])[:2]), default=0)
    near = 0 <= days_left <= 15
    if days_left < 0:
        level, msg = "low", ("That harvest date has already passed. "
                             "Enter the coming harvest date to check risk.")
    elif near and rain_chance >= 60:
        level, msg = "high", (f"⚠️ Rain chance {rain_chance}% in the next 2 days and harvest is "
                              f"{days_left} days away. Consider harvesting early if the crop is ripe.")
    elif near and rain_chance >= 30:
        level, msg = "medium", (f"Rain chance {rain_chance}% in the next 2 days. Keep an eye on the "
                                "forecast and be ready to harvest.")
    else:
        level, msg = "low", "No major harvest weather risk in the next 2 days."
    return {"level": level, "message": msg, "weather": w,
            "days_left": days_left, "rain_chance": rain_chance}


# ---------------- Gemini AI (optional, key from environment) ----------------
import base64 as _b64

# Verified on the user's key (2026-12-19): gemini-3.8-flash-lite and
# gemini-2.5-flash-lite returned HTTP 404 (model not found), while
# gemini-3.8-flash and gemini-flash-latest exist but can hit
# free-tier quota (HTTP 429).
# Keep the working models first, then older widely-available fallbacks
# so a quota-exhausted model does not end the chain.
GEMINI_CHAT_MODELS = ["gemini-3.8-flash", "gemini-flash-latest",
                      "gemini-2.0-flash", "gemini-2.0-flash-lite",
                      "gemini-1.5-flash"]
GEMINI_VISION_MODELS = ["gemini-3.8-flash", "gemini-flash-latest",
                        "gemini-2.0-flash", "gemini-1.5-flash"]
GEMINI_MODELS = GEMINI_CHAT_MODELS


def _gemini_call(parts, system="", models=None):
    """Call Gemini; return text or None. Key from environment only."""
    import time as _time
    key = os.environ.get("GEMINI_API_KEY", "").strip().strip('"').strip("'")
    if not key:
        globals()["GEMINI_LAST_ERROR"] = "API key not found in app secrets"
        return None
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"maxOutputTokens": 600,
                                 "temperature": 0.4}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    import time as _clock
    _deadline = _clock.monotonic() + 75
    _errors = []
    for model in (models or GEMINI_CHAT_MODELS):
        if _clock.monotonic() > _deadline:
            _errors.append("time budget exceeded")
            break
        for _try in range(2):
            try:
                r = requests.post(
                    "https://generativelanguage.googleapis.com/v1beta/"
                    f"models/{model}:generateContent",
                    headers={"x-goog-api-key": key,
                             "Content-Type": "application/json"},
                    json=body, timeout=30)
                if r.status_code == 200:
                    _cands = (r.json() or {}).get("candidates") or []
                    _parts = ((_cands[0].get("content") or {}).get("parts")
                              or []) if _cands else []
                    _text = "".join(p.get("text", "") for p in _parts
                                    if isinstance(p, dict)).strip()
                    if _text:
                        globals()["GEMINI_LAST_ERROR"] = ""
                        return _text
                    _errors.append(f"{model}: empty reply")
                    break
                # 429 = quota khatam: isi model par dobara try karne se
                # sirf waqt zaya hota hai (demo hang), seedha agla model.
                if r.status_code in (500, 503) and _try < 1:
                    _time.sleep(2)
                    continue
                _errors.append(f"{model}: HTTP {r.status_code}")
                break
            except Exception as e:
                _errors.append(f"{model}: {e}")
                break
    globals()["GEMINI_LAST_ERROR"] = " | ".join(_errors)
    return None


_GEMINI_ANSWER_CACHE = {}


def gemini_answer(question, language="English"):
    """Real AI farming answer via Gemini; None if unavailable.

    Successful answers are cached in memory for the session so repeated
    questions do not spend free-tier quota again."""
    if not str(question or "").strip():
        return None
    _cache_key = (" ".join(str(question).lower().split()), language)
    # Time-sensitive answers (weather/price/today) must never be served
    # stale from cache; the cache is also capped so the shared process
    # does not grow without bound across sessions.
    _time_sensitive = bool(re.search(
        r"\b(weather|mausam|barish|rain|price|qeemat|rate|mandi|today|"
        r"aaj|kal|tomorrow)\b|موسم|بارش|قیمت|منڈی|آج|کل",
        str(question).lower()))
    if not _time_sensitive and _cache_key in _GEMINI_ANSWER_CACHE:
        return _GEMINI_ANSWER_CACHE[_cache_key]
    _script_note = (" Reply ONLY in Punjabi written in Shahmukhi script "
                    "(Urdu-like letters), not in Urdu, Roman Urdu or "
                    "Gurmukhi." if "Shahmukhi" in language else
                    f" Reply ONLY in {language}.")
    system = ("You are Kisan Dost, a friendly agriculture assistant in the "
              "AgriMind AI app. Answer farming questions simply and "
              f"practically in {language}." + _script_note +
              " Give clear steps, safe advice, "
              "and tell the farmer to confirm chemical doses with a local "
              "agriculture expert and the product label. Keep it under "
              "180 words unless asked for detail.")
    _answer = _gemini_call([{"text": question}], system, GEMINI_CHAT_MODELS)
    if _answer and not _time_sensitive:
        if len(_GEMINI_ANSWER_CACHE) >= 200:
            _GEMINI_ANSWER_CACHE.clear()
        _GEMINI_ANSWER_CACHE[_cache_key] = _answer
    return _answer


def gemini_leaf_advice(image_bytes, mime="image/jpeg", language="English"):
    """Gemini vision look at a leaf photo; None if unavailable.
    This is an AI opinion, not a lab diagnosis."""
    if not image_bytes:
        return None
    prompt = ("Look at this crop leaf photo. Say: 1) what crop it looks "
              "like, 2) whether it looks healthy or diseased, and the most "
              "likely disease if any, 3) visible symptoms, 4) simple "
              "treatment steps, 5) prevention. Be honest about uncertainty "
              "and tell the farmer to confirm with an agriculture expert "
              "before spraying. Keep it under 200 words. "
              f"Reply ONLY in {language}.")
    parts = [{"text": prompt},
             {"inline_data": {"mime_type": mime,
                              "data": _b64.b64encode(image_bytes).decode()}}]
    return _gemini_call(parts, models=GEMINI_VISION_MODELS)

# --- Trained disease models (MobileNetV2): wheat 5 classes, maize 4 ---
# No accuracy figure is claimed in the UI. (Wheat 3-class validation was
# 91.7% and maize 93.3%; a fine-tuned wheat file scoring 93.6% in
# validation has NOT been uploaded, so that number must not be shown.)
MODEL_LABELS = ["Brown Rust", "Healthy", "Loose Smut", "Septoria", "Yellow Rust"]
MAIZE_LABELS = ["Common Rust", "Gray Leaf Spot", "Healthy",
                "Northern Leaf Blight"]
MODELS = {
    "Wheat": ("agrimind_wheat_model.keras", MODEL_LABELS),
    "Maize": ("agrimind_maize_model.keras", MAIZE_LABELS),
}
_models = {}
_models_failed = set()
import threading as _threading
_model_lock = _threading.Lock()

def model_predict(image, crop="Wheat"):
    """Predict with the trained model for crop. Dict or None if unavailable.

    Model file is resolved next to this file (not the process cwd), and
    a failed load is remembered so every photo does not retry a slow
    TensorFlow load during a demo.
    """
    if crop not in MODELS:
        crop = "Wheat"
    try:
        import numpy as np
        path, labels = MODELS[crop]
        if crop in _models_failed:
            return None
        if crop not in _models:
            with _model_lock:  # sessions share this process; load once
                if crop not in _models and crop not in _models_failed:
                    full = os.path.join(
                        os.path.dirname(os.path.abspath(__file__)), path)
                    if not os.path.exists(full):
                        _models_failed.add(crop)
                        return None
                    import tensorflow as tf
                    _models[crop] = tf.keras.models.load_model(full)
        if crop not in _models:
            return None
        img = image.convert("RGB").resize((224, 224))
        arr = np.expand_dims(np.array(img, dtype="float32"), 0)
        probs = _models[crop].predict(arr, verbose=0)[0]
        if len(probs) != len(labels):
            # Model file and label list disagree (e.g. a 3-class file
            # with 5 labels would call Yellow Rust "Loose Smut").
            # Refuse to guess: caller falls back to colour analysis.
            globals()["MODEL_LAST_ERROR"] = (
                f"{crop}: model outputs {len(probs)}, "
                f"labels {len(labels)}")
            return None
        i = int(probs.argmax())
        return {"label": labels[i],
                "confidence": round(float(probs[i]) * 100),
                "probs": {labels[j]: round(float(probs[j]) * 100)
                          for j in range(len(labels))}}
    except Exception:
        if crop not in _models:
            _models_failed.add(crop)
        return None
