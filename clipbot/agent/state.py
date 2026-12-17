from typing import TypedDict, Literal, NotRequired
from pathlib import Path

class HeatBucket(TypedDict):
    start_time: float
    end_time: float
    value: float

class Clip(TypedDict):
    url: str
    source: Literal["youtube", "twitch"]
    path: str
    duration: float
    cut_start: NotRequired[float]
    cut_end: NotRequired[float]
    heatmap: list[HeatBucket] | None
    transcript: NotRequired[list[dict]]

class State(TypedDict):

    Youtube_Progress: Literal['pending', 'finished']
    Youtube_Data: dict
    Youtube_Data_Attempts: int

    Twitch_Progress: Literal['pending', 'finished']
    Twitch_Data: dict
    Twitch_Data_Attempts: int

    Research: dict

    Clips: list[Clip]
    Total_Clips: int
    Clips_Needed: int
    Download_Errors: dict[str, str]

    Transcribe_Progress: Literal['pending', 'finished']
    Transcribe_Errors: dict[str, str]

    Clip_Paths: list[Path]