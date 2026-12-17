# REGULAR
from typing import Literal, TypedDict
import json
from pathlib import Path
from pydantic import BaseModel

# CONFIG
from clipbot.config import YoutubeAllowDict, TwitchAllowDict

# MEDIA FETCHERS
from clipbot.tools.media_fetchers.twitch import (
    fetch_twitch_clips 
)
from clipbot.tools.media_fetchers.youtube import (
    get_top_comments, fetch_youtube_videos,
)
from clipbot.tools.clip_media import download_video, transcribe, DownloadError

# PROMPTS
from clipbot.prompts.researcher import RESEARCHER_SYSTEM_PROMPT

# OUTPUT SCHEMAS
from clipbot.agent.schemas import ResearchOutput

# LANGGRAPH/LANGCHAIN
from langgraph.graph import START, END
from langchain_openai import ChatOpenAI

# WHISPER
from faster_whisper import WhisperModel

# STATE
from clipbot.agent.state import State, Clip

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

def after_youtube(state: State):

    if state["Youtube_Progress"] == "pending":
        if state["Youtube_Data_Attempts"] > 5:
            return END
        return "Youtube Fetcher"
    return "Researcher"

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

def after_twitch(state: State):

    if state["Twitch_Progress"] == "pending":
        if state["Twitch_Data_Attempts"] > 5:
            return END
        return "Twitch Fetcher"
    return "Researcher"

def researcher(state: State, *, llm: ChatOpenAI) -> dict:

    media = {
        "youtube": state["Youtube_Data"],
        "twitch": state["Twitch_Data"]
    }

    structured_llm = llm.with_structured_output(
        schema=ResearchOutput,
        method="json_schema"
    )

    reply = structured_llm.invoke([
        {'role': 'system', 'content': RESEARCHER_SYSTEM_PROMPT},
        {'role': 'user', 'content': json.dumps(media)}
    ])

    return {
        "Research": reply.model_dump()
    }

def downloader(state: State) -> dict:

    download_errors: dict[str, str] = {}
    clips: list[Clip] = []
    needed = state["Clips_Needed"]

    if state["Clips_Needed"] > 0:
        for candidate in state["Research"]["candidates"]:
            url = candidate["url"]

            try:
                vid_data = download_video(url=url)
            except (DownloadError, FileNotFoundError) as exc:
                download_errors[url] = str(exc)
                continue

            clips.append(Clip(
                url = url,
                source = candidate["source"],
                path = str(vid_data["Video Path"]),
                duration = vid_data["duration"],
                heatmap = vid_data["heatmap"]
            ))
            
            needed -= 1
            if needed == 0:
                break
            

    return {
        "Clips": state.get("Clips", []) + clips,
        "Clips_Needed": needed,
        "Download_Errors": state.get("Download_Errors", {}) | download_errors
    }

def after_download(state: State):
    if state["Clips_Needed"] > 0:
        return "Download Videos"
    return "Transcribe Videos"

def transcriber(state: State, *, model: WhisperModel) -> dict:

    transcribed_clips: list[Clip] = []
    transcribed_errors: dict[str, str] = {}
    if state["Transcribe_Progress"] == "pending":
        for clip in state["Clips"]:
            if "transcript" in clip:
                transcribed_clips.append(clip)
                continue
            video_path = clip.get("path")
            try:
                transcript = transcribe(video_path=video_path, model=model)
            except Exception as e:
                transcribed_errors[video_path] = str(e)
                continue
            transcribed_clips.append({
                **clip,
                "transcript": transcript
            })

    return {
        "Clips": transcribed_clips,
        "Transcribe_Progress": "finished",
        "Transcribe_Errors": transcribed_errors
    }
