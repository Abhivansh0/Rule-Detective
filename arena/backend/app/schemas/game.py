from typing import Annotated
from pydantic import BaseModel, Field

class GameCreate(BaseModel):
    tier: int = Field(..., ge=1, le=4)
class SequenceCheck(BaseModel):
    sequence: list[Annotated[int, Field(ge=0, le=99)]] = Field(...,min_length=1, max_length=8)
class GameSubmission(BaseModel):
    code: str = Field(..., min_length=1)