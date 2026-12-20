import base64
import os

import streamlit as st
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

from agent_core import (
    SYSTEM_PROMPT,
    execute_tool_calls,
    extract_text,
    format_api_error,
    get_llm_with_tools,
    transcribe_audio,
    trim_history,
)
from ui_components import (
    apply_theme_css,
    clean_for_speech,
    edge_tts_audio,
    get_theme,
    render_robot_hud,
    resolve_avatars,
)

load_dotenv()

st.set_page_config(page_title="ARIA — Robotic Concierge", page_icon="🤖", layout="wide")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AVATAR_PATH = os.path.join(BASE_DIR, "bot_avatar.png")
TALK_AVATAR_PATH = os.path.join(BASE_DIR, "bot_avatar_talk.png")

# --- Session State ---
st.session_state.setdefault("theme", "dark")
st.session_state.setdefault(
    "ui_messages",
    [{
        "role": "assistant",
        "content": "Welcome! I'm **ARIA**, your robotic client concierge. How may I assist you with live Indian city weather or news today?",
    }],
)
st.session_state.setdefault("agent_messages", [])
st.session_state.setdefault("pending_approval", None)

# --- Sidebar Controls ---
with st.sidebar:
    st.markdown("### Concierge Settings")
    theme_choice = st.radio("Theme", ["Dark", "Light"], index=0 if st.session_state.theme == "dark" else 1)
    st.session_state.theme = theme_choice.lower()

    model_name = st.selectbox(
        "Gemini Model",
        ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
        index=0,
        help="Switch models if one hits a temporary 503 high-demand spike.",
    )
    uploaded_avatar = st.file_uploader("Custom Robot Avatar (optional)", type=["png", "jpg", "jpeg"])
    speak_replies = st.toggle("Voice replies", value=True)
    voice_engine = st.radio("Voice engine", ["Edge TTS (Soft Indian)", "Browser Speech"], index=0)
    voice_style = st.selectbox(
        "Voice style",
        ["Female (soft)", "Indian English", "Default", "Robotic (deep)", "Playful (high pitch)"],
    )
    voice_rate = st.slider("Speech speed", 0.7, 1.4, 0.98, 0.05)
    voice_pitch = st.slider("Pitch", 0.6, 1.5, 1.05, 0.05)
    require_approval = st.toggle("Approve tool calls in UI", value=True)

    if st.button("Reset Client Session", use_container_width=True):
        for k in ("ui_messages", "agent_messages", "pending_approval", "last_spoken", "quick_prompt"):
            st.session_state.pop(k, None)
        st.rerun()

# --- Theme, Avatars & Agent ---
theme = get_theme(st.session_state.theme)
apply_theme_css(theme)

avatars = resolve_avatars(uploaded_avatar, AVATAR_PATH, TALK_AVATAR_PATH)
if avatars["warning"]:
    st.sidebar.warning(avatars["warning"])

llm_with_tools = get_llm_with_tools(model_name)


def run_agent_loop() -> None:
    for _ in range(5):
        history = trim_history(st.session_state.agent_messages, max_messages=10)
        ai_msg = llm_with_tools.invoke([SystemMessage(content=SYSTEM_PROMPT), *history])
        st.session_state.agent_messages.append(ai_msg)

        tool_calls = getattr(ai_msg, "tool_calls", None) or []
        if not tool_calls:
            reply = extract_text(ai_msg) or "Done."
            st.session_state.ui_messages.append({"role": "assistant", "content": reply})
            st.session_state.last_spoken = reply
            return

        if require_approval:
            st.session_state.pending_approval = tool_calls
            return

        st.session_state.agent_messages.extend(execute_tool_calls(tool_calls))


def handle_user_prompt(prompt: str, spinner_box) -> None:
    st.session_state.ui_messages.append({"role": "user", "content": prompt})
    prev_len = len(st.session_state.agent_messages)
    st.session_state.agent_messages.append(HumanMessage(content=prompt))

    try:
        with spinner_box, st.spinner("ARIA is processing your request..."):
            run_agent_loop()
    except Exception as exc:
        st.session_state.agent_messages = st.session_state.agent_messages[:prev_len]
        st.session_state.pending_approval = None
        st.session_state.ui_messages.append({"role": "assistant", "content": format_api_error(exc)})
    st.rerun()


