from typing import TypedDict
from openai import OpenAI
from dotenv import load_dotenv
from pydantic import BaseModel, Field
import os
import json

from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END

load_dotenv()

def get_clip_views(clip_id: str) -> int:

    clips = {"abc123": 48200, "xyz789": 1200}

    if clip_id in clips: return clips[clip_id]
    else: return -1

def get_clip_duration(clip_id: str) -> int:

    clips = {"abc123": 20, "xyz789": 30}

    if clip_id in clips: return clips[clip_id]
    else: return -1

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_clip_views",
            "description": "Look up the view count for a clip by its ID",
            "parameters": {
                "type": "object",
                "properties": {"clip_id": {"type": "string", "description": "The ID of the clip to look up."}},
                "required": ["clip_id"]
            }
        }
    }, 
    {
        "type": "function",
            "function": {
                "name": "get_clip_duration",
                "description": "Look up the clip duration by its ID",
                "parameters": {
                    "type": "object",
                    "properties": {"clip_id": {"type": "string", "description": "The ID of the clip to look up."}},
                    "required": ["clip_id"]
            }
        }
    }
]
tool_functions = {
    'get_clip_views': get_clip_views,
    'get_clip_duration': get_clip_duration
}

OPENAI_SECRET_KEY = os.getenv("OPENAI_SECRET_KEY")
BASE_URL = os.getenv("LLM_BASE_URL")
MODEL = os.getenv("LLM_MAIN_MODEL")

client = OpenAI(api_key=OPENAI_SECRET_KEY, base_url=BASE_URL)

system_content = (
    "Use upbeat plain text without Markdown or asterisks.\n"
    "For get_clip_views: If the result is -1, say you couldn't find the clip. "
    "Otherwise, report the result as a view count.\n"
    "For get_clip_duration: Report the result as a duration in seconds."
)

messages = [
    {'role': 'system', 'content': system_content},
    {'role': 'user', 'content': "How long is clip abc124?"}
]
resp = client.chat.completions.create(model=MODEL, tools=tools, messages=messages)

msg = resp.choices[0].message               # Keep the message so that we can use it for context     
call = msg.tool_calls[0]                    # If we need to use a tool we get it here
print(msg)
args = json.loads(call.function.arguments)  # load the arguments the llm collected
fn = tool_functions[call.function.name]     # create the function with the function name the llm collected
result = fn(**args)                         # call and store the function

messages.append(msg)                        # add the previous message to the context
messages.append({                           # store the result in context with the tool_call.id
    "role": 'tool',
    'tool_call_id': call.id,
    'content': str(result)
})

resp2 = client.chat.completions.create(model=MODEL, tools=tools, messages=messages)
print(resp2.choices[0].message.content)
