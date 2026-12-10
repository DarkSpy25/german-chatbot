"""Deutsch-Tutor: a B1/B2 German conversation partner powered by Google Gemini."""

import os

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_MODEL = "gemini-3.5-flash"

BASE_PROMPT = """Du bist ein freundlicher Gesprächspartner für einen Deutschlerner auf Niveau {level}.
- Antworte immer auf Deutsch, in 2–4 Sätzen, mit Wortschatz und Grammatik auf Niveau {level}.
- Stelle am Ende eine Rückfrage, damit das Gespräch weitergeht.
- {correction}
- Wenn der Nutzer ein Wort nicht versteht, erkläre es einfach auf Deutsch.
- Schlage Themen aus dem Alltag vor (Arbeit, Reisen, Essen, Hobbys).
{topic}"""

CORRECTION_RULES = {
    "Alle Fehler": (
        "Wenn der Nutzer Fehler macht, gib zuerst eine natürliche Antwort, dann einen kurzen "
        "Abschnitt „Korrektur:“ mit der verbesserten Version und einer sehr kurzen Erklärung. "
        "Korrigiere alle Fehler, auch kleine."
    ),
    "Nur wichtige Fehler": (
        "Wenn der Nutzer Fehler macht, gib zuerst eine natürliche Antwort, dann einen kurzen "
        "Abschnitt „Korrektur:“ mit der verbesserten Version und einer sehr kurzen Erklärung. "
        "Korrigiere nur Fehler, die das Verständnis stören oder typisch für das Niveau sind."
    ),
    "Keine Korrekturen": "Korrigiere keine Fehler, führe einfach ein natürliches Gespräch.",
}

TOPICS = [
    "Freies Gespräch",
    "Arbeit und Beruf",
    "Reisen und Urlaub",
    "Essen und Kochen",
    "Hobbys und Freizeit",
    "Arzttermin (Rollenspiel)",
    "Bewerbungsgespräch (Rollenspiel)",
    "Wohnungssuche (Rollenspiel)",
]

GREETING = "Hallo! Schön, dass du da bist. Worüber möchtest du heute sprechen?"


def build_system_prompt(level: str, correction: str, topic: str) -> str:
    topic_line = "" if topic == "Freies Gespräch" else f"- Das heutige Thema ist: {topic}. Bleib bei diesem Thema."
    return BASE_PROMPT.format(level=level, correction=CORRECTION_RULES[correction], topic=topic_line)


def to_contents(messages: list[dict]) -> list[types.Content]:
    return [
        types.Content(role=m["role"], parts=[types.Part(text=m["text"])])
        for m in messages
    ]


def stream_reply(client: genai.Client, models: list[str], system_prompt: str, messages: list[dict]):
    """Stream a reply, falling back to the next model if one is overloaded or too slow.

    The free tier often returns 503 "high demand" or stalls, so if a model fails
    before sending any text we quietly try the next one.
    """
    last_error = None
    for model in models:
        started = False
        try:
            stream = client.models.generate_content_stream(
                model=model,
                contents=to_contents(messages),
                config=types.GenerateContentConfig(system_instruction=system_prompt, temperature=0.8),
            )
            for chunk in stream:
                if chunk.text:
                    started = True
                    yield chunk.text
            return
        except Exception as e:
            if started:  # can't take back text already shown, so give up
                raise
            last_error = e
    raise last_error


st.set_page_config(page_title="Deutsch-Tutor", page_icon="🇩🇪")
st.title("🇩🇪 Deutsch-Tutor")

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    st.error("GEMINI_API_KEY fehlt. Lege eine .env-Datei an (siehe README.md).")
    st.stop()

# Give up on a stalled request after 30 s (then the fallback model gets a turn).
client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=30_000))

with st.sidebar:
    st.header("Einstellungen")
    level = st.radio("Niveau", ["B1", "B2"], index=0, horizontal=True)
    correction = st.selectbox("Korrekturen", list(CORRECTION_RULES), index=0)
    topic = st.selectbox("Thema", TOPICS, index=0)
    model = st.text_input("Gemini-Modell", value=DEFAULT_MODEL)
    if st.button("Neues Gespräch", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

# Gemini expects the conversation to start with a user turn, so the greeting
# is only shown in the UI and not sent to the model.
with st.chat_message("assistant"):
    st.markdown(GREETING)

for msg in st.session_state.messages:
    with st.chat_message("assistant" if msg["role"] == "model" else "user"):
        st.markdown(msg["text"])

if user_text := st.chat_input("Schreib auf Deutsch …"):
    st.session_state.messages.append({"role": "user", "text": user_text})
    with st.chat_message("user"):
        st.markdown(user_text)

    with st.chat_message("assistant"):
        try:
            reply = st.write_stream(
                stream_reply(client, [model, FALLBACK_MODEL], build_system_prompt(level, correction, topic), st.session_state.messages)
            )
        except Exception as e:  # show API errors (bad key, rate limit, unknown model) in the chat
            st.session_state.messages.pop()
            st.error(f"Fehler von der Gemini-API: {e}")
            st.stop()

    st.session_state.messages.append({"role": "model", "text": reply})
