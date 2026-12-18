from pathlib import Path
import json
from dotenv import load_dotenv
import os

from clipbot.agent.nodes import moment_picker

from langchain_openai import ChatOpenAI

load_dotenv()
OPENAI_SECRET_KEY=os.getenv("OPENAI_SECRET_KEY")
LLM_BASE_URL=os.getenv("LLM_BASE_URL")
LLM_MAIN_MODEL=os.getenv("LLM_MAIN_MODEL")

STATE_AFTER_TRANSCRIBE_PATH = Path(__file__).resolve().parent / "fixtures" / "state_after_Transcribe Videos.json"

with open(STATE_AFTER_TRANSCRIBE_PATH, "r") as f:
    state = json.load(f)

llm = ChatOpenAI(api_key=OPENAI_SECRET_KEY, base_url=LLM_BASE_URL, model=LLM_MAIN_MODEL)

def test_moment_picker():

    resp = moment_picker(state, llm=llm)

    with open("moment_picker_response.json", "w", encoding="utf-8") as f:
        json.dump(resp, f, indent=4)

test_moment_picker()