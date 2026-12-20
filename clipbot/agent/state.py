from typing import TypedDict, Literal, NotRequired, Annotated
from pathlib import Path
import operator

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
    metadata: dict

class State(TypedDict):

    youtube_data: dict
    twitch_data: dict

    Research: dict

    Clips: list[Clip]
    Clips_Already_Attempted: list[str]
    Total_Clips: int
    Audio_Data: Annotated[dict[str, list[dict]], operator.or_]
