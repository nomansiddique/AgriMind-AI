# AgriMind AI 🌾

Pakistani wheat farmers ke liye asaan Urdu/English web app — 7 tools aik jagah:

1. **Bemaari Check** — wheat leaf photo se Healthy / Yellow Rust / Brown Rust ka prototype colour-based estimate
2. **Sawal Jawab** — Urdu/English farming chatbot (rust, khad, pani, beej, keeray, profit), **voice** ke saath: bol kar Urdu mein sawal poocho, jawab suno bhi
3. **Mausam** — city ka weather + farming warnings (Open-Meteo, free, no API key)
4. **Khad** — acre aur zameen ke hisab se DAP/Urea estimate
5. **Munafa** — revenue, total cost, profit aur break-even yield calculator, **live mandi rate** ke saath (source + date ke saath dikhta hai)
6. **Crop Calendar** — sowing date se pura schedule: pani, urea, rust check, katai, aur agla kaam

7. **Feedback** — Bemaari Check aur Sawal Jawab par Sahi/Galat feedback Supabase database mein save hota hai, taake app data se behtar ho

## Run locally / Colab
```
pip install -r requirements.txt
streamlit run app.py
```

## Deploy (Streamlit Community Cloud)
1. Ye files GitHub repo `AgriMind-AI` mein upload karo: `app.py`, `agrimind_core.py`, `requirements.txt`, `README.md`
2. share.streamlit.io par GitHub se sign in karo
3. New app → repo `AgriMind-AI`, branch `main`, main file `app.py` → Deploy
4. Public link ko private/incognito window mein test karo

## Honest note
Disease check abhi prototype colour-based estimate hai, trained diagnosis model nahi.
Spray se pehle agriculture expert se confirm karna zaroori hai.