# --- Prepare TTS Before Rendering HUD ---
audio_b64, browser_speech_text = "", ""
if speak_replies and st.session_state.get("last_spoken"):
    spoken_text = st.session_state.pop("last_spoken")
    if voice_engine == "Edge TTS (Soft Indian)":
        audio_bytes = edge_tts_audio(spoken_text, voice_style, voice_rate, voice_pitch)
        if audio_bytes:
            audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
        else:
            browser_speech_text = clean_for_speech(spoken_text)
    else:
        browser_speech_text = clean_for_speech(spoken_text)

# --- Two-Column Concierge Layout ---
left_col, right_col = st.columns([0.85, 2.45], gap="large")

with left_col:
    is_pending = bool(st.session_state.pending_approval)
    render_robot_hud(
        avatars=avatars,
        theme=theme,
        status_label="AWAITING APPROVAL" if is_pending else "ONLINE • READY FOR CLIENTS",
        dot_color="#f59e0b" if is_pending else "#22c55e",
        audio_b64=audio_b64,
        browser_text=browser_speech_text,
        voice_style=voice_style,
        voice_rate=voice_rate,
        voice_pitch=voice_pitch,
    )

with right_col:
    st.markdown(
        f"""
        <div class="terminal-header">
          <div>
            <div style="font-weight:700;font-size:1.05rem;">Client Service Terminal</div>
            <div style="font-size:0.82rem;color:{theme["muted"]};">Type or use the microphone below to speak directly with ARIA</div>
          </div>
          <div style="font-size:0.78rem;color:{theme["accent"]};font-weight:600;">MODEL: {model_name.upper()}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    q1, q2, q3 = st.columns(3)
    if q1.button("Delhi Weather", use_container_width=True):
        st.session_state.quick_prompt = "What is the current weather in Delhi?"
    if q2.button("Ranchi News", use_container_width=True):
        st.session_state.quick_prompt = "Give me the latest news in Ranchi."
    if q3.button("Mumbai Weather", use_container_width=True):
        st.session_state.quick_prompt = "What is the weather in Mumbai right now?"

    chat_box = st.container(height=320, border=True)
    with chat_box:
        for m in st.session_state.ui_messages:
            av = avatars["chat_avatar"] if m["role"] == "assistant" else "🧑"
            with st.chat_message(m["role"], avatar=av):
                st.markdown(m["content"])

        pending_calls = st.session_state.pending_approval
        if pending_calls:
            call_lines = "\n".join(f"- **`{tc['name']}`** with `{tc['args']}`" for tc in pending_calls)
            st.warning(f"**Authorization Required:** ARIA wants to run:\n{call_lines}")
            c1, c2 = st.columns(2)
            approved = c1.button("Approve Request", type="primary", use_container_width=True)
            denied = c2.button("Deny Request", use_container_width=True)

            if approved or denied:
                prev_len = len(st.session_state.agent_messages)
                st.session_state.pending_approval = None
                if approved:
                    st.session_state.agent_messages.extend(execute_tool_calls(pending_calls))
                else:
                    for tc in pending_calls:
                        st.session_state.agent_messages.append(
                            ToolMessage(
                                content="Tool call denied by client. Respond politely without using this tool.",
                                tool_call_id=tc["id"],
                            )
                        )
                try:
                    with st.spinner("ARIA is preparing the response..."):
                        run_agent_loop()
                except Exception as exc:
                    st.session_state.agent_messages = st.session_state.agent_messages[:prev_len]
                    st.session_state.pending_approval = pending_calls
                    st.error(format_api_error(exc))
                else:
                    st.rerun()

    submission = st.chat_input("Enter a client request or record voice...", accept_audio=True)

    if st.session_state.get("quick_prompt"):
        handle_user_prompt(st.session_state.pop("quick_prompt"), chat_box)

    if submission:
        prompt = (submission.text or "").strip()
        if not prompt and submission.audio is not None:
            try:
                with chat_box, st.spinner("ARIA is listening..."):
                    prompt = transcribe_audio(submission.audio, model_name)
            except Exception as exc:
                chat_box.error(format_api_error(exc))
                prompt = ""
        if prompt:
            handle_user_prompt(prompt, chat_box)

st.markdown('<div class="footer-credit">Built with ❤️ by Prit</div>', unsafe_allow_html=True)