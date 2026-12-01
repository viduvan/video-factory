"""scenes.json – the single source of truth for a documentary short."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class Text(BaseModel):
    text: str                       # Vietnamese
    en: Optional[str] = None        # translation (filled by LLM step or by hand)
    at: float = 0.3                 # seconds after scene start


class Dialog(Text):
    role: str
    dub: bool = True                # True: TTS replaces the clip voice; False: keep Veo's own voice


class OnScreen(BaseModel):
    text: str
    en: Optional[str] = None
    at: float = 0.4
    dur: Optional[float] = None     # default: until scene end


class Scene(BaseModel):
    id: str
    clip: Optional[str] = None      # path; default <clips_dir>/<id>.mp4
    veo_prompt: str = ""
    bible: list[str] = Field(default_factory=list)
    trim: Optional[tuple[float, float]] = None
    transition: Optional[str] = None    # "fade:0.8", "fadeblack:1.0", "cut"
    mood: str = "neutral"
    narration: list[Text] = Field(default_factory=list)
    dialog: list[Dialog] = Field(default_factory=list)
    onscreen: list[OnScreen] = Field(default_factory=list)


class Bible(BaseModel):
    characters: dict[str, str] = Field(default_factory=dict)   # id -> fixed visual description
    places: dict[str, str] = Field(default_factory=dict)
    style: str = ""
    voice_rule: str = "Nhân vật nói tiếng Việt, giọng Bắc Hà Nội."


class Script(BaseModel):
    title: str
    bible: Bible = Bible()
    scenes: list[Scene]

    def prompt_for(self, sc: Scene) -> str:
        parts = [sc.veo_prompt]
        parts += [self.bible.characters[b] for b in sc.bible if b in self.bible.characters]
        parts += [self.bible.places[b] for b in sc.bible if b in self.bible.places]
        if self.bible.style:
            parts.append(self.bible.style)
        if sc.dialog:
            parts.append(self.bible.voice_rule + " Lời thoại: " + " / ".join(f'{d.role}: "{d.text}"' for d in sc.dialog))
        return "\n".join(p for p in parts if p)
