import React, { useEffect, useMemo, useRef, useState } from "react";
import type { PerspectiveLane, SceneProject, SpriteSpec } from "./types";

interface LiveStageCanvasProps {
  project: SceneProject;
  isPlaying: boolean;
  tNorm: number;
  onTimeTick: (nextT: number) => void;
}

interface Flake {
  x0: number;
  y0: number;
  vx: number;
  vy: number;
  r: number;
  alpha: number;
  phase: number;
  amp: number;
  layer: "behind" | "front";
}

interface TreeLight {
  x: number;
  y: number;
  r: number;
  freq: number;
  phase: number;
  color: string;
}

const CANVAS_W = 1280;
const CANVAS_H = 720;

// Deterministic PRNG so snow & tree clusters stay stable across edits
function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function buildFlakes(density: number): Flake[] {
  const rng = mulberry32(20261224);
  const flakes: Flake[] = [];
  const behindCount = Math.round(135 * Math.max(0, density));
  const frontCount = Math.round(65 * Math.max(0, density));

  for (let i = 0; i < behindCount; i++) {
    flakes.push({
      x0: rng(),
      y0: rng(),
      vx: rng() < 0.5 ? 0 : 1,
      vy: 1 + Math.floor(rng() * 2),
      r: 1.2 + rng() * 1.9,
      alpha: 0.32 + rng() * 0.42,
      phase: rng() * Math.PI * 2,
      amp: 0.004 + rng() * 0.009,
      layer: "behind",
    });
  }
  for (let i = 0; i < frontCount; i++) {
    flakes.push({
      x0: rng(),
      y0: rng(),
      vx: 1,
      vy: 2 + Math.floor(rng() * 2),
      r: 2.3 + rng() * 3.1,
      alpha: 0.45 + rng() * 0.45,
      phase: rng() * Math.PI * 2,
      amp: 0.008 + rng() * 0.015,
      layer: "front",
    });
  }
  return flakes;
}

function buildTreeLights(project: SceneProject): TreeLight[] {
  const rng = mulberry32(4242);
  const { x0, y0, x1, y1 } = project.lights.tree_box;
  const cx = (x0 + x1) * 0.5;
  const halfW = (x1 - x0) * 0.48;
  const count = Math.max(18, project.lights.tree_clusters * 2);
  const colors = ["#ffe699", "#ffd166", "#fff3c4", "#ffad60", "#ff7b7b"];
  const lights: TreeLight[] = [];

  for (let i = 0; i < count; i++) {
    const fracY = 0.1 + rng() * 0.85;
    const spread = Math.max(0.12, fracY) * halfW;
    const lx = cx + (rng() * 2 - 1) * spread;
    const ly = y0 + fracY * (y1 - y0);
    lights.push({
      x: lx,
      y: ly,
      r: 4 + rng() * 6.5,
      freq: 2 + Math.floor(rng() * 4),
      phase: rng() * Math.PI * 2,
      color: colors[i % colors.length],
    });
  }
  return lights;
}

function spriteUrl(projectId: string, sp: SpriteSpec): string {
  const params = new URLSearchParams({
    path: sp.path,
    flip_x: String(sp.flip_x),
    despill: String(sp.despill_windshield),
    thresh: String(sp.green_thresh),
    max_h: "420",
  });
  return `/api/projects/${projectId}/sprite-rgba?${params.toString()}`;
}

