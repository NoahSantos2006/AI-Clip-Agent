# REGULAR
import json
import sys
import os
import logging
import subprocess
from pathlib import Path
logger = logging.getLogger(__file__)
from dotenv import load_dotenv
load_dotenv()
BASE_URL = os.getenv("LLM_BASE_URL")

# CONFIG
from clipbot.config import YoutubeAllowDict, TwitchAllowDict, RENDER_DIR

# TOOLS
from clipbot.tools.media_fetchers.twitch import (
    fetch_twitch_clips 
)
from clipbot.tools.media_fetchers.youtube import (
    get_top_comments, fetch_youtube_videos,
)
from clipbot.tools.clip_media import download_video, transcribe, DownloadError
from clipbot.tools.audio_loudness import audio_loudness_per_second
from clipbot.tools.render import make_ass, render_clip
from clipbot.tools.caption_detect import has_burned_captions, caption_evidence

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
from clipbot.agent.helper import (
    format_transcript, format_heatmap, 
    get_metadata, format_metadata,
)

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
        "youtube":                  state["youtube_data"],
        "twitch":                   state["twitch_data"],
        "Already Attempted URLS":   state["Clips_Already_Attempted"]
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
        "Research": reply.model_dump(),
        "Research_Attempts": state["Research_Attempts"] + 1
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
            except (DownloadError, FileNotFoundError) as exc:
                download_errors[url] = str(exc)
                continue

            if source == "youtube": metadata = get_metadata(upload_id=upload_id, source=source, state=state)
            else: metadata = {}

            clips.append(Clip(
                url         = url,
                source      = candidate["source"],
                path        = str(vid_data["Video Path"]),
                duration    = vid_data["duration"],
                heatmap     = vid_data["heatmap"],
                metadata    = metadata
            ))

            if len(state["Clips"]) + len(clips) == state["Total_Clips"]:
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
        
def run_transcriber_and_audio_analyzer(state: State, RESEARCH_ATTEMPTS_CAP: int = 3) -> list[Send]:

    if len(state["Clips"]) >= state["Total_Clips"]:
        return [
            Send("Transcribe Videos", state),
        ] + [
            Send("Analyze Audio", clip) for clip in state["Clips"]
        ]
    
    if len(state["Clips"]) < state["Total_Clips"] and state["Research_Attempts"] < RESEARCH_ATTEMPTS_CAP:
        return "Researcher"
    
    if len(state["Clips"]) > 0:
        return [
            Send("Transcribe Videos", state),
        ] + [
            Send("Analyze Audio", clip) for clip in state["Clips"]
        ]
    else:
        return END

def moment_picker(state: State, *, llm: ChatOpenAI, TARGET_LENGTH: int = 30) -> dict:

    clips = []
    structured_llm = llm.with_structured_output(
        schema=Moment,
        method="json_schema"
    )

    for clip in state["Clips"]:

        logger.info("Picking a moment for %s...", clip["path"])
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

        try:
            reply = structured_llm.invoke(messages).model_dump()
        except OpenAIConnectionError as e:
                logger.exception("[!] Local LLM isn't running on the server %s: %s", BASE_URL, e)
                sys.exit(1)

        clips.append({
            **clip,
            'cut_start':    reply['cut_start'],
            'cut_end':      reply['cut_end'],
            'summary':      reply['summary']
        })

    return {
        "Clips": clips
    }

def edit_video(state: State) -> dict:

    clips = []
    for clip in state["Clips"]:

        transcript  = clip.get("transcript")
        cut_start   = clip["cut_start"]
        cut_end     = clip["cut_end"]
        clip_path   = Path(clip["path"])
        ass_path    = None
    
        burned = False
        if transcript:
            try:
                logger.info("Finding evidence for %s", clip_path)
                evidence = caption_evidence(
                    video_path      =   clip_path,
                    transcript      =   transcript,
                    cut_start       =   cut_start,
                    cut_end         =   cut_end,
                    bottom_fraction =   1.0
                )
                burned = has_burned_captions(evidence=evidence)
            except Exception as exc:
                logger.warning("OCR failed on %s, adding captions anyway: %s", clip_path, exc)

            if not burned:
                try: 
                    ass_path = RENDER_DIR / f"{clip_path.stem}_{cut_start}-{cut_end}.ass"
                    logger.info("Creating captions for %s.", ass_path)
                    ass_path = make_ass(
                        transcript  =   transcript,
                        cut_start   =   cut_start,
                        cut_end     =   cut_end,
                        ass_path    =   ass_path
                    )
                except (KeyError, OSError) as exc:
                    logger.warning("[!] make_ass didn't work for %s: %s", clip_path, exc)
                    ass_path = None

        rendered_clip_path = RENDER_DIR / f"{clip_path.stem}_{cut_start}-{cut_end}.mp4"
        try:
            logger.info("Rendering the clip for %s", rendered_clip_path)
            rendered_clip_path = render_clip(
                video_path  =   clip_path,
                cut_start   =   cut_start,
                cut_end     =   cut_end,
                output_path =   rendered_clip_path,
                ass_path    =   ass_path
            )
        except subprocess.CalledProcessError as exc:

            try:
                logger.warning("NVENC failed for %s, retrying on CPU", clip_path)
                rendered_clip_path = render_clip(
                    video_path  =clip_path,
                    cut_start   =cut_start,
                    cut_end     =cut_end,
                    output_path =rendered_clip_path,
                    ass_path    =ass_path,
                    encoder     ="libx264" # try it with cpu encoder
                )
            except Exception as exc1:
                logger.warning("x264 failed for %s: %s", clip_path, exc1)
                continue

        
        except (FileNotFoundError, ValueError) as exc:
            logger.exception("[!] render_clip failed on %s: %s", clip_path, exc)
            continue

        clips.append({
            **clip,
            "output_path":      str(rendered_clip_path),
            "ass_path":         str(ass_path),
            'burned_captions':  burned
        })

    if not clips:
        raise RuntimeError(f"[!] Editor failedo n all {len(state["Clips"])} clips")

    return {
        "Clips": clips
    }

