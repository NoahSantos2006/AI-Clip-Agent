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
    else: return 0

tools = [{
    "type": "function",
    "function": {
        "name": "get_clip_views",
        "description": "Call this function when the user asks for the number of views for a certain clip_id.",
        "parameters": {
            "type": "object",
            "properties": {"clip_id": {"type": "string", "description": "This parameter is the clip_id of a certain clip."}},
            "required": ["clip_id"]
        }
    }
}]
tool_functions = {
    'get_clip_views': get_clip_views
}

OPENAI_SECRET_KEY = os.getenv("OPENAI_SECRET_KEY")
BASE_URL = os.getenv("LLM_BASE_URL")
MODEL = os.getenv("LLM_MAIN_MODEL")

client = OpenAI(api_key=OPENAI_SECRET_KEY, base_url=BASE_URL)

messages = [
    {'role': 'system', 'content': 'Respond in a short manner. /no_think'},
    {'role': 'user', 'content': "How many views does clip abc123 have?"}
]
resp = client.chat.completions.create(model=MODEL, tools=tools, messages=messages)

msg = resp.choices[0].message               # Keep the message so that we can use it for context     
call = msg.tool_calls[0]                    # If we need to use a tool we get it here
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
