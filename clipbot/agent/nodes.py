# REGULAR
import json
import sys
import os
import logging
logger = logging.getLogger(__file__)
from dotenv import load_dotenv
load_dotenv()
BASE_URL = os.getenv("LLM_BASE_URL")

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
from clipbot.tools.audio_loudness import audio_loudness_per_second

# PROMPTS
from clipbot.prompts.researcher import RESEARCHER_SYSTEM_PROMPT
from clipbot.prompts.moment_picker import MOMENT_PICKER_PROMPT

# OUTPUT SCHEMAS
from clipbot.agent.schemas import ResearchOutput, Moment

# LANGGRAPH/LANGCHAIN
from langgraph.graph import START, END
from langgraph.types import Send
from langchain_openai import ChatOpenAI
from langchain_openai.chat_models.base import OpenAIConnectionError


# WHISPER
from faster_whisper import WhisperModel

# STATE
from clipbot.agent.state import State, Clip

# HELPER
from clipbot.agent.helper import format_transcript, format_heatmap, get_metadata, format_metadata

def Youtube_Fetcher(state: State):

    print(f"Extracting youtube data...")
    youtube_data = {}
    for channel_id, youtuber_name in YoutubeAllowDict.items():
        youtube_data[channel_id] = {"Name": youtuber_name, "Videos": []}
        vids = fetch_youtube_videos(channel_id=channel_id)
        for vid in vids:
            vid["Comments"] = get_top_comments(video_id=vid["id"])
            youtube_data[channel_id]["Videos"].append(vid)

    return {
        "youtube_data": youtube_data, 
    }

def Twitch_Fetcher(state: State):

    print(f"Extracting twitch data...")
    twitch_data = {}
    for login, display_name in TwitchAllowDict.items():
        twitch_data[login] = {
            "Name": display_name,
            "Clips": fetch_twitch_clips(broadcaster_login=login),
        }

    return {
        "twitch_data": twitch_data,
    }

def researcher(state: State, *, llm: ChatOpenAI) -> dict:

    media = {
        "youtube": state["youtube_data"],
        "twitch": state["twitch_data"]
    }
    try:
        structured_llm = llm.with_structured_output(
            schema=ResearchOutput,
            method="json_schema"
        )
    except OpenAIConnectionError as e:
        logger.exception("[!] Local LLM isn't running on the server %s: %s", BASE_URL, e)
        sys.exit(1)

    reply = structured_llm.invoke([
        {'role': 'system', 'content': RESEARCHER_SYSTEM_PROMPT},
        {'role': 'user', 'content': json.dumps(media)}
    ])

    return {
        "Research": reply.model_dump()
    }

def clip_amount_check(state: State):

    if len(state["Clips"]) < state["Total_Clips"]:
        return "Researcher"
    return "Download Videos"


def downloader(state: State) -> dict:

    download_errors: dict[str, str] = {}
    clips: list[Clip] = []
    attempted: list[str] = []

    if len(state["Clips"]) < state["Total_Clips"]:
        for candidate in state["Research"]["candidates"]:
            url = candidate["url"]
            upload_id = candidate['upload_id']
            source = candidate['source']
            if url in state["Clips_Already_Attempted"]:
                continue
            attempted.append(url)
            try:
                vid_data = download_video(url=url)
                if source == "youtube":
                    metadata = get_metadata(upload_id=upload_id, source=source, state=state)
                else:
                    metadata = {}
            except (DownloadError, FileNotFoundError) as exc:
                download_errors[url] = str(exc)
                continue

            clips.append(Clip(
                url         = url,
                source      = candidate["source"],
                path        = str(vid_data["Video Path"]),
                duration    = vid_data["duration"],
                heatmap     = vid_data["heatmap"],
                metadata    = metadata
            ))

            if len(clips) == state["Total_Clips"]:
                break
            

    return {
        "Clips": state.get("Clips", []) + clips,
        "Clips_Already_Attempted": attempted,
        "Download_Errors": state.get("Download_Errors", {}) | download_errors
    }

def transcriber(state: State, *, model: WhisperModel) -> dict:

    transcribed_clips: list[Clip] = []
    for clip in state["Clips"]:
        if "transcript" in clip:
            transcribed_clips.append(clip)
            continue
        video_path = clip.get("path")
        transcript = transcribe(video_path=video_path, model=model)
        transcribed_clips.append({
            **clip,
            "transcript": transcript
        })

    return {
        "Clips": transcribed_clips,
    }

def audio_analyzer(clip: dict):

    url = clip['url']
    path = clip['path']
    result = audio_loudness_per_second(video_path=path)
    loudest_moments = sorted(result, key=lambda r: r["db"], reverse=True)

    return {
        "Audio_Data": {url: loudest_moments}
    }
        
def run_transcriber_and_audio_analyzer(state: State) -> list[Send]:
    if len(state["Clips"]) < state["Total_Clips"]:
        return "Researcher"
    if not state["Clips"]:
        return END
    return [
        Send("Transcribe Videos", state),
    ] + [
        Send("Analyze Audio", clip) for clip in state["Clips"]
    ]

def moment_picker(state: State, *, llm: ChatOpenAI, TARGET_LENGTH: int = 30) -> dict:

    clips = []
    structured_llm = llm.with_structured_output(
        schema=Moment,
        method="json_schema"
    )

    for clip in state["Clips"]:

        if clip["duration"] <= TARGET_LENGTH:
            clips.append({
                **clip,
                'cut_start': 0.0,
                'cut_end': clip['duration']
            })
        else:

            transcript  = format_transcript(clip=clip)
            heatmap     = format_heatmap(heatmap=clip["heatmap"])
            metadata    = format_metadata(metadata=clip.get('metadata'))

            user_prompt = f"""
                Title: {clip['url']}
                Duration: {clip['duration']}s

                Heatmap (start-end: value): 
                {heatmap}

                Transcript: 
                {transcript}

                Metadata:
                {metadata}
            """

            messages = [
                {'role': 'system', 'content': MOMENT_PICKER_PROMPT},
                {'role': 'user', 'content': user_prompt}
            ]

            reply = structured_llm.invoke(messages).model_dump()

            clips.append({
                **clip,
                'cut_start': reply['cut_start'],
                'cut_end': reply['cut_end'],
                'moment_reason': reply['reason']
            })

    return {
        "Clips": clips
    }
