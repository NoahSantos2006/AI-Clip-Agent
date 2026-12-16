# REGULAR
from typing import Literal, TypedDict
import json

# CONFIG
from clipbot.config import YoutubeAllowDict, TwitchAllowDict

# MEDIA FETCHERS
from clipbot.tools.media_fetchers.twitch import (
    get_app_token, helix_get, get_user_ids, 
    fetch_twitch_clips, normalize_twitch_clip,
    get_top_games, get_top_streams
)
from clipbot.tools.media_fetchers.youtube import (
    get_uploads_id, list_recent_video_ids,
    get_videos, get_top_comments, fetch_youtube_videos,
    fetch_trending_youtube_channels
)

# PROMPTS
from clipbot.prompts.researcher import RESEARCHER_SYSTEM_PROMPT

# LANGGRAPH
from langgraph.graph import START, END

class State(TypedDict):
    Youtube_Progress: Literal['pending', 'finished']
    Youtube_Data: dict
    Youtube_Data_Attempts: int
    Twitch_Progress: Literal['pending', 'finished']
    Twitch_Data: dict
    Twitch_Data_Attempts: int
    Research: dict

def Youtube_Fetcher(state: State):

    if state["Youtube_Progress"] != "pending":
        return {} # update zero fields

    print(f"Extracting youtube data... (Attempt {state['Youtube_Data_Attempts']})")
    youtube_data = {}
    for channel_id, youtuber_name in YoutubeAllowDict.items():
        youtube_data[channel_id] = {"Name": youtuber_name, "Videos": []}
        vids = fetch_youtube_videos(channel_id=channel_id)
        for vid in vids:
            vid["Comments"] = get_top_comments(video_id=vid["id"])
            youtube_data[channel_id]["Videos"].append(vid)

    return {
        "Youtube_Data": youtube_data, 
        "Youtube_Progress": "finished",
        "Youtube_Data_Attempts": state["Youtube_Data_Attempts"] + 1
    }

def Twitch_Fetcher(state: State):

    if state["Twitch_Progress"] != "pending":
        return {} # update zero fields
    try:
        print(f"Extracting twitch data... (Attempt {state['Twitch_Data_Attempts']})")
        twitch_data = {}
        for login, display_name in TwitchAllowDict.items():
            twitch_data[login] = {
                "Name": display_name,
                "Clips": fetch_twitch_clips(broadcaster_login=login),
            }
    except Exception as e:
        print(f"[!]: {e}")
        return {
            "Twitch_Data_Attempts": state["Twitch_Data_Attempts"] + 1
        }

    return {
        "Twitch_Data": twitch_data,
        "Twitch_Progress": "finished",
        "Twitch_Data_Attempts": state["Twitch_Data_Attempts"] + 1
    }

def check_media(state: State) -> str:
    
    if state["Youtube_Progress"] == "pending":
        if state["Youtube_Data_Attempts"] > 5:
            return END
        return "Youtube Fetcher"
    
    if state["Twitch_Progress"] == "pending":
        if state["Twitch_Data_Attempts"] > 5:
            return END
        return "Twitch Fetcher"

    return "Researcher"

def researcher(state: State, *, llm) -> dict:

    media = {
        "youtube": state["Youtube_Data"],
        "Twitch": state["Twitch_Data"]
    }

    reply = llm.invoke([
        {'role': 'system', 'content': RESEARCHER_SYSTEM_PROMPT},
        {'role': 'user', 'content': json.dumps(media)}
    ])

    return {
        "Research": json.loads(reply.content)
    }
