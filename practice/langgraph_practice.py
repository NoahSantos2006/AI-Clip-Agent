from typing import TypedDict
from openai import OpenAI
from dotenv import load_dotenv
from pydantic import BaseModel, Field
import os

from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END

load_dotenv()

OPENAI_SECRET_KEY = os.getenv("OPENAI_SECRET_KEY")
BASE_URL = os.getenv("QWEN3_8B_BASE_URL")

class Review(BaseModel):
    feedback: str = Field(description="Two sentences on what to fix, empty if approved")
    approved: bool = Field(description="Whether the caption meets the criteria")

class State(TypedDict):
    topic: str
    caption: str
    approved: bool
    feedback: str
    attempts: int

def writer(state: State) -> dict:
    if state["feedback"]:
        prompt =    f"""
                        This is the old caption: {state["caption"]}. This is the feedback you are given: {state['feedback']}. 
                        Create a new caption listening to the feedback. Make it one sentence long and add whatever hashtags you 
                        think fit (5 hashtags max). Reply with only the caption. /no_think
                    """
    else: 
        prompt =    f"""
                        Create a TikTok caption about {state["topic"]}. Make it one sentence long and add whatever hashtags you think 
                        fit (5 hashtags max). Reply with only the caption. /no_think
                    """
    reply = llm.invoke(prompt)

    return {"caption": reply.content, "attempts": state["attempts"] + 1}

def critique(state: State) -> dict:
    prompt =    f"""
                    You are a strict TikTok caption judge. Do not rewrite the caption.

                    Caption: {state["caption"]}

                    Approve only if ALL are true: 
                        - sounds like a real person wrote it
                        - is one sentence
                        - has 5 hashtags or fewer
                        - no em-dashes
                        - caption starts with banana
                    
                    Otherwise set approved to false and give two sentences on what to fix. /no_think
                """
    review = reviewer.invoke(prompt)

    return {"feedback": review.feedback, "approved": review.approved,}

def should_continue(state: State) -> str:
    if state["approved"] or state["attempts"] >= 3: 
        return END
    return "writer"

llm = ChatOpenAI(base_url=BASE_URL, api_key=OPENAI_SECRET_KEY, model="qwen3-8b")
reviewer = llm.with_structured_output(Review, method="json_schema")

graph = StateGraph(State)
graph.add_node("writer", writer)
graph.add_node("critic", critique)
graph.add_edge(START, "writer")
graph.add_edge("writer", "critic")
graph.add_conditional_edges("critic", should_continue)
app = graph.compile()

start_state = {
        "topic": "Speed reacting to a jump scare", 
        "caption": "",
        "approved": False,
        "feedback": "", 
        "attempts": 0
    }

final_state = app.invoke(start_state)

for k, v in final_state.items():

    print(f"{k}: {v}")