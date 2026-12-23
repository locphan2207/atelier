"""Pydantic schema for Atelier living-painting projects."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class Point2D(BaseModel):
    """Normalized [0.0..1.0] image coordinates."""
    x: float = Field(ge=-0.5, le=1.5)
    y: float = Field(ge=-0.5, le=1.5)


class Rect2D(BaseModel):
    """Normalized [0.0..1.0] bounding box."""
    x0: float = Field(ge=0.0, le=1.0)
    y0: float = Field(ge=0.0, le=1.0)
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)


class SpriteSpec(BaseModel):
    id: str
    label: str
    path: str
    flip_x: bool = False
    despill_windshield: bool = False
    green_thresh: float = 55.0
    headlight_offset_x: float = 0.45
    headlight_offset_y: float = 0.52
    has_headlights: bool = True


class PerspectiveLane(BaseModel):
    """A 1-point perspective ray along which vehicles or sidewalk walkers travel."""
    id: str
    label: str
    kind: Literal["tram", "car", "walker"] = "car"
    enabled: bool = True
    direction: Literal["toward", "away"] = "toward"
    vp: Point2D
    bottom: Point2D
    z_min: float = 0.66
    z_span: float = 10.80
    count: int = Field(default=5, ge=1, le=20)
    slots_per_loop: int = Field(default=2, ge=1, le=12)
    phase_offset: float = 0.0
    height_at_bottom_norm: float = Field(default=0.20, gt=0.02, le=0.80)
    walk_bob_amp: float = Field(default=0.0, ge=0.0, le=0.05)
    walk_steps_per_loop: int = Field(default=16, ge=0, le=60)
    sprites: list[SpriteSpec] = Field(default_factory=list)


class ChimneySpec(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    rise_norm: float = Field(default=0.11, ge=0.02, le=0.40)
    intensity: float = Field(default=0.85, ge=0.0, le=2.0)


class LightsConfig(BaseModel):
    tree_enabled: bool = True
    tree_box: Rect2D = Field(
        default_factory=lambda: Rect2D(x0=0.59, y0=0.29, x1=0.725, y1=0.66)
    )
    star_point: Point2D = Field(default_factory=lambda: Point2D(x=0.656, y=0.310))
    tree_clusters: int = Field(default=16, ge=4, le=32)
    tree_twinkle_intensity: float = Field(default=1.35, ge=0.0, le=3.0)
    star_glint_intensity: float = Field(default=1.25, ge=0.0, le=3.0)
    window_glow_enabled: bool = True
    window_glow_intensity: float = Field(default=1.50, ge=0.0, le=3.0)


class SnowConfig(BaseModel):
    enabled: bool = True
    density: float = Field(default=1.0, ge=0.0, le=2.5)
    style: Literal["storybook", "soft"] = "storybook"


class FrameConfig(BaseModel):
    enabled: bool = False  # Frameless full-bleed by default
    path: str | None = None
    shadow_strength: float = Field(default=0.55, ge=0.0, le=1.0)


class AudioConfig(BaseModel):
    tracks: list[str] = Field(default_factory=list)
    ambient_sfx: str | None = None
    ambient_gain_db: float = -24.0
    target_lufs: float = -15.0
    crossfade_sec: float = 4.0


class SceneProject(BaseModel):
    id: str
    title: str
    description: str = ""
    resolution: Literal["1080p", "4k"] = "1080p"
    fps: int = Field(default=24, ge=12, le=60)
    loop_duration_sec: float = Field(default=20.0, ge=4.0, le=60.0)
    background_path: str
    lanes: list[PerspectiveLane] = Field(default_factory=list)
    lights: LightsConfig = Field(default_factory=LightsConfig)
    chimneys: list[ChimneySpec] = Field(default_factory=list)
    snow: SnowConfig = Field(default_factory=SnowConfig)
    frame: FrameConfig = Field(default_factory=FrameConfig)
    audio: AudioConfig = Field(default_factory=AudioConfig)