export const LiveStageCanvas: React.FC<LiveStageCanvasProps> = ({
  project,
  isPlaying,
  tNorm,
  onTimeTick,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const bgImgRef = useRef<HTMLImageElement | null>(null);
  const frameImgRef = useRef<HTMLImageElement | null>(null);
  const spriteMapRef = useRef<Map<string, HTMLImageElement>>(new Map());
  const [assetsReady, setAssetsReady] = useState(false);

  // Keep latest props in refs so the 60 FPS rAF loop never restarts on slider changes
  const projectRef = useRef(project);
  projectRef.current = project;
  const isPlayingRef = useRef(isPlaying);
  isPlayingRef.current = isPlaying;
  const tRef = useRef(tNorm);
  if (!isPlaying) {
    tRef.current = tNorm;
  }
  const onTimeTickRef = useRef(onTimeTick);
  onTimeTickRef.current = onTimeTick;

  const flakes = useMemo(() => buildFlakes(project.snow.density), [project.snow.density]);
  const flakesRef = useRef(flakes);
  flakesRef.current = flakes;

  const treeLights = useMemo(
    () => buildTreeLights(project),
    [
      project.lights.tree_box.x0,
      project.lights.tree_box.y0,
      project.lights.tree_box.x1,
      project.lights.tree_box.y1,
      project.lights.tree_clusters,
    ]
  );
  const treeLightsRef = useRef(treeLights);
  treeLightsRef.current = treeLights;

  // 1. Load background painting (fast cached JPEG)
  useEffect(() => {
    let active = true;
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      if (active) {
        bgImgRef.current = img;
        setAssetsReady(true);
      }
    };
    img.src = `/api/projects/${project.id}/bg-web?path=${encodeURIComponent(project.background_path)}&width=1280`;
    return () => {
      active = false;
    };
  }, [project.id, project.background_path]);

  // 2. Load optional slim gold frame RGBA
  useEffect(() => {
    if (!project.frame.path) {
      frameImgRef.current = null;
      return;
    }
    let active = true;
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      if (active) frameImgRef.current = img;
    };
    img.src = `/api/projects/${project.id}/frame-rgba?path=${encodeURIComponent(project.frame.path)}&width=1280&shadow=${project.frame.shadow_strength.toFixed(2)}`;
    return () => {
      active = false;
    };
  }, [project.id, project.frame.path, project.frame.shadow_strength]);

  // 3. Preload all transparent chroma-keyed sprites
  const spriteSignature = project.lanes
    .flatMap((l) => l.sprites.map((s) => `${s.path}|${s.flip_x}|${s.despill_windshield}|${s.green_thresh}`))
    .join(";");

  useEffect(() => {
    let active = true;
    const needed = new Set<string>();
    for (const lane of project.lanes) {
      for (const sp of lane.sprites) {
        const key = spriteUrl(project.id, sp);
        needed.add(key);
        if (!spriteMapRef.current.has(key)) {
          const img = new Image();
          img.crossOrigin = "anonymous";
          img.onload = () => {
            if (active) spriteMapRef.current.set(key, img);
          };
          img.src = key;
        }
      }
    }
    return () => {
      active = false;
    };
  }, [project.id, spriteSignature, project.lanes]);

  // 4. Synchronize manual scrub when paused or dragged
  useEffect(() => {
    if (Math.abs(tRef.current - tNorm) > 0.015) {
      tRef.current = tNorm;
    }
  }, [tNorm]);

  // 5. Smooth 60 FPS Canvas 2D compositor loop
  useEffect(() => {
    let rafId = 0;
    let lastTs = performance.now();
    let lastUiSync = 0;

    const drawSnowLayer = (
      ctx: CanvasRenderingContext2D,
      layer: "behind" | "front",
      t: number,
      style: "storybook" | "soft"
    ) => {
      const list = flakesRef.current;
      ctx.save();
      for (let i = 0; i < list.length; i++) {
        const fl = list[i];
        if (fl.layer !== layer) continue;
        const x =
          ((fl.x0 + fl.vx * t + Math.sin(t * Math.PI * 2 + fl.phase) * fl.amp) % 1 + 1) % 1;
        const y = ((fl.y0 + fl.vy * t) % 1 + 1) % 1;
        const px = x * CANVAS_W;
        const py = y * CANVAS_H;

        if (style === "soft" || layer === "front") {
          const grad = ctx.createRadialGradient(px, py, 0, px, py, fl.r * 2.1);
          grad.addColorStop(0, `rgba(255, 252, 244, ${fl.alpha})`);
          grad.addColorStop(0.55, `rgba(240, 246, 255, ${fl.alpha * 0.45})`);
          grad.addColorStop(1, "rgba(240, 246, 255, 0)");
          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.arc(px, py, fl.r * 2.1, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillStyle = `rgba(255, 252, 242, ${fl.alpha})`;
          ctx.beginPath();
          ctx.arc(px, py, fl.r, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      ctx.restore();
    };

    const drawLights = (ctx: CanvasRenderingContext2D, proj: SceneProject, t: number) => {
      ctx.save();
      ctx.globalCompositeOperation = "lighter";

      // Warm breathing shopfront & house window glow zones
      if (proj.lights.window_glow_enabled && proj.lights.window_glow_intensity > 0.01) {
        const zones = [
          { x: 0.12, y: 0.52, r: 210, phase: 0.0 },
          { x: 0.36, y: 0.44, r: 190, phase: 1.7 },
          { x: 0.56, y: 0.45, r: 190, phase: 3.1 },
          { x: 0.86, y: 0.54, r: 230, phase: 4.4 },
        ];
        for (const z of zones) {
          const pulse = 0.5 + 0.5 * Math.sin(Math.PI * 2 * 2 * t + z.phase);
          const strength = 0.055 * proj.lights.window_glow_intensity * (0.45 + 0.55 * pulse);
          const g = ctx.createRadialGradient(
            z.x * CANVAS_W,
            z.y * CANVAS_H,
            10,
            z.x * CANVAS_W,
            z.y * CANVAS_H,
            z.r
          );
          g.addColorStop(0, `rgba(255, 198, 92, ${strength.toFixed(3)})`);
          g.addColorStop(1, "rgba(255, 170, 60, 0)");
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.arc(z.x * CANVAS_W, z.y * CANVAS_H, z.r, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // Twinkling Christmas tree clusters + 4-point star glint
      if (proj.lights.tree_enabled) {
        const tw = proj.lights.tree_twinkle_intensity;
        if (tw > 0.01) {
          const lights = treeLightsRef.current;
          for (let i = 0; i < lights.length; i++) {
            const lt = lights[i];
            const wave = Math.pow(0.5 + 0.5 * Math.sin(Math.PI * 2 * lt.freq * t + lt.phase), 2.2);
            const alpha = Math.min(0.85, 0.28 * tw * wave);
            if (alpha < 0.02) continue;
            const px = lt.x * CANVAS_W;
            const py = lt.y * CANVAS_H;
            const rad = lt.r * (0.85 + 0.45 * wave);
            const g = ctx.createRadialGradient(px, py, 0, px, py, rad * 2.2);
            g.addColorStop(0, `rgba(255, 245, 200, ${alpha.toFixed(3)})`);
            g.addColorStop(0.45, `rgba(255, 200, 95, ${(alpha * 0.55).toFixed(3)})`);
            g.addColorStop(1, "rgba(255, 180, 60, 0)");
            ctx.fillStyle = g;
            ctx.beginPath();
            ctx.arc(px, py, rad * 2.2, 0, Math.PI * 2);
            ctx.fill();
          }
        }

        const sg = proj.lights.star_glint_intensity;
        if (sg > 0.01) {
          const sx = proj.lights.star_point.x * CANVAS_W;
          const sy = proj.lights.star_point.y * CANVAS_H;
          const glint = 0.45 + 0.55 * Math.pow(0.5 + 0.5 * Math.sin(Math.PI * 2 * 3 * t), 2.0);
          const a = Math.min(0.95, 0.52 * sg * glint);
          const arm = (18 + 16 * glint) * Math.min(1.4, 0.7 + sg * 0.35);

          const halo = ctx.createRadialGradient(sx, sy, 0, sx, sy, arm * 1.4);
          halo.addColorStop(0, `rgba(255, 250, 215, ${a.toFixed(3)})`);
          halo.addColorStop(0.4, `rgba(255, 214, 110, ${(a * 0.45).toFixed(3)})`);
          halo.addColorStop(1, "rgba(255, 190, 70, 0)");
          ctx.fillStyle = halo;
          ctx.beginPath();
          ctx.arc(sx, sy, arm * 1.4, 0, Math.PI * 2);
          ctx.fill();

          // 4-point star flare
          ctx.strokeStyle = `rgba(255, 248, 212, ${(a * 0.9).toFixed(3)})`;
          ctx.lineWidth = 2.0;
          ctx.beginPath();
          ctx.moveTo(sx - arm, sy);
          ctx.lineTo(sx + arm, sy);
          ctx.moveTo(sx, sy - arm);
          ctx.lineTo(sx, sy + arm);
          ctx.stroke();
        }
      }
      ctx.restore();
    };

    const drawSmoke = (ctx: CanvasRenderingContext2D, proj: SceneProject, t: number) => {
      if (!proj.chimneys.length) return;
      ctx.save();
      for (let ci = 0; ci < proj.chimneys.length; ci++) {
        const ch = proj.chimneys[ci];
        if (ch.intensity <= 0.01) continue;
        const puffs = 7;
        for (let p = 0; p < puffs; p++) {
          const age = (t * 2 + p / puffs + ci * 0.13) % 1;
          const px = (ch.x + age * 0.022 + Math.sin(age * Math.PI * 3 + ci) * 0.004) * CANVAS_W;
          const py = (ch.y - age * ch.rise_norm) * CANVAS_H;
          const rad = 5 + age * 22;
          const alpha = Math.sin(age * Math.PI) * 0.14 * ch.intensity;
          if (alpha < 0.005) continue;
          const g = ctx.createRadialGradient(px, py, 0, px, py, rad);
          g.addColorStop(0, `rgba(220, 228, 242, ${alpha.toFixed(3)})`);
          g.addColorStop(1, "rgba(210, 220, 238, 0)");
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.arc(px, py, rad, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      ctx.restore();
    };

    const renderFrame = (ts: number) => {
      const dt = Math.min(0.1, (ts - lastTs) / 1000);
      lastTs = ts;
      const proj = projectRef.current;

      if (isPlayingRef.current) {
        tRef.current = (tRef.current + dt / Math.max(4, proj.loop_duration_sec)) % 1.0;
        if (ts - lastUiSync > 90) {
          lastUiSync = ts;
          onTimeTickRef.current(tRef.current);
        }
      }

      const canvas = canvasRef.current;
      const ctx = canvas?.getContext("2d");
      const bg = bgImgRef.current;
      if (canvas && ctx && bg) {
        const t = tRef.current;
        ctx.clearRect(0, 0, CANVAS_W, CANVAS_H);
        ctx.drawImage(bg, 0, 0, CANVAS_W, CANVAS_H);

        // 1. Lights & twinkling Christmas tree
        drawLights(ctx, proj, t);

        // 2. Chimney smoke
        drawSmoke(ctx, proj, t);

        // 3. Far snowfall behind moving subjects
        if (proj.snow.enabled && proj.snow.density > 0.01) {
          drawSnowLayer(ctx, "behind", t, proj.snow.style);
        }

        // 4. Depth-sorted 1/z vehicles & sidewalk walkers
        interface DrawItem {
          z: number;
          spec: SpriteSpec;
          img: HTMLImageElement;
          cx: number;
          cy: number;
          th: number;
          opacity: number;
          lane: PerspectiveLane;
        }
        const items: DrawItem[] = [];

        for (const lane of proj.lanes) {
          if (!lane.enabled || lane.sprites.length === 0) continue;
          const dz = lane.z_span / lane.count;
          const shift = t * (lane.slots_per_loop * dz);
          const zMax = lane.z_min + lane.z_span;
          const vpX = lane.vp.x * CANVAS_W;
          const vpY = lane.vp.y * CANVAS_H;
          const botX = lane.bottom.x * CANVAS_W;
          const botY = lane.bottom.y * CANVAS_H;

          for (let slot = 0; slot < lane.count; slot++) {
            const raw =
              lane.direction === "away"
                ? (((slot * dz + lane.phase_offset + shift) % lane.z_span) + lane.z_span) %
                  lane.z_span
                : (((slot * dz + lane.phase_offset - shift) % lane.z_span) + lane.z_span) %
                  lane.z_span;
            const z = lane.z_min + raw;
            const u = 1.0 / z;
            const cx = vpX + (botX - vpX) * u;
            let cy = vpY + (botY - vpY) * u;
            const th = lane.height_at_bottom_norm * CANVAS_H * u;
            if (lane.walk_bob_amp > 0 && lane.walk_steps_per_loop > 0) {
              const bob = Math.abs(
                Math.sin(Math.PI * lane.walk_steps_per_loop * t + slot * 1.7)
              );
              cy -= bob * (lane.walk_bob_amp * th);
            }
            const opacity = Math.max(0, Math.min(1, (zMax - z) / 1.8));
            if (opacity <= 0.01 || th < 6) continue;

            const spec = lane.sprites[slot % lane.sprites.length];
            const img = spriteMapRef.current.get(spriteUrl(proj.id, spec));
            if (!img) continue;
            items.push({ z, spec, img, cx, cy, th, opacity, lane });
          }
        }

        items.sort((a, b) => b.z - a.z);
        for (const it of items) {
          const tw = it.img.naturalWidth * (it.th / Math.max(1, it.img.naturalHeight));
          const x0 = it.cx - tw * 0.5;
          const y0 = it.cy - it.th * 0.94;
          if (x0 > CANVAS_W + 80 || y0 > CANVAS_H + 80 || x0 + tw < -80 || y0 + it.th < -80) {
            continue;
          }

          ctx.save();
          // Ground contact shadow
          ctx.globalAlpha = it.opacity * 0.52;
          const sg = ctx.createRadialGradient(
            it.cx,
            it.cy - it.th * 0.04,
            tw * 0.05,
            it.cx,
            it.cy - it.th * 0.04,
            tw * 0.52
          );
          sg.addColorStop(0, "rgba(10, 14, 24, 0.85)");
          sg.addColorStop(1, "rgba(10, 14, 24, 0)");
          ctx.fillStyle = sg;
          ctx.save();
          ctx.translate(it.cx, it.cy - it.th * 0.04);
          ctx.scale(1, 0.34);
          ctx.beginPath();
          ctx.arc(0, 0, tw * 0.52, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();

          // Warm headlight snow pool (vehicles only)
          if (it.spec.has_headlights) {
            ctx.globalCompositeOperation = "lighter";
            ctx.globalAlpha = it.opacity * 0.34;
            const hx = x0 + tw * (it.spec.headlight_offset_x + 0.14);
            const hy = y0 + it.th * (it.spec.headlight_offset_y + 0.42);
            const hr = Math.max(10, tw * 0.58);
            const hg = ctx.createRadialGradient(hx, hy, 2, hx, hy, hr);
            hg.addColorStop(0, "rgba(255, 218, 128, 0.95)");
            hg.addColorStop(0.5, "rgba(255, 190, 92, 0.40)");
            hg.addColorStop(1, "rgba(255, 175, 70, 0)");
            ctx.fillStyle = hg;
            ctx.beginPath();
            ctx.arc(hx, hy, hr, 0, Math.PI * 2);
            ctx.fill();
            ctx.globalCompositeOperation = "source-over";
          }

          // Painterly cutout sprite
          ctx.globalAlpha = it.opacity;
          ctx.drawImage(it.img, x0, y0, tw, it.th);
          ctx.restore();
        }

        // 5. Foreground bokeh snow (in front of moving vehicles)
        if (proj.snow.enabled && proj.snow.density > 0.01) {
          drawSnowLayer(ctx, "front", t, proj.snow.style);
        }

        // 6. Optional Slim Gold Frame
        if (proj.frame.enabled && frameImgRef.current) {
          ctx.drawImage(frameImgRef.current, 0, 0, CANVAS_W, CANVAS_H);
        }
      }

      rafId = window.requestAnimationFrame(renderFrame);
    };

    rafId = window.requestAnimationFrame(renderFrame);
    return () => window.cancelAnimationFrame(rafId);
  }, []);

  return (
    <div style={{ position: "relative", width: "100%", height: "100%" }}>
      <canvas
        ref={canvasRef}
        width={CANVAS_W}
        height={CANVAS_H}
        className="canvas-img"
      />
      {!assetsReady && (
        <div className="canvas-loading">Loading painting & cutouts...</div>
      )}
    </div>
  );
};
