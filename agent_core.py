import os
from concurrent.futures import ThreadPoolExecutor

import requests
import streamlit as st
from dotenv import load_dotenv
from langchain.tools import tool
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from tavily import TavilyClient

load_dotenv()

SYSTEM_PROMPT = (
    "You are ARIA, a polite, futuristic robotic concierge desk assistant. "
    "Do NOT call get_weather or get_news unless the client explicitly asks for "
    "weather/temperature or news/headlines. If the client only gives a city name "
    "(like 'Delhi'), politely ask whether they want the live weather or the latest news. "
    "When sharing news, list all 3 headlines as short bullet points with a 1-line summary each. "
    "Keep weather and general replies warm, clear, and concise."
)


@st.cache_resource
def get_http_session() -> requests.Session:
    return requests.Session()


@st.cache_resource
def get_tavily_client() -> TavilyClient | None:
    key = os.getenv("TAVILY_API_KEY")
    return TavilyClient(api_key=key) if key else None


@st.cache_data(ttl=180, show_spinner=False)
def fetch_weather_cached(city_key: str) -> str:
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key:
        return "Error: OPENWEATHER_API_KEY not found in .env"
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city_key},IN&appid={api_key}&units=metric"
    try:
        data = get_http_session().get(url, timeout=8).json()
    except Exception as exc:
        return f"Error fetching weather: {exc}"
    if not isinstance(data, dict) or str(data.get("cod")) != "200":
        return f"Error: {data.get('message', 'Could not fetch weather') if isinstance(data, dict) else data}"
    return f"Weather in {city_key.title()}: {data['weather'][0]['description']}, {data['main']['temp']}°C"


@st.cache_data(ttl=300, show_spinner=False)
def fetch_news_cached(city_key: str) -> str:
    client = get_tavily_client()
    if not client:
        return "Error: TAVILY_API_KEY not found in .env"
    try:
        resp = client.search(query=f"latest news in {city_key}", search_depth="basic", max_results=3)
    except Exception as exc:
        return f"Error fetching news: {exc}"
    results = resp.get("results", []) if isinstance(resp, dict) else []
    if not results:
        return f"No news found for {city_key.title()}"
    items = [
        f"- {r.get('title', 'No title')}\n  {r.get('url', '')}\n  {r.get('content', '')[:140]}..."
        for r in results
    ]
    return f"Latest news in {city_key.title()}:\n\n" + "\n\n".join(items)


@tool
def get_weather(city: str) -> str:
    """Get current weather of an Indian city."""
    return fetch_weather_cached(city.strip().lower())


@tool
def get_news(city: str) -> str:
    """Get latest news about a city."""
    return fetch_news_cached(city.strip().lower())


TOOLS_BY_NAME = {"get_weather": get_weather, "get_news": get_news}


@st.cache_resource
def get_llm(selected_model: str):
    return ChatGoogleGenerativeAI(
        model=selected_model,
        temperature=0.4,
        max_output_tokens=500,
        timeout=30,
        max_retries=1,
    )


@st.cache_resource
def get_llm_with_tools(selected_model: str):
    return get_llm(selected_model).bind_tools([get_weather, get_news])


def extract_text(msg) -> str:
    if getattr(msg, "text", None):
        return msg.text
    content = getattr(msg, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"
        )
    return str(content)


def format_api_error(exc: Exception) -> str:
    err_str = str(exc)
    if "503" in err_str or "UNAVAILABLE" in err_str:
        return (
            "My AI servers are experiencing high demand right now (503). "
            "Please retry in a few seconds, or switch the Gemini model in the sidebar."
        )
    if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
        return "Rate limit reached (429). Please wait a moment before sending another request."
    return f"Something went wrong: {exc}"


def trim_history(messages: list, max_messages: int = 10) -> list:
    """Keep recent turns while starting cleanly on a user message."""
    if len(messages) <= max_messages:
        return messages
    sliced = messages[-max_messages:]
    for idx, msg in enumerate(sliced):
        if isinstance(msg, HumanMessage):
            return sliced[idx:]
    return sliced


def execute_tool_calls(tool_calls: list[dict]) -> list[ToolMessage]:
    def _run_one(tc: dict) -> ToolMessage:
        selected_tool = TOOLS_BY_NAME.get(tc["name"])
        output = (
            selected_tool.invoke(tc["args"])
            if selected_tool
            else f"Error: Unknown tool '{tc['name']}'"
        )
        return ToolMessage(content=str(output), tool_call_id=tc["id"])

    if len(tool_calls) == 1:
        return [_run_one(tool_calls[0])]

    with ThreadPoolExecutor(max_workers=min(4, len(tool_calls))) as pool:
        return list(pool.map(_run_one, tool_calls))


def transcribe_audio(audio_file, selected_model: str) -> str:
    llm = get_llm(selected_model)
    audio_bytes = audio_file.getvalue()
    mime = getattr(audio_file, "type", None) or "audio/wav"
    resp = llm.invoke([
        HumanMessage(content=[
            {"type": "text", "text": "Transcribe this user speech accurately. Output only the transcript."},
            {"type": "media", "data": audio_bytes, "mime_type": mime},
        ])
    ])
    return extract_text(resp).strip()