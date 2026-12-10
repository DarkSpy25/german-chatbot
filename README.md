# Deutsch-Tutor

A small web chat app for practising German at B1/B2 level with Google Gemini (free tier).

## Setup

1. Get a free API key at https://aistudio.google.com/apikey
2. Copy `.env.example` to `.env` and paste your key into it.
3. Install and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501.

## Settings (sidebar)

- **Niveau**: B1 or B2
- **Korrekturen**: correct all mistakes, only important ones, or none
- **Thema**: free conversation or a topic / role-play
- **Gemini-Modell**: change this if Google retires the default model
- **Neues Gespräch**: start over
