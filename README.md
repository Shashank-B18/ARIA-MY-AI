# ARIA — Robotic Concierge 🤖

<p align="center">
  <img src="bot_avatar.png" alt="ARIA Robotic Concierge" width="260" />
</p>

<p align="center">
  An interactive, voice-enabled AI concierge built with <b>Streamlit</b>, <b>LangChain</b>, and <b>Google Gemini</b> — featuring an animated talking avatar, real-time Indian city weather and news tools, and human-in-the-loop tool approval.
</p>

---

## Features

- **Animated Lip-Sync Avatar HUD:** Dual-layer portrait (`bot_avatar.png` + `bot_avatar_talk.png`) with audio-reactive lip-sync via the Web Audio API (`AnalyserNode`), breathing/talking motion, glowing cyan aura, and animated equalizer voice bars.
- **Voice In & Voice Out:** Record spoken queries directly inside the chat input (transcribed via Gemini) and hear replies through **Edge TTS** (`en-IN-NeerjaNeural` by default) or **Browser Speech**, with adjustable voice style, speed, and pitch.
- **Live Indian City Tools:**
  - `get_weather`: Current weather conditions and temperature (°C) for Indian cities via OpenWeatherMap.
  - `get_news`: Top 3 latest city headlines with concise one-line summaries via Tavily Search.
- **Human-in-the-Loop (HITL) Approval:** Optional sidebar toggle pauses before executing `get_weather` or `get_news` so clients can explicitly **Approve** or **Deny** tool calls in the UI.
- **Locked Two-Column Layout:** Fixed `3:4` portrait HUD card stays aligned and uncropped across both sidebar-open and full-screen views, while only the right-side Client Service Terminal scrolls.
- **Dark & Light Themes:** Custom theme toggle synced across the HUD, sidebar, buttons, chat messages, and input bar.
- **Error Recovery & Model Fallback:** Handles temporary `503` high-demand spikes and `429` rate limits cleanly with history rollback, plus a sidebar dropdown to switch between `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`.
- **Custom Avatar Support:** Upload a custom PNG/JPG portrait directly from the sidebar to swap the avatar on the fly.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Frontend & HUD | Streamlit, HTML/CSS, Web Audio API (`components.html`) |
| LLM & Agent Layer | LangChain (`langchain`, `langchain-core`), Google Gemini (`langchain-google-genai`) |
| Live Tools | OpenWeatherMap API (`requests`), Tavily Search (`tavily-python`) |
| Speech (TTS) | Microsoft Edge TTS (`edge-tts`), Browser Web Speech API fallback |
| Image Processing | Pillow (`PIL`) |
| Config | `python-dotenv`, Streamlit Secrets |

---

## Project Structure

```text
ARIA-MY-AI/
├── app.py              # Main Streamlit UI, sidebar controls & chat workflow
├── agent_core.py       # Gemini LLM, cached weather/news tools & parallel execution
├── ui_components.py    # Dark/Light theme CSS, Edge TTS & lip-sync HUD component
├── bot_avatar.png      # Idle concierge portrait
├── bot_avatar_talk.png # Talking-mouth frame for audio-reactive lip-sync
├── requirements.txt    # Python dependencies
└── .gitignore          # Excludes .env, virtual environments & cache files
```

---

## Local Setup

### 1. Clone the repository

```bash
git clone [https://github.com/Shashank-B18/ARIA-MY-AI.git](https://github.com/Shashank-B18/ARIA-MY-AI.git)
cd ARIA-MY-AI
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
GOOGLE_API_KEY=your_gemini_api_key
TAVILY_API_KEY=your_tavily_api_key
OPENWEATHER_
