"""project.yaml schema (pydantic). One file drives a whole video."""
from __future__ import annotations
from pathlib import Path
from typing import Literal, Optional
import yaml
from pydantic import BaseModel, Field


class VoiceCfg(BaseModel):
    provider: str = "dummy"            # one engine or a fallback chain: "gemini,vieneu" | "aistudio" | "vieneu" | "edge" | "dummy"
    voice: str = "default"
    style: str = ""                    # free-text style prompt (e.g. "giọng Bắc Hà Nội")
    speed: float = 1.0
    extra: dict = Field(default_factory=dict)


class TTSCfg(BaseModel):
    narrator: VoiceCfg = VoiceCfg()
    cast: dict[str, VoiceCfg] = Field(default_factory=dict)   # role -> voice
    concurrency: int = 4
    max_retries: int = 2


class AudioCfg(BaseModel):
    loudness_lufs: float = -16.0
    pause_sentence: float = 0.35
    pause_paragraph: float = 0.8
    pause_chapter: float = 2.0


class MusicCfg(BaseModel):
    enabled: bool = True
    generator: Literal["pool", "stableaudio", "acestep", "dummy"] = "pool"     # pool = files in `pool`; stableaudio (<=120 s/track) | acestep = local generation
    mood: str = "story"                                         # key of core.gen.MOOD_PROMPTS or free text
    mood_extra: str = ""
    track_len: float = 150.0
    pool: list[str] = Field(default_factory=list)   # glob patterns
    gain_db: float = -14.0                          # level when nobody speaks
    duck_db: float = -10.0                          # extra attenuation under voice
    crossfade: float = 3.0


class SubsCfg(BaseModel):
    srt: bool = True
    burn: bool = False
    translate_to: list[str] = Field(default_factory=list)   # e.g. ["en"]
    font: str = "DejaVu Sans"
    size: int = 30
    narr_color: str = "&H0000E6FF"   # ASS BGR, yellow
    dial_color: str = "&H00FFFFFF"
    max_chars: int = 84


class BrandCfg(BaseModel):
    watermark_text: list[str] = Field(default_factory=list)   # ["ChimSe", "@kentv2194"]
    watermark_opacity: float = 0.45
    intro: Optional[str] = None
    outro: Optional[str] = None


class VideoCfg(BaseModel):
    width: int = 1920
    height: int = 1080
    fps: int = 24
    crf: int = 20
    preset: str = "veryfast"


class PublishCfg(BaseModel):
    title: str = ""
    description_header: str = ""
    tags: list[str] = Field(default_factory=list)
    hashtags: list[str] = Field(default_factory=list)
    language: str = "vi"
    ai_disclosure: bool = True


class StoryCfg(BaseModel):
    source: str                                     # txt / md / docx(later) path
    preset: str = "doc-truyen"
    chunk_chars: int = 600
    chapter_regex: str = r"^(Chương|CHƯƠNG|Chapter|Phần|PHẦN)\s+[\w\dIVXLC]+.*$"
    visual_mode: Literal["loop", "kenburns", "color"] = "loop"
    visual_pool: list[str] = Field(default_factory=list)
    change_every: float = 90.0
    cast_with_llm: bool = False
    pron: dict[str, str] = Field(default_factory=dict)
    image_engine: Literal["none", "flux2klein", "flux", "dummy"] = "none"    # illustrator agent (kenburns per chapter)
    image_style: str = "cinematic digital painting, soft light, rich detail, no text, no watermark"       # custom pronunciations: "ĐKNT": "Đông Kinh Nghĩa Thục"


class DocuCfg(BaseModel):
    scenes: str = "scenes.json"
    clips_dir: str = "clips"
    default_transition: str = "fade:0.8"
    replace_dialog_audio: bool = True               # mute WHOLE original clip audio when a scene has dubbed dialog
    clip_provider: str = "file"                     # file | veo (adapter, engine TBD)
    music_moods: dict[str, list[str]] = Field(default_factory=dict)   # mood -> glob patterns
    duck_clip_db: float = -16.0                     # original clip audio under narration
    langs: list[str] = Field(default_factory=lambda: ["vi"])         # subtitle versions to burn
    topic: str = ""
    sources: list[str] = Field(default_factory=list)                 # research notes (txt/md) for the research agent
    target_scenes: int = 30


class LLMCfg(BaseModel):
    provider: Literal["ollama", "none"] = "ollama"
    model: str = "qwen3:8b"                 # đo 29/12/2026: đoán vai đúng ngang 14B, nhanh gần gấp đôi
    host: str = "http://127.0.0.1:11434"
    num_ctx: int = 8192


class MotionCfg(BaseModel):
    script: str = "motion.json"
    style: str = "edu-navy"            # see vf/motion/styles/*.md
    fps: int = 30
    watermark: bool = False
    lead_first: float = 1.4
    lead: float = 0.5
    tail: float = 0.7
    tail_last: float = 2.8


class PuppetCfg(BaseModel):
    """Hoạt hình nhân vật 2D (engine 2d-long-form + bộ Việt Nam trong vf/puppet)."""
    script: str = "script.txt"         # one paragraph per line, "# " = chapter note (not read aloud)
    story: str = "story.json"          # shots, see claude-config/skills/phim-su-2d
    sources: str = "sources.md"
    res: Literal[720, 1080] = 1080
    jobs: int = 0                      # 0 = CPU cores - 2
    mood: str = "calm"                 # built-in music when music.generator = pool and pool is empty


class Project(BaseModel):
    name: str
    type: Literal["story", "docu", "motion", "puppet", "footage"]
    out_dir: str = "out"
    tts: TTSCfg = TTSCfg()
    audio: AudioCfg = AudioCfg()
    music: MusicCfg = MusicCfg()
    subs: SubsCfg = SubsCfg()
    brand: BrandCfg = BrandCfg()
    video: VideoCfg = VideoCfg()
    publish: PublishCfg = PublishCfg()
    llm: LLMCfg = LLMCfg()
    story: Optional[StoryCfg] = None
    docu: Optional[DocuCfg] = None
    motion: Optional[MotionCfg] = None
    puppet: Optional[PuppetCfg] = None

    # resolved at load time
    root: Path = Field(default=Path("."), exclude=True)

    def p(self, rel: str | Path) -> Path:
        rel = Path(rel)
        return rel if rel.is_absolute() else (self.root / rel)


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load(path: str | Path) -> Project:
    path = Path(path).resolve()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if data.get("type") == "story":
        from .story.presets import load_preset
        preset = (data.get("story") or {}).get("preset", "doc-truyen")
        data = _deep_merge(load_preset(preset), data)
    if data.get("type") == "docu":                       # kịch bản 30 cảnh dài hơn 8192 token
        data["llm"] = {"num_ctx": 16384, **(data.get("llm") or {})}
    proj = Project.model_validate(data)
    proj.root = path.parent
    return proj
