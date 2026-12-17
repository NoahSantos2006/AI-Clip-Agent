# REGULAR
from dotenv import load_dotenv
from functools import partial
import os
import json

# LANGGRAPH
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.types import RetryPolicy

# WHISPER
from faster_whisper import WhisperModel

# NODES
from clipbot.agent.nodes import (
    State, Youtube_Fetcher, Twitch_Fetcher, 
    researcher, downloader, after_transcribe,
    transcriber, after_twitch, after_youtube,
    after_download, mark_done
)

load_dotenv()

OPENAI_SECRET_KEY = os.getenv("OPENAI_SECRET_KEY")
BASE_URL = os.getenv("LLM_BASE_URL")
MODEL = os.getenv("LLM_MAIN_MODEL")


llm = ChatOpenAI(api_key=OPENAI_SECRET_KEY, base_url=BASE_URL, model=MODEL)
whisper_model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")
graph = StateGraph(State)

# NODES
graph.add_node("")
graph.add_node("Researcher", partial(researcher, llm=llm))
graph.add_node("Youtube Fetcher", Youtube_Fetcher, retry_policy=fetch)
graph.add_node("Twitch Fetcher", Twitch_Fetcher)
graph.add_node("Download Videos", downloader)
graph.add_node("Transcribe Videos", partial(transcriber, model=whisper_model))

# EDGES

# MEDIA FETCHERS
graph.add_edge(START, "Youtube Fetcher")
graph.add_edge(START, "Twitch Fetcher")
graph.add_conditional_edges("Youtube Fetcher", after_youtube)
graph.add_conditional_edges("Twitch Fetcher", after_twitch)
graph.add_edge(["Youtube Fetcher", "Twitch Fetcher"], "Researcher")

# DOWNLOADING AND TRANSCRIBING
graph.add_edge("Researcher", "Download Videos")
graph.add_conditional_edges("Download Videos", after_download)
graph.add_edge("Transcribe Videos", END)

app = graph.compile()

def build_start_state() -> dict:

    return {
        "Youtube_Progress": 'pending',
        "Youtube_Data": {},
        "Youtube_Data_Attempts": 1,

        "Twitch_Progress": 'pending',
        "Twitch_Data": {},
        "Twitch_Data_Attempts": 1,

        "Research": {"candidates": []},

        "Clips": [],
        "Total_Clips": 3,
        "Clips_Needed": 3,
        "Download_Errors": {},

        "Transcribe_Progress": 'pending',
        "Transcribe_Errors": {}

    }

if __name__ == "__main__":

    start_state = build_start_state()
    final_state = app.invoke(start_state)
    with open("research.json", "w", encoding="utf-8") as f:
        json.dump(final_state["Research"], f, ensure_ascii=False, indent=4)

