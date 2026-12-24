from typing import List

from pydantic import BaseModel, Field


class ArchetypeGenerateRequest(BaseModel):
    n_per_archetype: int = Field(default=3, ge=1, le=10)
    n_actions: int = Field(default=4, ge=2, le=8)


class ArchetypeGenerateResponse(BaseModel):
    created: int
    user_ids: List[int]
    message: str