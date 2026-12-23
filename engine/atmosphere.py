"""
Atmosphere & Shining Light layers for Atelier:
  - 16-cluster independent Christmas tree fairy-light twinkle + treetop 4-point star glint
  - Shining warm house & shopfront window glow + brass streetlamp halos
  - Periodic curling painterly chimney smoke
  - Depth-sorted 3-plane falling snow (behind & in front of vehicles/walkers)
"""

from __future__ import annotations

import math
import numpy as np
from PIL import Image, ImageFilter

from engine.scene_schema import ChimneySpec, LightsConfig, SnowConfig


def make_soft_disc(radius: float, softness: float = 0.45) -> np.ndarray:
    r_int = max(2, int(math.ceil(radius * 2.0)))
    yy, xx = np.mgrid[-r_int:r_int + 1, -r_int:r_int + 1].astype(np.float32)
    dist = np.sqrt(xx * xx + yy * yy) / max(radius, 0.5)
    sp = np.clip(1.0 - dist ** (1.0 / softness), 0.0, 1.0)
    return sp * sp


def make_star_glint_sprite(radius: float) -> np.ndarray:
    """Crisp, bright 4-point warm champagne cross-star glint with soft core halo."""
    r_int = max(10, int(math.ceil(radius * 2.4)))
    yy, xx = np.mgrid[-r_int:r_int + 1, -r_int:r_int + 1].astype(np.float32)
    soft_halo = np.exp(-(xx * xx + yy * yy) / (2.0 * (radius * 0.58) ** 2)) * 0.42
    core = np.exp(-(xx * xx + yy * yy) / (2.0 * (radius * 0.22) ** 2)) * 1.10
    horiz = np.exp(-((yy / max(radius * 0.06, 1.0)) ** 2 + (xx / max(radius * 1.35, 1.0)) ** 2)) * 0.92
    vert = np.exp(-((xx / max(radius * 0.06, 1.0)) ** 2 + (yy / max(radius * 1.35, 1.0)) ** 2)) * 0.92
    diag1 = np.exp(-(((xx + yy) / max(radius * 0.12, 1.0)) ** 2 + ((xx - yy) / max(radius * 0.72, 1.0)) ** 2)) * 0.48
    diag2 = np.exp(-(((xx - yy) / max(radius * 0.12, 1.0)) ** 2 + ((xx + yy) / max(radius * 0.72, 1.0)) ** 2)) * 0.48
    return np.clip(soft_halo + core + horiz + vert + diag1 + diag2, 0.0, 1.25)


