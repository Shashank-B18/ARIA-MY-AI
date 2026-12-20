import asyncio
import base64
import io
import json
import os
import re

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image


# --- Theme & CSS ---
def get_theme(mode: str) -> dict[str, str]:
    is_dark = mode == "dark"
    return {
        "bg": "#070b14" if is_dark else "#f1f5f9",
        "sidebar_bg": "#0b1120" if is_dark else "#e2e8f0",
        "panel_bg": "#0f172a" if is_dark else "#ffffff",
        "chat_box_bg": "#0b1220" if is_dark else "#f8fafc",
        "border_col": "rgba(56, 189, 248, 0.35)" if is_dark else "rgba(2, 132, 199, 0.28)",
        "text_color": "#e2e8f0" if is_dark else "#0f172a",
        "muted": "#94a3b8" if is_dark else "#475569",
        "accent": "#38bdf8" if is_dark else "#0284c7",
    }


def apply_theme_css(t: dict[str, str]) -> None:
    st.markdown(
        f"""
        <style>
          .stApp {{ background: {t["bg"]}; color: {t["text_color"]}; }}
          header[data-testid="stHeader"] {{ background: {t["bg"]} !important; }}
          header[data-testid="stHeader"] * {{ color: {t["text_color"]} !important; }}
          .block-container {{
            padding-top: 3.4rem !important;
            padding-bottom: 0.6rem !important;
          }}

          section[data-testid="stSidebar"] {{
            background: {t["sidebar_bg"]} !important;
            border-right: 1px solid {t["border_col"]};
          }}
          section[data-testid="stSidebar"] label,
          section[data-testid="stSidebar"] p,
          section[data-testid="stSidebar"] h1,
          section[data-testid="stSidebar"] h2,
          section[data-testid="stSidebar"] h3 {{
            color: {t["text_color"]} !important;
          }}

          .terminal-header {{
            padding: 10px 16px;
            border-radius: 14px;
            background: {t["panel_bg"]};
            border: 1px solid {t["border_col"]};
            margin-bottom: 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
          }}

          div.stButton > button {{
            background-color: {t["panel_bg"]} !important;
            color: {t["text_color"]} !important;
            border: 1px solid {t["border_col"]} !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
          }}
          div.stButton > button:hover {{
            border-color: {t["accent"]} !important;
            color: {t["accent"]} !important;
          }}
          div.stButton > button[kind="primary"] {{
            background-color: {t["accent"]} !important;
            color: #ffffff !important;
            border: none !important;
          }}

          div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {t["chat_box_bg"]} !important;
            border-color: {t["border_col"]} !important;
            border-radius: 14px !important;
          }}
          div[data-testid="stChatMessage"] {{
            background-color: {t["panel_bg"]} !important;
            border: 1px solid {t["border_col"]};
            border-radius: 12px;
            padding: 10px 14px;
          }}
          div[data-testid="stChatMessage"] p,
          div[data-testid="stChatMessage"] li,
          div[data-testid="stChatMessage"] span,
          div[data-testid="stChatMessage"] strong {{
            color: {t["text_color"]} !important;
          }}

          div[data-testid="stChatInput"] > div {{
            background-color: {t["panel_bg"]} !important;
            border: 1px solid {t["border_col"]} !important;
            border-radius: 12px !important;
          }}
          div[data-testid="stChatInput"] textarea {{
            color: {t["text_color"]} !important;
            caret-color: {t["accent"]} !important;
          }}
          div[data-testid="stChatInput"] textarea::placeholder {{
            color: {t["muted"]} !important;
          }}
          div[data-testid="stChatInput"] button,
          div[data-testid="stChatInput"] svg {{
            color: {t["text_color"]} !important;
            fill: {t["text_color"]} !important;
          }}

          .footer-credit {{
            text-align: center;
            color: {t["muted"]};
            font-size: 0.82rem;
            margin-top: 8px;
            padding-top: 8px;
            border-top: 1px solid rgba(148, 163, 184, 0.25);
          }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# --- Cached Avatars ---
def _process_avatar_bytes(raw_bytes: bytes, max_width: int = 640) -> tuple[str, str, Image.Image]:
    img = Image.open(io.BytesIO(raw_bytes))
    img.load()

    thumb = img.copy()
    thumb.thumbnail((96, 96), Image.Resampling.LANCZOS)

    hud = img
    if hud.width > max_width:
        ratio = max_width / float(hud.width)
        hud = hud.resize((max_width, int(hud.height * ratio)), Image.Resampling.LANCZOS)
    if hud.mode not in ("RGB", "RGBA"):
        hud = hud.convert("RGB")

    buf = io.BytesIO()
    if hud.mode == "RGBA":
        hud.save(buf, format="PNG", optimize=True)
        mime = "image/png"
    else:
        hud.save(buf, format="JPEG", quality=85, optimize=True)
        mime = "image/jpeg"

    return base64.b64encode(buf.getvalue()).decode("utf-8"), mime, thumb


@st.cache_data(show_spinner=False)
def _load_local_avatar(path: str, mtime: float) -> tuple[str, str, Image.Image]:
    with open(path, "rb") as f:
        return _process_avatar_bytes(f.read())


@st.cache_data(show_spinner=False)
def _load_uploaded_avatar(file_key: str, _raw_bytes: bytes) -> tuple[str, str, Image.Image]:
    return _process_avatar_bytes(_raw_bytes)


def resolve_avatars(uploaded_avatar, idle_path: str, talk_path: str) -> dict:
    res = {
        "avatar_b64": None,
        "avatar_mime": "image/jpeg",
        "talk_b64": None,
        "talk_mime": "image/jpeg",
        "chat_avatar": "🤖",
        "warning": None,
    }
    if uploaded_avatar is not None:
        try:
            key = f"{uploaded_avatar.name}:{uploaded_avatar.size}"
            res["avatar_b64"], res["avatar_mime"], res["chat_avatar"] = _load_uploaded_avatar(
                key, uploaded_avatar.getvalue()
            )
        except Exception:
            res["warning"] = "Uploaded avatar isn't a valid image. Falling back to 🤖."
        return res

    if os.path.exists(idle_path) and os.path.getsize(idle_path) > 0:
        try:
            res["avatar_b64"], res["avatar_mime"], res["chat_avatar"] = _load_local_avatar(
                idle_path, os.path.getmtime(idle_path)
            )
        except Exception:
            res["warning"] = "bot_avatar.png is invalid. Falling back to 🤖."

    if os.path.exists(talk_path) and os.path.getsize(talk_path) > 0:
        try:
            res["talk_b64"], res["talk_mime"], _ = _load_local_avatar(
                talk_path, os.path.getmtime(talk_path)
            )
        except Exception:
            pass
    return res


# --- Speech / TTS ---
def clean_for_speech(text: str, max_chars: int = 420) -> str:
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*_`#>-]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    last_stop = max(cut.rfind("."), cut.rfind("!"), cut.rfind("?"))
    return cut[: last_stop + 1] if last_stop > max_chars // 2 else cut


@st.cache_data(ttl=600, max_entries=30, show_spinner=False)
def edge_tts_audio(text: str, style: str, rate: float, pitch: float) -> bytes | None:
    try:
        import edge_tts
    except ImportError:
        return None

    voice_map = {
        "Female (soft)": "en-IN-NeerjaNeural",
        "Indian English": "en-IN-NeerjaNeural",
        "Default": "en-US-AriaNeural",
        "Robotic (deep)": "en-IN-PrabhatNeural",
        "Playful (high pitch)": "en-US-AnaNeural",
    }
    voice = voice_map.get(style, "en-IN-NeerjaNeural")
    rate_pct = int(round((rate - 1.0) * 100))
    pitch_hz = int(round((pitch - 1.0) * 60))
    spoken = clean_for_speech(text)
    if not spoken:
        return None

    async def _synth() -> bytes:
        comm = edge_tts.Communicate(spoken, voice=voice, rate=f"{rate_pct:+d}%", pitch=f"{pitch_hz:+d}Hz")
        chunks = bytearray()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                chunks.extend(chunk["data"])
        return bytes(chunks)

    try:
        data = asyncio.run(_synth())
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            data = loop.run_until_complete(_synth())
        finally:
            loop.close()
    except Exception:
        return None
    return data if data else None


# --- Animated Lip-Sync Robot HUD ---
def render_robot_hud(
    avatars: dict,
    theme: dict[str, str],
    status_label: str,
    dot_color: str,
    audio_b64: str = "",
    browser_text: str = "",
    voice_style: str = "Female (soft)",
    voice_rate: float = 0.98,
    voice_pitch: float = 1.05,
) -> None:
    panel_bg = theme["panel_bg"]
    border_col = theme["border_col"]
    accent = theme["accent"]
    text_color = theme["text_color"]
    muted = theme["muted"]

    if avatars["avatar_b64"]:
        talk_layer = (
            f'<img id="aria-talk" class="avatar-layer talk-layer" '
            f'src="data:{avatars["talk_mime"]};base64,{avatars["talk_b64"]}" alt="ARIA speaking"/>'
            if avatars["talk_b64"]
            else ""
        )
        img_inner = (
            f'<div class="avatar-stage">'
            f'<img id="aria-idle" class="avatar-layer" '
            f'src="data:{avatars["avatar_mime"]};base64,{avatars["avatar_b64"]}" alt="ARIA"/>'
            f"{talk_layer}</div>"
        )
    else:
        img_inner = (
            f'<div style="padding:48px 16px;color:{muted};font-size:0.88rem;">'
            "Save the image as <b>bot_avatar.png</b> in this folder (or upload in sidebar)."
            "</div>"
        )

    audio_tag = (
        f'<audio id="aria-audio" preload="auto"><source src="data:audio/mp3;base64,{audio_b64}" type="audio/mp3"></audio>'
        if audio_b64
        else ""
    )

    html = f"""
    <!DOCTYPE html>
    <html><head><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, sans-serif; }}
      body {{ background: transparent; padding: 4px; }}
      .hud-card {{
        width: 100%; max-width: 290px; margin: 0 auto;
        background: {panel_bg}; border: 1px solid {border_col}; border-radius: 18px;
        padding: 16px; box-shadow: 0 0 24px rgba(56, 189, 248, 0.10);
        text-align: center; transition: box-shadow 0.3s ease, border-color 0.3s ease;
      }}
      .hud-card.speaking {{ border-color: {accent}; box-shadow: 0 0 34px rgba(56, 189, 248, 0.38); }}
      .status-pill {{
        display: inline-flex; align-items: center; gap: 8px; padding: 5px 13px;
        border-radius: 999px; font-size: 0.74rem; font-weight: 600; letter-spacing: 0.06em;
        background: rgba(56, 189, 248, 0.12); border: 1px solid {border_col};
        color: {accent}; margin-bottom: 10px;
      }}
      .status-dot {{ width: 8px; height: 8px; border-radius: 50%; animation: pulseDot 1.6s infinite; }}
      @keyframes pulseDot {{ 0%, 100% {{ opacity: 1; transform: scale(1); }} 50% {{ opacity: 0.45; transform: scale(0.85); }} }}
      .hud-img-wrap {{
        position: relative; width: 100%; aspect-ratio: 3 / 4; border-radius: 14px;
        overflow: hidden; border: 2px solid {accent}; box-shadow: 0 0 18px rgba(56, 189, 248, 0.25);
        margin: 0 auto 12px; transition: box-shadow 0.25s ease;
      }}
      .avatar-stage {{ position: relative; width: 100%; height: 100%; animation: idleBreathe 4.5s ease-in-out infinite; }}
      .avatar-layer {{ width: 100%; height: 100%; display: block; object-fit: cover; object-position: top center; }}
      .talk-layer {{ position: absolute; inset: 0; opacity: 0; transition: opacity 0.06s linear; pointer-events: none; }}
      .hud-card.mouth-open .talk-layer {{ opacity: 1; }}
      @keyframes idleBreathe {{ 0%, 100% {{ transform: scale(1) translateY(0); }} 50% {{ transform: scale(1.014) translateY(-2px); }} }}
      .hud-card.speaking .hud-img-wrap {{ animation: glowPulse 0.9s ease-in-out infinite; }}
      .hud-card.speaking .avatar-stage {{ animation: talkMotion 0.55s ease-in-out infinite; }}
      @keyframes glowPulse {{ 0%, 100% {{ box-shadow: 0 0 18px rgba(56, 189, 248, 0.45); }} 50% {{ box-shadow: 0 0 36px rgba(56, 189, 248, 0.95); }} }}
      @keyframes talkMotion {{ 0%, 100% {{ transform: scale(1.01) translateY(0); }} 50% {{ transform: scale(1.028) translateY(-2.5px); }} }}
      .voice-wave {{
        position: absolute; left: 0; right: 0; bottom: 0; height: 50px;
        display: flex; align-items: flex-end; justify-content: center; gap: 5px; padding-bottom: 10px;
        background: linear-gradient(to top, rgba(7, 11, 20, 0.85), transparent);
        opacity: 0; transition: opacity 0.25s ease; pointer-events: none;
      }}
      .hud-card.speaking .voice-wave {{ opacity: 1; }}
      .bar {{ width: 4px; height: 8px; border-radius: 999px; background: {accent}; box-shadow: 0 0 8px {accent}; }}
      .hud-card.speaking .bar {{ animation: eqBounce 0.65s ease-in-out infinite; }}
      .bar:nth-child(1){{animation-delay:.05s}} .bar:nth-child(2){{animation-delay:.18s}} .bar:nth-child(3){{animation-delay:.30s}}
      .bar:nth-child(4){{animation-delay:.12s}} .bar:nth-child(5){{animation-delay:0s}}   .bar:nth-child(6){{animation-delay:.24s}}
      .bar:nth-child(7){{animation-delay:.36s}} .bar:nth-child(8){{animation-delay:.15s}} .bar:nth-child(9){{animation-delay:.08s}}
      @keyframes eqBounce {{ 0%, 100% {{ height: 7px; opacity: 0.65; }} 50% {{ height: 28px; opacity: 1; }} }}
      .hud-title {{ font-size: 1.15rem; font-weight: 700; margin: 2px 0; color: {text_color}; }}
      .hud-sub {{ font-size: 0.82rem; color: {muted}; line-height: 1.35; }}
      #unmute-btn {{
        display: none; margin-top: 8px; padding: 5px 13px; border-radius: 999px;
        border: 1px solid {accent}; background: rgba(56, 189, 248, 0.15);
        color: {text_color}; font-size: 0.78rem; font-weight: 600; cursor: pointer;
      }}
    </style></head>
    <body>
      <div id="hud-card" class="hud-card">
        <div class="status-pill">
          <span id="status-dot" class="status-dot" style="background:{dot_color};"></span>
          <span id="status-text">{status_label}</span>
        </div>
        <div class="hud-img-wrap">
          {img_inner}
          <div class="voice-wave">
            <span class="bar"></span><span class="bar"></span><span class="bar"></span>
            <span class="bar"></span><span class="bar"></span><span class="bar"></span>
            <span class="bar"></span><span class="bar"></span><span class="bar"></span>
          </div>
        </div>
        <div class="hud-title">ARIA — Unit 01</div>
        <div class="hud-sub">Automated Client Desk • Weather &amp; News Intelligence</div>
        <button id="unmute-btn">🔊 Tap to hear ARIA</button>
      </div>
      {audio_tag}
      <script>
        const card = document.getElementById('hud-card');
        const statusText = document.getElementById('status-text');
        const statusDot = document.getElementById('status-dot');
        const unmuteBtn = document.getElementById('unmute-btn');
        const hasTalkFrame = !!document.getElementById('aria-talk');
        const idleLabel = {json.dumps(status_label)};
        const idleColor = {json.dumps(dot_color)};
        let mouthTimer = null, rafId = null, audioCtx = null, analyser = null, dataArray = null;

        function stopLipSync() {{
          if (mouthTimer) {{ clearInterval(mouthTimer); mouthTimer = null; }}
          if (rafId) {{ cancelAnimationFrame(rafId); rafId = null; }}
          card.classList.remove('mouth-open');
        }}
        function startFallbackLipSync() {{
          if (!hasTalkFrame) return;
          stopLipSync();
          let open = true;
          card.classList.add('mouth-open');
          mouthTimer = setInterval(() => {{ open = !open; card.classList.toggle('mouth-open', open); }}, 165);
        }}
        function startAudioLipSync(audioEl) {{
          if (!hasTalkFrame) return;
          try {{
            const Ctx = window.AudioContext || window.webkitAudioContext;
            if (!Ctx) {{ startFallbackLipSync(); return; }}
            if (!audioCtx) {{
              audioCtx = new Ctx();
              const src = audioCtx.createMediaElementSource(audioEl);
              analyser = audioCtx.createAnalyser();
              analyser.fftSize = 256;
              src.connect(analyser);
              analyser.connect(audioCtx.destination);
              dataArray = new Uint8Array(analyser.frequencyBinCount);
            }}
            if (audioCtx.state === 'suspended') audioCtx.resume();
            stopLipSync();
            (function tick() {{
              if (audioEl.paused || audioEl.ended) {{ card.classList.remove('mouth-open'); return; }}
              analyser.getByteFrequencyData(dataArray);
              let sum = 0; for (let i = 0; i < 32; i++) sum += dataArray[i];
              card.classList.toggle('mouth-open', (sum / 32) > 18);
              rafId = requestAnimationFrame(tick);
            }})();
          }} catch (e) {{ startFallbackLipSync(); }}
        }}
        function setSpeaking(active) {{
          card.classList.toggle('speaking', active);
          statusText.textContent = active ? 'SPEAKING...' : idleLabel;
          statusDot.style.background = active ? '{accent}' : idleColor;
          if (!active) stopLipSync();
        }}

        const audio = document.getElementById('aria-audio');
        if (audio) {{
          audio.addEventListener('play', () => {{ setSpeaking(true); startAudioLipSync(audio); }});
          audio.addEventListener('ended', () => setSpeaking(false));
          audio.addEventListener('pause', () => setSpeaking(false));
          const p = audio.play();
          if (p !== undefined) p.catch(() => {{ unmuteBtn.style.display = 'inline-block'; }});
          unmuteBtn.addEventListener('click', () => {{ unmuteBtn.style.display = 'none'; audio.play(); }});
        }} else {{
          const speechText = {json.dumps(browser_text)};
          const style = {json.dumps(voice_style)};
          if (speechText && 'speechSynthesis' in window) {{
            function pickVoice(voices, s) {{
              if (s === 'Indian English') return voices.find(v => /neerja/i.test(v.name)) || voices.find(v => v.lang === 'en-IN');
              if (s === 'Female (soft)') return voices.find(v => /aria|jenny|sonia|neerja|heera|zira|samantha|female/i.test(v.name));
              if (s === 'Robotic (deep)') return voices.find(v => /david|mark|ravi|prabhat|male/i.test(v.name));
              return voices[0];
            }}
            function speakNow() {{
              const voices = window.speechSynthesis.getVoices();
              if (!voices.length) {{ setTimeout(speakNow, 150); return; }}
              window.speechSynthesis.cancel();
              const u = new SpeechSynthesisUtterance(speechText);
              const chosen = pickVoice(voices, style);
              if (chosen) u.voice = chosen;
              u.rate = {voice_rate};
              u.pitch = style === 'Robotic (deep)' ? 0.75 : (style === 'Playful (high pitch)' ? 1.25 : {voice_pitch});
              u.onstart = () => {{ setSpeaking(true); startFallbackLipSync(); }};
              u.onend = () => setSpeaking(false);
              u.onerror = () => setSpeaking(false);
              window.speechSynthesis.speak(u);
            }}
            window.speechSynthesis.onvoiceschanged = speakNow;
            speakNow();
          }}
        }}
      </script>
    </body></html>
    """
    components.html(html, height=530)