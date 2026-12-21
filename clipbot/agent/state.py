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
    ass_path: NotRequired[str]
    duration: float
    cut_start: NotRequired[float]
    cut_end: NotRequired[float]
    heatmap: list[HeatBucket] | None
    transcript: NotRequired[list[dict]]
    summary: NotRequired[list[str]]
    metadata: dict
    output_path: NotRequired[str]
    burned_captions: NotRequired[bool]


class State(TypedDict):

    youtube_data: dict
    twitch_data: dict

    Research: dict
    Research_Attempts: int

    Clips: list[Clip]
    Clips_Already_Attempted: Annotated[list[str], operator.add]
    Total_Clips: int
    Audio_Data: Annotated[dict[str, list[dict]], operator.or_]
