# REGULAR
from dotenv import load_dotenv
from functools import partial
import os
import json
from requests import HTTPError

# LANGGRAPH
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.types import RetryPolicy

# WHISPER
from faster_whisper import WhisperModel

# NODES
from clipbot.agent.nodes import (
    State, Youtube_Fetcher, Twitch_Fetcher, 
    researcher, downloader, transcriber,
    moment_picker, audio_analyzer, 
    run_transcriber_and_audio_analyzer,
    clip_amount_check, edit_video
)

# RETRY LOGIC / LOGGING
from clipbot.agent.retry import media_fetch_retry
from clipbot.logging_setup import setup_logging
import logging
logger = logging.getLogger(__name__)

load_dotenv()

OPENAI_SECRET_KEY = os.getenv("OPENAI_SECRET_KEY")
BASE_URL = os.getenv("LLM_BASE_URL")
MODEL = os.getenv("LLM_MAIN_MODEL")


llm = ChatOpenAI(api_key=OPENAI_SECRET_KEY, base_url=BASE_URL, model=MODEL)
whisper_model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")
graph = StateGraph(State)
                          

media_fetch_retry = RetryPolicy(max_attempts=4, retry_on=media_fetch_retry)
# NODES
graph.add_node("Researcher", partial(researcher, llm=llm))
graph.add_node("Clips Checker", clip_amount_check)
graph.add_node("Youtube Fetcher", Youtube_Fetcher, retry_policy=media_fetch_retry)
graph.add_node("Twitch Fetcher", Twitch_Fetcher, retry_policy=media_fetch_retry)
graph.add_node("Download Videos", downloader)
graph.add_node("Transcribe Videos", partial(transcriber, model=whisper_model))
graph.add_node("Analyze Audio", audio_analyzer)
graph.add_node("Moment Picker", partial(moment_picker, llm=llm))
graph.add_node("Video Editor", edit_video)

# EDGES

# MEDIA FETCHERS
graph.add_edge(START, "Youtube Fetcher")
graph.add_edge(START, "Twitch Fetcher")
graph.add_edge(["Youtube Fetcher", "Twitch Fetcher"], "Researcher")

# DOWNLOADING AND TRANSCRIBING
graph.add_edge("Researcher", "Download Videos")
graph.add_conditional_edges("Download Videos", run_transcriber_and_audio_analyzer, ["Transcribe Videos", "Analyze Audio", "Researcher", END])
graph.add_edge(["Transcribe Videos", "Analyze Audio"], "Moment Picker")
graph.add_edge("Moment Picker", "Video Editor")
graph.add_edge("Video Editor", END)

app = graph.compile()

def build_start_state() -> dict:

    return {
        
        "youtube_data": {},
        "twitch_data": {},

        "Research": {"candidates": []},
        "Research_Attempts": 0,

        "Clips": [],
        "Clips_Already_Attempted": [],
        "Total_Clips": 3,

    }

if __name__ == "__main__":

    setup_logging()
    start_state = build_start_state()
    final_state = app.invoke(start_state)
    with open("research.json", "w", encoding="utf-8") as f:
        json.dump(final_state["Research"], f, ensure_ascii=False, indent=4)