class ShiningLightsSystem:
    """Drives twinkling Christmas tree lights, treetop star glint, and warm shining house windows."""

    def __init__(self, bg: np.ndarray, cfg: LightsConfig, out_w: int, out_h: int):
        self.cfg = cfg
        self.out_w = out_w
        self.out_h = out_h
        self.tree_clusters: list = []
        self.window_zones: list = []
        sx = out_w / 1920.0

        # Star glint sprite (bright champagne gold with crisp 4-point flare)
        self.star_cx = int(round(cfg.star_point.x * out_w))
        self.star_cy = int(round(cfg.star_point.y * out_h))
        self.star_sprite = make_star_glint_sprite(max(14.0, 32.0 * sx))[..., None] * np.array(
            [255.0, 244.0, 192.0], dtype=np.float32
        )

        # 1. Christmas tree independent twinkle clusters (rich warm gold + subtle festive champagne/ruby bulbs)
        tx0 = max(0, int(round(cfg.tree_box.x0 * out_w)))
        ty0 = max(0, int(round(cfg.tree_box.y0 * out_h)))
        tx1 = min(out_w, int(round(cfg.tree_box.x1 * out_w)))
        ty1 = min(out_h, int(round(cfg.tree_box.y1 * out_h)))
        if cfg.tree_enabled and tx1 > tx0 + 4 and ty1 > ty0 + 4:
            roi = bg[ty0:ty1, tx0:tx1]
            lum = roi[..., 0] * 0.45 + roi[..., 1] * 0.40 + roi[..., 2] * 0.15
            bright = np.clip((lum - 145.0) / 70.0, 0.0, 1.0)
            b_u8 = np.clip(bright * 255.0, 0, 255).astype(np.uint8)
            inner_halo = np.asarray(
                Image.fromarray(b_u8, mode="L").filter(
                    ImageFilter.GaussianBlur(radius=max(3, int(5.0 * sx)))
                ),
                dtype=np.float32,
            ) / 255.0
            outer_halo = np.asarray(
                Image.fromarray(b_u8, mode="L").filter(
                    ImageFilter.GaussianBlur(radius=max(6, int(11.0 * sx)))
                ),
                dtype=np.float32,
            ) / 255.0
            core = np.clip(bright * 1.05 + inner_halo * 0.90 + outer_halo * 0.45, 0.0, 1.25)
            rh, rw = core.shape
            rng = np.random.default_rng(2026)
            cx = rng.uniform(0, rw, size=cfg.tree_clusters)
            cy = rng.uniform(0, rh, size=cfg.tree_clusters)
            yy, xx = np.mgrid[0:rh, 0:rw].astype(np.float32)
            nearest = np.argmin(
                (xx[None] - cx[:, None, None]) ** 2 + (yy[None] - cy[:, None, None]) ** 2,
                axis=0,
            )
            bulb_palette = [
                np.array([255.0, 232.0, 152.0], dtype=np.float32),  # warm fairy gold
                np.array([255.0, 244.0, 198.0], dtype=np.float32),  # bright champagne
                np.array([255.0, 206.0, 108.0], dtype=np.float32),  # honey amber
                np.array([255.0, 232.0, 152.0], dtype=np.float32),  # warm fairy gold
                np.array([255.0, 138.0, 102.0], dtype=np.float32),  # festive ruby-amber accent
            ]
            for k in range(cfg.tree_clusters):
                mask = (nearest == k).astype(np.float32) * core
                if mask.max() < 0.04:
                    continue
                ys, xs = np.where(mask > 0.01)
                y0, y1 = int(ys.min()), int(ys.max()) + 1
                x0, x1 = int(xs.min()), int(xs.max()) + 1
                tint = bulb_palette[k % len(bulb_palette)]
                patch = mask[y0:y1, x0:x1, None] * tint
                self.tree_clusters.append(
                    (
                        ty0 + y0,
                        ty0 + y1,
                        tx0 + x0,
                        tx0 + x1,
                        patch,
                        int(rng.choice([3, 4, 5, 6, 7])),
                        float(rng.uniform(0, 2 * math.pi)),
                        float(rng.uniform(0.52, 0.88)),
                    )
                )

        # 2. Shining house windows & brass streetlamps (two-tier golden core + wide amber halo across 4 zones)
        if cfg.window_glow_enabled:
            r, g, b = bg[..., 0], bg[..., 1], bg[..., 2]
            warmth = np.clip((r - b - 30.0) / 95.0, 0.0, 1.0)
            brightness = np.clip((r * 0.6 + g * 0.4 - 125.0) / 88.0, 0.0, 1.0)
            glow_raw = warmth * brightness
            if tx1 > tx0 and ty1 > ty0:
                glow_raw[ty0:ty1, tx0:tx1] = 0.0
            glow_u8 = np.clip(glow_raw * 255.0, 0, 255).astype(np.uint8)
            glow_inner = np.asarray(
                Image.fromarray(glow_u8, mode="L").filter(
                    ImageFilter.GaussianBlur(radius=max(3, int(5 * sx)))
                ),
                dtype=np.float32,
            ) / 255.0
            glow_outer = np.asarray(
                Image.fromarray(glow_u8, mode="L").filter(
                    ImageFilter.GaussianBlur(radius=max(12, int(22 * sx)))
                ),
                dtype=np.float32,
            ) / 255.0
            core_mask = np.clip(glow_raw * 0.72 + glow_inner * 0.68, 0.0, 1.0)
            halo_mask = np.clip(glow_outer * 1.05, 0.0, 1.0)
            x_norm = np.linspace(0.0, 1.0, out_w, dtype=np.float32)[None, :]
            zs = [np.exp(-((x_norm - c) ** 2) / 0.045) for c in (0.12, 0.38, 0.66, 0.88)]
            z_sum = sum(zs) + 1e-6
            core_gold = np.array([255.0, 220.0, 134.0], dtype=np.float32)
            halo_amber = np.array([255.0, 178.0, 82.0], dtype=np.float32)
            combined_glow = core_mask[..., None] * core_gold * 0.74 + halo_mask[..., None] * halo_amber * 0.88
            zone_cfg = [(2, 0.0, 0.145), (3, 1.5, 0.160), (2, 3.1, 0.140), (3, 4.6, 0.155)]
            self.window_zones = [
                (combined_glow * (z / z_sum)[..., None], cyc, ph, amp)
                for z, (cyc, ph, amp) in zip(zs, zone_cfg)
            ]

    def render_onto(self, frame: np.ndarray, t_norm: float):
        if self.cfg.window_glow_enabled and self.cfg.window_glow_intensity > 0:
            w_mult = self.cfg.window_glow_intensity
            for layer, cyc, ph, amp in self.window_zones:
                pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * cyc * t_norm + ph)
                flicker = 0.16 * math.sin(2.0 * math.pi * (cyc * 3) * t_norm + ph * 1.7)
                level = max(0.0, (0.38 + 0.62 * pulse + flicker) * amp * w_mult)
                frame += layer * level

        if self.cfg.tree_enabled and self.cfg.tree_twinkle_intensity > 0:
            t_mult = self.cfg.tree_twinkle_intensity
            for y0, y1, x0, x1, patch, cyc, ph, amp in self.tree_clusters:
                twk = 0.18 + 0.82 * ((0.5 + 0.5 * math.sin(2.0 * math.pi * cyc * t_norm + ph)) ** 1.9)
                frame[y0:y1, x0:x1] += patch * (twk * amp * t_mult)

            if self.cfg.star_glint_intensity > 0:
                glint = (
                    0.55 + 0.55 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 3.0 * t_norm + 0.4)) ** 1.7
                ) * self.cfg.star_glint_intensity
                sh, sw, _ = self.star_sprite.shape
                hr, wr = sh // 2, sw // 2
                y0, y1 = self.star_cy - hr, self.star_cy + hr + 1
                x0, x1 = self.star_cx - wr, self.star_cx + wr + 1
                sy0, sx0 = max(0, -y0), max(0, -x0)
                sy1, sx1 = sh - max(0, y1 - self.out_h), sw - max(0, x1 - self.out_w)
                fy0, fx0 = max(0, y0), max(0, x0)
                fy1, fx1 = min(self.out_h, y1), min(self.out_w, x1)
                if fy1 > fy0 and fx1 > fx0:
                    frame[fy0:fy1, fx0:fx1] += self.star_sprite[sy0:sy1, sx0:sx1] * glint


