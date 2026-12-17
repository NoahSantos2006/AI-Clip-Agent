from pydantic import BaseModel, Field
from typing import Literal, Annotated

class Candidate(BaseModel):
    source: Literal["youtube", "twitch"]                = Field(description="where the clip came from")
    title:  str                                         = Field(description="the title from the input")
    url:    str                                         = Field(description="the URL from the input")
    reason: list[Annotated[str, Field(max_length=200)]] = Field(min_length=3, max_length=3, description=    
                                                            "An array of 3 short strings, with one complete sentence per item. "
                                                            "Describe what the supplied metadata suggests, why the candidate is worth checking, "
                                                            "and explain what the clip is about"
                                                        )

class ResearchOutput(BaseModel):
    candidates: list[Candidate]