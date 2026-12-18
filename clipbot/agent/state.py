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
    moment_reason: NotRequired[str]

class State(TypedDict):

    Youtube_Data: dict
    Twitch_Data: dict

    Research: dict

    Clips: list[Clip]
    Total_Clips: int
    Clips_Needed: int