class SeamlessSmokeSystem:
    """Periodic curling painterly chimney smoke."""

    def __init__(self, chimneys: list[ChimneySpec], out_w: int, out_h: int):
        sx = out_w / 1920.0
        rng = np.random.default_rng(55)
        self.sprites = [make_soft_disc(r * sx, softness=0.85) for r in (8, 13, 18, 24, 30)]
        self.puffs = []
        for ch in chimneys:
            cx, cy = ch.x * out_w, ch.y * out_h
            rise_h = ch.rise_norm * out_h
            for i in range(12):
                phase = i / 12 + float(rng.uniform(-0.02, 0.02))
                self.puffs.append(
                    (
                        cx,
                        cy,
                        rise_h,
                        phase,
                        float(rng.uniform(42, 74)) * sx,
                        float(rng.uniform(5, 11)) * sx,
                        float(rng.uniform(1.5, 2.5)),
                        float(rng.uniform(0.065, 0.115)) * ch.intensity,
                    )
                )
        self.tint = np.array([200.0, 210.0, 226.0], dtype=np.float32)

    def render_onto(self, frame: np.ndarray, t_norm: float):
        oh, ow, _ = frame.shape
        for cx, cy, rise_h, phase, dx, sa, sf, ap in self.puffs:
            age = (t_norm * 2.0 + phase) % 1.0
            alpha = ap * (math.sin(math.pi * age) ** 1.3) * (1.0 - age * 0.55)
            if alpha < 0.004:
                continue
            px = cx + dx * (age ** 1.15) + sa * math.sin(2.0 * math.pi * sf * age + phase * 6.0)
            py = cy - rise_h * age
            sp = self.sprites[min(len(self.sprites) - 1, int(age * len(self.sprites)))]
            sh, sw = sp.shape
            hr, wr = sh // 2, sw // 2
            ix, iy = int(px), int(py)
            y0, y1, x0, x1 = iy - hr, iy + hr + 1, ix - wr, ix + wr + 1
            sy0, sx0 = max(0, -y0), max(0, -x0)
            sy1, sx1 = sh - max(0, y1 - oh), sw - max(0, x1 - ow)
            fy0, fx0, fy1, fx1 = max(0, y0), max(0, x0), min(oh, y1), min(ow, x1)
            if fy1 <= fy0 or fx1 <= fx0:
                continue
            a = sp[sy0:sy1, sx0:sx1, None] * alpha
            frame[fy0:fy1, fx0:fx1] = frame[fy0:fy1, fx0:fx1] * (1.0 - a) + self.tint * a


