# AgriMind AI 🌾

**Live app:** https://agrimind-ai-pk.streamlit.app

An intelligent agriculture assistant for farmers everywhere — English interface with Urdu, Pakistani Punjabi (Shahmukhi) and Hindi language options, natural voice support, premium dashboard:

1. **Crop Disease Detection** — a **trained AI model** (MobileNetV2, trained on 3,782 wheat leaf photos, **91.7% validation accuracy**) that classifies a wheat leaf photo as Healthy / Yellow Rust / Brown Rust, with per-class percentages, solution, prevention and suggested questions. A Gemini vision opinion is shown alongside when available.
2. **AI Assistant (Kisan Dost)** — a Gemini-powered farming assistant with a friendly cartoon chat, suggested questions and **natural voice** (ElevenLabs): ask by speaking and listen to the answer. If Gemini is unavailable, a built-in farming knowledge base answers instead.
3. **Mausam (Weather)** — city weather with farming warnings (Open-Meteo with a MET Norway backup, free, no API key)
4. **Khad (Fertilizer)** — DAP/Urea estimate based on acres and soil condition
5. **Munafa (Profit)** — revenue, total cost, profit and break-even yield calculator with a **live mandi (market) rate**, shown with its source and date
6. **Crop Calendar** — a full schedule from the sowing date: irrigation, urea, rust checks, harvest, and the next upcoming task
7. **Crop Guide** — full step-by-step procedure for wheat, rice, maize, cotton, tomato, potato and onion: land preparation, seed quantity, sowing, first irrigation, fertilizer, care and harvest
8. **Harvest Alerts** — register email + city + harvest date; a daily automatic check (7 AM Pakistan time, GitHub Actions + Resend) emails a warning before bad weather threatens a ripe crop
9. **Feedback** — Correct/Incorrect feedback on Disease Check and Q&A is saved to a Supabase database so the app can improve from real data

## Run locally / Colab
```
pip install -r requirements.txt
streamlit run app.py
```
A Gradio version for Google Colab is included as `AgriMind_AI_Colab.ipynb`.

## Deploy (Streamlit Community Cloud)
1. Upload these files to the GitHub repo `AgriMind-AI`: `app.py`, `agrimind_core.py`, `requirements.txt`, `README.md`, `logo.png`
2. Sign in at share.streamlit.io with GitHub
3. New app → repo `AgriMind-AI`, branch `main`, main file `app.py` → Deploy
4. Test the public link in a private/incognito window

## Honest note
The disease model is trained on 3,782 wheat leaf photos (Healthy / Yellow Rust / Brown Rust) and reached 91.7% validation accuracy. It covers wheat only, and real field photos can differ from training photos, so it is not a lab diagnosis.
Always confirm with an agriculture expert before spraying, and follow the label dose.
