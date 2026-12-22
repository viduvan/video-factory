from __future__ import annotations
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

SceneType = Literal["hook", "title", "cards", "rings", "timeline", "stairs", "hub", "chart", "compare", "quote", "closing",
                    "dateline", "map", "figure", "document", "chain", "archive"]


class MScene(BaseModel):
    type: SceneType
    narration: str
    data: dict[str, Any] = Field(default_factory=dict)
    hold: float = 0.0                 # extra seconds after the narration


class MotionScript(BaseModel):
    title: str
    header: str = ""                  # small label top-left from scene 2 on
    style: Optional[str] = None       # overrides project style
    captions: bool = False            # word-by-word karaoke captions burned into the video
    sfx: bool = False                 # procedural SFX on reveals / scene changes
    scenes: list[MScene]