class DepthSortedSnowSystem:
    """3-plane parallax falling snow rendered behind and in front of moving subjects."""

    def __init__(self, cfg: SnowConfig, out_w: int, out_h: int, seed: int = 999):
        self.enabled = cfg.enabled and cfg.density > 0.0
        self.w, self.h = out_w, out_h
        s = out_w / 1920.0
        d = cfg.density
        rng = np.random.default_rng(seed)

        def mk(specs):
            out = []
            if not self.enabled:
                return out
            for cnt, (r0, r1), wrs, sm, cs, (a0, a1), soft in specs:
                n = max(1, int(round(cnt * d)))
                for _ in range(n):
                    sp = make_soft_disc(float(rng.uniform(r0, r1)), softness=soft)
                    out.append(
                        (
                            sp,
                            float(rng.uniform(0, out_w)),
                            float(rng.uniform(0, out_h)),
                            int(rng.choice(wrs)),
                            int(rng.choice([0, 1])),
                            float(rng.uniform(sm * 0.4, sm)),
                            int(rng.choice(cs)),
                            float(rng.uniform(0, 2 * math.pi)),
                            float(rng.uniform(a0, a1)),
                        )
                    )
            return out

        soft_f = 0.34 if cfg.style == "storybook" else 0.48
        self.behind = mk(
            [
                (360, (1.1 * s, 1.9 * s), [2], 12.0 * s, [2, 3], (0.40, 0.70), soft_f),
                (165, (2.1 * s, 3.2 * s), [2, 3], 20.0 * s, [2, 3], (0.55, 0.84), soft_f + 0.04),
            ]
        )
        self.front = mk(
            [
                (88, (2.6 * s, 4.0 * s), [3], 24.0 * s, [2, 3], (0.58, 0.86), soft_f + 0.08),
                (32, (4.8 * s, 7.2 * s), [3, 4], 34.0 * s, [2, 3], (0.24, 0.44), 0.62),
            ]
        )
        self.tint = np.array([252.0, 250.0, 245.0], dtype=np.float32)

    def _draw(self, frame: np.ndarray, ps: list, t_norm: float):
        if not self.enabled or not ps:
            return
        oh, ow, _ = frame.shape
        for sp, xi, yi, wr, wx, sa, sc, sph, al in ps:
            sh, sw = sp.shape
            hr, wr2 = sh // 2, sw // 2
            px = (xi + wx * self.w * t_norm + sa * math.sin(2.0 * math.pi * sc * t_norm + sph)) % self.w
            py = (yi + wr * self.h * t_norm) % self.h
            cx, cy = int(px), int(py)
            y0, y1, x0, x1 = cy - hr, cy + hr + 1, cx - wr2, cx + wr2 + 1
            sy0, sx0 = max(0, -y0), max(0, -x0)
            sy1, sx1 = sh - max(0, y1 - oh), sw - max(0, x1 - ow)
            fy0, fx0, fy1, fx1 = max(0, y0), max(0, x0), min(oh, y1), min(ow, x1)
            if fy1 <= fy0 or fx1 <= fx0:
                continue
            a = sp[sy0:sy1, sx0:sx1, None] * al
            frame[fy0:fy1, fx0:fx1] = frame[fy0:fy1, fx0:fx1] * (1.0 - a) + self.tint * a

    def render_behind(self, frame: np.ndarray, t_norm: float):
        self._draw(frame, self.behind, t_norm)

    def render_front(self, frame: np.ndarray, t_norm: float):
        self._draw(frame, self.front, t_norm)
