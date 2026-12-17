# AgriMind AI 🌾

**Live app:** https://agrimind-ai-pk.streamlit.app

An easy Urdu/English web app for Pakistani wheat farmers — 7 tools in one place:

1. **Bemaari Check (Disease Check)** — a prototype colour-based estimate from a wheat leaf photo: Healthy / Yellow Rust / Brown Rust
2. **Sawal Jawab (Q&A)** — an Urdu/English farming chatbot (rust, fertilizer, irrigation, seed, pests, profit) with **voice**: ask a question in Urdu by speaking and listen to the answer
3. **Mausam (Weather)** — city weather with farming warnings (Open-Meteo with a MET Norway backup, free, no API key)
4. **Khad (Fertilizer)** — DAP/Urea estimate based on acres and soil condition
5. **Munafa (Profit)** — revenue, total cost, profit and break-even yield calculator with a **live mandi (market) rate**, shown with its source and date
6. **Crop Calendar** — a full schedule from the sowing date: irrigation, urea, rust checks, harvest, and the next upcoming task
7. **Feedback** — Correct/Incorrect feedback on Disease Check and Q&A is saved to a Supabase database so the app can improve from real data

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
The disease check is currently a prototype colour-based estimate, not a trained diagnosis model.
Always confirm with an agriculture expert before spraying, and follow the label dose.
