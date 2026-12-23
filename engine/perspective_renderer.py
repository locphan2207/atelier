"""
Atelier 1-Point Perspective 1/z Living Oil Painting Compositor.
Supports:
  - Multiple parallel lanes of diverse vehicles (trams, sedans, vans, buses, carriages)
  - Sidewalk walker lanes (strolling people moving toward or away from camera with gentle stride bob)
  - Exact pinhole 1/z depth math -> zero crossfade dissolve, zero disappearing mid-street
  - Perspective-scaled ground shadows, warm golden headlight pools, and distant twilight mist
  - Shining house/window glow, 16-cluster twinkling Christmas tree + star glint, curling chimney smoke
  - Depth-sorted 3-plane falling snow (behind and in front of moving subjects)
  - Frameless full-bleed (default) or optional slim gilded frame with inner gallery drop shadow
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image

from engine.atmosphere import DepthSortedSnowSystem, SeamlessSmokeSystem, ShiningLightsSystem
from engine.chroma import extract_chroma_rgba, prepare_slim_frame
from engine.scene_schema import PerspectiveLane, SceneProject, SpriteSpec


def build_unit_shadow_and_headlight() -> tuple[np.ndarray, np.ndarray]:
    sw, sh = 180, 96
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    xn = (xx / sw - 0.5) * 2.0
    yn = (yy / sh - 0.5) * 2.0
    xr = xn * 0.90 + yn * 0.35
    yr = -xn * 0.30 + yn * 0.94
    shadow = np.exp(-((xr / 0.72) ** 2 + (yr / 0.50) ** 2) * 1.8) * 0.66

    hw, hh = 180, 140
    hy, hx = np.mgrid[0:hh, 0:hw].astype(np.float32)
    dx = (hx / hw) - 0.25
    dy = (hy / hh) - 0.18
    along = dx * 0.45 + dy * 0.89
    perp = -dx * 0.89 + dy * 0.45
    u = np.clip(along / 0.82, 0.0, 1.0)
    half_w = 0.12 + 0.30 * (u ** 0.85)
    beam = np.exp(-((perp / half_w) ** 2) * 1.5) * ((1.0 - u) ** 1.5) * np.clip(along * 12.0, 0.0, 1.0)
    bulb = np.exp(-((dx ** 2 + dy ** 2) / 0.022)) * 0.48
    head = np.clip(beam * 0.42 + bulb, 0.0, 1.0)
    return shadow.astype(np.float32), head.astype(np.float32)


def compute_lane_sample(
    lane: PerspectiveLane,
    slot_index: int,
    t_norm: float,
    out_w: int,
    out_h: int,
) -> tuple[float, float, float, float, float, float]:
    """
    Compute pinhole-perspective screen position, height, opacity, and atmospheric haze for
    one sprite on `lane` at normalized loop time `t_norm` in [0, 1).
    Returns (z, cx, cy_ground, target_h, opacity, atmo_mix).
    """
    dz = lane.z_span / lane.count
    shift = t_norm * (lane.slots_per_loop * dz)
    if lane.direction == "away":
        raw_z = (slot_index * dz + lane.phase_offset + shift) % lane.z_span
    else:
        raw_z = (slot_index * dz + lane.phase_offset - shift) % lane.z_span

    z = lane.z_min + raw_z
    z_max = lane.z_min + lane.z_span
    u = 1.0 / z

    vp_x, vp_y = lane.vp.x * out_w, lane.vp.y * out_h
    bot_x, bot_y = lane.bottom.x * out_w, lane.bottom.y * out_h

    cx = vp_x + (bot_x - vp_x) * u
    cy = vp_y + (bot_y - vp_y) * u
    target_h = (lane.height_at_bottom_norm * out_h) * u

    # Optional subtle vertical walk cadence bob for sidewalk walkers (exact loop-seam periodicity)
    if lane.walk_bob_amp > 0.0 and lane.walk_steps_per_loop > 0:
        phase_slots = max(1, lane.slots_per_loop)
        walk_phase = 2.0 * math.pi * (slot_index % phase_slots) / phase_slots
        bob = 0.5 + 0.5 * math.sin(2.0 * math.pi * lane.walk_steps_per_loop * t_norm + walk_phase)
        cy -= bob * (lane.walk_bob_amp * target_h)

    opacity = float(np.clip((z_max - z) / 1.8, 0.0, 1.0))
    atmo_mix = float(np.clip((z - 3.5) / 11.0, 0.0, 0.42))
    return z, cx, cy, target_h, opacity, atmo_mix


class SceneRenderer:
    """Prepared in-memory compositor for fast preview frames and full seamless loop rendering."""

    def __init__(
        self,
        project: SceneProject,
        project_dir: Path,
        out_w: int | None = None,
        out_h: int | None = None,
    ):
        self.project = project
        self.project_dir = project_dir
        if out_w is None or out_h is None:
            self.out_w, self.out_h = (3840, 2160) if project.resolution == "4k" else (1920, 1080)
        else:
            self.out_w, self.out_h = out_w, out_h

        bg_path = self._resolve(project.background_path)
        self.bg = np.asarray(
            Image.open(bg_path).convert("RGB").resize((self.out_w, self.out_h), Image.Resampling.LANCZOS),
            dtype=np.float32,
        )

        self.shadow_unit, self.head_unit = build_unit_shadow_and_headlight()
        self.lights = ShiningLightsSystem(self.bg, project.lights, self.out_w, self.out_h)
        self.smoke = SeamlessSmokeSystem(project.chimneys, self.out_w, self.out_h)
        self.snow = DepthSortedSnowSystem(project.snow, self.out_w, self.out_h)

        # Load and chroma-key sprites per lane
        self.lane_sprites: dict[str, list[tuple[SpriteSpec, Image.Image]]] = {}
        for lane in project.lanes:
            if not lane.enabled:
                continue
            loaded: list[tuple[SpriteSpec, Image.Image]] = []
            for sp in lane.sprites:
                sp_path = self._resolve(sp.path)
                if sp_path.exists():
                    rgba = extract_chroma_rgba(
                        sp_path,
                        flip_x=sp.flip_x,
                        despill_windshield=sp.despill_windshield,
                        green_thresh=sp.green_thresh,
                    )
                    loaded.append((sp, rgba))
            self.lane_sprites[lane.id] = loaded

        # Optional slim gilded frame overlay
        self.frame_premult: np.ndarray | None = None
        self.inv_frame_alpha: np.ndarray | None = None
        self.frame_shadow_mult: np.ndarray | None = None
        if project.frame.enabled and project.frame.path:
            fp = self._resolve(project.frame.path)
            if fp.exists():
                frgb, fa, fsh = prepare_slim_frame(fp, self.out_w, self.out_h)
                fa3 = fa[..., None]
                self.frame_premult = frgb * fa3
                self.inv_frame_alpha = 1.0 - fa3
                self.frame_shadow_mult = (1.0 - fsh * project.frame.shadow_strength)[..., None]

    def _resolve(self, p: str) -> Path:
        path = Path(p)
        return path if path.is_absolute() else (self.project_dir / path)

    def _draw_subject(
        self,
        frame: np.ndarray,
        spec: SpriteSpec,
        pil_rgba: Image.Image,
        cx: float,
        cy_ground: float,
        target_h: float,
        opacity: float,
        atmo_mix: float,
        is_walker: bool = False,
    ):
        if opacity <= 0.01 or target_h < 8.0:
            return
        oh, ow, _ = frame.shape
        src_w, src_h = pil_rgba.size
        th = max(8, int(round(target_h)))
        tw = max(6, int(round(src_w * (th / src_h))))
        x0 = int(round(cx - tw * 0.50))
        y0 = int(round(cy_ground - th * 0.94))
        if x0 >= ow + 80 or y0 >= oh + 80 or x0 + tw <= -80 or y0 + th <= -80:
            return

        # 1. Perspective-scaled ground contact shadow
        if is_walker:
            sh_w = max(6, int(round(tw * 0.94)))
            sh_h = max(4, int(round(min(th * 0.22, tw * 0.42))))
            sh_strength = 0.78
        else:
            sh_w = max(6, int(round(tw * 1.02)))
            sh_h = max(4, int(round(th * 0.32)))
            sh_strength = 1.0
        sh_img = Image.fromarray(np.clip(self.shadow_unit * 255.0, 0, 255).astype(np.uint8), mode="L").resize(
            (sh_w, sh_h), Image.Resampling.BILINEAR
        )
        sh_arr = (np.asarray(sh_img, dtype=np.float32) / 255.0) * opacity * sh_strength
        sx0 = int(round(cx - sh_w * 0.50))
        sy0 = int(round(cy_ground - sh_h * 0.58))
        fy0, fx0 = max(0, sy0), max(0, sx0)
        fy1, fx1 = min(oh, sy0 + sh_h), min(ow, sx0 + sh_w)
        if fy1 > fy0 and fx1 > fx0:
            frame[fy0:fy1, fx0:fx1] *= 1.0 - sh_arr[fy0 - sy0:fy1 - sy0, fx0 - sx0:fx1 - sx0, None]

        # 2. Optional warm headlight snow pool (vehicles only, never walkers)
        if spec.has_headlights and not is_walker:
            hw = max(8, int(round(tw * 1.15)))
            hh = max(8, int(round(th * 0.78)))
            h_img = Image.fromarray(np.clip(self.head_unit * 255.0, 0, 255).astype(np.uint8), mode="L").resize(
                (hw, hh), Image.Resampling.BILINEAR
            )
            h_arr = (np.asarray(h_img, dtype=np.float32) / 255.0) * opacity * (1.0 - atmo_mix * 0.4)
            hx0 = int(round(x0 + tw * spec.headlight_offset_x))
            hy0 = int(round(y0 + th * spec.headlight_offset_y))
            fy0, fx0 = max(0, hy0), max(0, hx0)
            fy1, fx1 = min(oh, hy0 + hh), min(ow, hx0 + hw)
            if fy1 > fy0 and fx1 > fx0:
                amber = np.array([255.0, 208.0, 120.0], dtype=np.float32)
                frame[fy0:fy1, fx0:fx1] += h_arr[fy0 - hy0:fy1 - hy0, fx0 - hx0:fx1 - hx0, None] * amber

        # 3. Perspective-scaled painterly sprite + subtle distant mist blend
        scaled = np.asarray(pil_rgba.resize((tw, th), Image.Resampling.LANCZOS), dtype=np.float32)
        rgb = scaled[..., :3]
        alpha = (scaled[..., 3] / 255.0) * opacity
        if atmo_mix > 0.01:
            mist = np.array([175.0, 185.0, 210.0], dtype=np.float32)
            rgb = rgb * (1.0 - atmo_mix) + mist * atmo_mix

        fy0, fx0 = max(0, y0), max(0, x0)
        fy1, fx1 = min(oh, y0 + th), min(ow, x0 + tw)
        if fy1 > fy0 and fx1 > fx0:
            sy0, sx0 = fy0 - y0, fx0 - x0
            sy1, sx1 = sy0 + (fy1 - fy0), sx0 + (fx1 - fx0)
            a = alpha[sy0:sy1, sx0:sx1, None]
            roi = frame[fy0:fy1, fx0:fx1]
            frame[fy0:fy1, fx0:fx1] = roi * (1.0 - a) + rgb[sy0:sy1, sx0:sx1] * a

    def render_frame(self, t_norm: float) -> np.ndarray:
        t_norm = float(t_norm % 1.0)
        img = self.bg.copy()

        # 1. Shining house/window glow + 16-cluster twinkling Christmas tree + star glint
        self.lights.render_onto(img, t_norm)

        # 2. Curling chimney smoke
        self.smoke.render_onto(img, t_norm)

        # 3. Far & mid falling snow (behind moving subjects)
        self.snow.render_behind(img, t_norm)

        # 4. Painter's-algorithm depth-sorted vehicles & sidewalk walkers (far -> near)
        draw_list = []
        for lane in self.project.lanes:
            if not lane.enabled:
                continue
            sprites = self.lane_sprites.get(lane.id, [])
            if not sprites:
                continue
            is_walker = lane.kind == "walker"
            for slot in range(lane.count):
                z, cx, cy, th, opacity, atmo_mix = compute_lane_sample(
                    lane, slot, t_norm, self.out_w, self.out_h
                )
                spec, rgba = sprites[slot % len(sprites)]
                draw_list.append((z, spec, rgba, cx, cy, th, opacity, atmo_mix, is_walker))

        draw_list.sort(key=lambda item: item[0], reverse=True)
        for _z, spec, rgba, cx, cy, th, opacity, atmo_mix, is_walker in draw_list:
            self._draw_subject(img, spec, rgba, cx, cy, th, opacity, atmo_mix, is_walker=is_walker)

        # 5. Near & foreground bokeh snow (in front of moving subjects)
        self.snow.render_front(img, t_norm)

        # 6. Optional slim gilded frame + inner gallery drop shadow
        if self.frame_premult is not None and self.inv_frame_alpha is not None and self.frame_shadow_mult is not None:
            img = img * self.frame_shadow_mult
            img = img * self.inv_frame_alpha + self.frame_premult

        return np.clip(img, 0.0, 255.0).astype(np.uint8)

    def render_seamless_loop(
        self,
        output_mp4: Path,
        progress_cb: Callable[[int, int], None] | None = None,
    ) -> Path:
        total_frames = int(round(self.project.fps * self.project.loop_duration_sec))
        output_mp4.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{self.out_w}x{self.out_h}",
            "-pix_fmt", "rgb24",
            "-r", str(self.project.fps),
            "-i", "-",
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output_mp4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None
        for idx in range(total_frames):
            frame = self.render_frame(idx / total_frames)
            proc.stdin.write(frame.tobytes())
            if progress_cb and ((idx + 1) % max(1, total_frames // 20) == 0 or idx == total_frames - 1):
                progress_cb(idx + 1, total_frames)
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg render failed (exit {ret}):\n{stderr}")
        return output_mp4
