from pydantic import BaseModel, Field
from typing import Literal, Annotated

class Candidate(BaseModel):
    source: Literal["youtube", "twitch"]                = Field(description="where the clip came from")
    title:  str                                         = Field(description="the title from the input")
    url:    str                                         = Field(description="the URL from the input")
    upload_id: str                                      = Field(description="upload id of the clip")
    reason: list[Annotated[str, Field(max_length=200)]] = Field(min_length=3, max_length=3, description=    
                                                            "An array of 3 short strings, with one complete sentence per item. "
                                                            "Describe what the supplied metadata suggests, why the candidate is worth checking, "
                                                            "and explain what the clip is about"
                                                        )

class ResearchOutput(BaseModel):
    candidates: list[Candidate]

class Moment(BaseModel):
    cut_start:  float                                       = Field(description="timstamp at the start of the clip")
    cut_end:    float                                       = Field(description="timestamp at end of the clip")
    found_moment: bool                                      = Field(description="whether the llm finds a moment or not.")
    summary:    list[Annotated[str, Field(max_length=200)]] = Field(min_length=1, max_length=5, description=
                                                                    "An array of up to 5 strings, with at least one complete sentence per item. " \
                                                                    "Give a summary for the entire clip. Also explain how that specific " \
                                                                    "moment deems the best clip out of the entire video. This summary will " \
                                                                    "be made to create the caption, so make sure the context of the video is " \
                                                                    "explained as well as the context of the video. Make sure each element in " \
                                                                    "the array is a complete sentence. If you can't find a suitable clip then " \
                                                                    "just write in the first index that you were unable to identify a suitable" \
                                                                    "clip and set the 'found_moment' key to False. If you do find a moment then make " \
                                                                    "'found_moment' = True"
                                                                )
