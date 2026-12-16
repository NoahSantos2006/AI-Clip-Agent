# REGULAR
from dotenv import load_dotenv
from functools import partial
import os
import json

# LANGGRAPH
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END

# NODES
from clipbot.agent.nodes import State, Youtube_Fetcher, Twitch_Fetcher, researcher, check_media

load_dotenv()

OPENAI_SECRET_KEY = os.getenv("OPENAI_SECRET_KEY")
BASE_URL = os.getenv("LLM_BASE_URL")
MODEL = os.getenv("LLM_MAIN_MODEL")


llm = ChatOpenAI(api_key=OPENAI_SECRET_KEY, base_url=BASE_URL, model=MODEL)
graph = StateGraph(State)

graph.add_node("Researcher", partial(researcher, llm=llm))
graph.add_node("Youtube Fetcher", Youtube_Fetcher)
graph.add_node("Twitch Fetcher", Twitch_Fetcher)
graph.add_conditional_edges(START, check_media)
graph.add_conditional_edges("Youtube Fetcher", check_media)
graph.add_conditional_edges("Twitch Fetcher", check_media)
graph.add_edge("Researcher", END)
app = graph.compile()

start_state = {
    "Youtube_Progress": 'pending',
    "Youtube_Data": {},
    "Youtube_Data_Attempts": 1,
    "Twitch_Progress": 'pending',
    "Twitch_Data": {},
    "Twitch_Data_Attempts": 1,
    "Research": {"candidates": []}
}

final_state = app.invoke(start_state)
with open("research.json", "w", encoding="utf-8") as f:
    json.dump(final_state["Research"], f, ensure_ascii=False, indent=4)

