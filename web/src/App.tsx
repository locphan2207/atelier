import React, { useCallback, useEffect, useRef, useState } from "react";
import type {
  HealthInfo,
  JobRecord,
  PerspectiveLane,
  ProjectSummary,
  SceneProject,
} from "./types";

type TabId = "fleet" | "atmosphere" | "export" | "generate";

type DragHandle =
  | { type: "vp"; laneIdx: number }
  | { type: "bottom"; laneIdx: number }
  | { type: "star" }
  | { type: "chimney"; idx: number };

const LANE_COLORS: Record<PerspectiveLane["kind"], string> = {
  tram: "#f59e0b",
  car: "#60a5fa",
  walker: "#4ade80",
};

export default function App() {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [project, setProject] = useState<SceneProject | null>(null);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [activeTab, setActiveTab] = useState<TabId>("fleet");
  const [tNorm, setTNorm] = useState<number>(0.16);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [showOverlay, setShowOverlay] = useState<boolean>(true);
  const [previewRev, setPreviewRev] = useState<number>(1);
  const [dirty, setDirty] = useState<boolean>(false);
  const [saving, setSaving] = useState<boolean>(false);
  const [toast, setToast] = useState<string | null>(null);

  // AI Generate form states
  const [bgPrompt, setBgPrompt] = useState<string>(
    "Snowy 1950s Parisian Christmas boulevard at blue hour, warm glowing cafe storefronts, ornate tall Christmas tree in the plaza, deep starry midnight sky"
  );
  const [spritePrompt, setSpritePrompt] = useState<string>(
    "1950s emerald green Parisian delivery van with warm brass headlights and snow-dusted roof"
  );
  const [spriteKind, setSpriteKind] = useState<"tram" | "car" | "walker">("car");
  const [spriteLaneId, setSpriteLaneId] = useState<string>("");
  const [musicPrompt, setMusicPrompt] = useState<string>(
    "Cozy 1950s Parisian Christmas jazz, warm upright bass, brushed snare, gentle grand piano and muted trumpet, fireplace winter lounge mood, instrumental only"
  );

  const dragRef = useRef<DragHandle | null>(null);
  const stageRef = useRef<HTMLDivElement | null>(null);

  const flash = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((cur) => (cur === msg ? null : cur));
    }, 3600);
  }, []);

  const loadJobs = useCallback(async (projId: string) => {
    const res = await fetch(`/api/projects/${projId}/jobs`);
    if (res.ok) {
      setJobs(await res.json());
    }
  }, []);

  const loadProject = useCallback(
    async (projId: string) => {
      const res = await fetch(`/api/projects/${projId}`);
      if (!res.ok) return;
      const data: SceneProject = await res.json();
      setProject(data);
      setDirty(false);
      setPreviewRev((r) => r + 1);
      if (data.lanes.length > 0) {
        setSpriteLaneId((prev) => prev || data.lanes[0].id);
      }
      await loadJobs(projId);
    },
    [loadJobs]
  );

  useEffect(() => {
    (async () => {
      const [hRes, pRes] = await Promise.all([
        fetch("/api/health"),
        fetch("/api/projects"),
      ]);
      if (hRes.ok) setHealth(await hRes.json());
      if (pRes.ok) {
        const list: ProjectSummary[] = await pRes.json();
        setProjects(list);
        if (list.length > 0) {
          await loadProject(list[0].id);
        }
      }
    })();
  }, [loadProject]);

  // Step preview frames while Play Preview is toggled on
  useEffect(() => {
    if (!isPlaying) return;
    const id = window.setInterval(() => {
      setTNorm((prev) => {
        const next = prev + 0.04;
        return next >= 1.0 ? Number((next - 1.0).toFixed(3)) : Number(next.toFixed(3));
      });
    }, 380);
    return () => window.clearInterval(id);
  }, [isPlaying]);

  // Poll active background jobs
  useEffect(() => {
    if (!project) return;
    const hasActive = jobs.some((j) => j.status === "queued" || j.status === "running");
    if (!hasActive) return;
    const id = window.setInterval(async () => {
      const res = await fetch(`/api/projects/${project.id}/jobs`);
      if (res.ok) {
        const updated: JobRecord[] = await res.json();
        setJobs(updated);
        const justFinishedGen = updated.some(
          (j) =>
            j.kind.startsWith("generate:") &&
            j.status === "completed" &&
            jobs.find((old) => old.id === j.id)?.status !== "completed"
        );
        if (justFinishedGen) {
          await loadProject(project.id);
          flash("Vertex AI asset added to project");
        }
      }
    }, 1500);
    return () => window.clearInterval(id);
  }, [jobs, project, loadProject, flash]);

  const mutateProject = (updater: (draft: SceneProject) => SceneProject) => {
    setProject((prev) => {
      if (!prev) return prev;
      return updater(prev);
    });
    setDirty(true);
  };

  const saveProject = async (override?: SceneProject) => {
    const target = override ?? project;
    if (!target) return;
    setSaving(true);
    try {
      const res = await fetch(`/api/projects/${target.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(target),
      });
      if (!res.ok) throw new Error(await res.text());
      const saved: SceneProject = await res.json();
      setProject(saved);
      setDirty(false);
      setPreviewRev((r) => r + 1);
      flash("Scene saved & preview refreshed");
    } catch (err) {
      flash(`Save failed: ${String(err)}`);
    } finally {
      setSaving(false);
    }
  };

  const handleUpload = async (
    kind: "background" | "sprite" | "frame" | "audio" | "sfx",
    file: File,
    laneId?: string
  ) => {
    if (!project) return;
    const fd = new FormData();
    fd.append("file", file);
    if (laneId) fd.append("lane_id", laneId);
    const res = await fetch(`/api/projects/${project.id}/upload/${kind}`, {
      method: "POST",
      body: fd,
    });
    if (!res.ok) {
      flash(`Upload failed: ${await res.text()}`);
      return;
    }
    const data = await res.json();
    setProject(data.project);
    setDirty(false);
    setPreviewRev((r) => r + 1);
    flash(`Uploaded ${kind}: ${file.name}`);
  };

  const triggerRender = async (
    mode: "preview_20s" | "release_10m" | "release_1h" | "release_3h" | "short_9x16"
  ) => {
    if (!project) return;
    if (dirty) {
      await saveProject();
    }
    const res = await fetch(`/api/projects/${project.id}/render`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode }),
    });
    if (!res.ok) {
      flash(`Render error: ${await res.text()}`);
      return;
    }
    const job: JobRecord = await res.json();
    setJobs((prev) => [job, ...prev]);
    setActiveTab("export");
    flash(`Started ${mode.replace("_", " ")} job`);
  };

  const triggerGenerate = async (target: "background" | "sprite" | "music") => {
    if (!project) return;
    let body: Record<string, unknown> = {};
    if (target === "background") {
      body = { prompt: bgPrompt };
    } else if (target === "sprite") {
      body = { prompt: spritePrompt, kind: spriteKind, lane_id: spriteLaneId || null };
    } else {
      body = { prompt: musicPrompt };
    }
    const res = await fetch(`/api/projects/${project.id}/generate/${target}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      flash(`Generation error: ${await res.text()}`);
      return;
    }
    const job: JobRecord = await res.json();
    setJobs((prev) => [job, ...prev]);
    flash(`Vertex AI ${target} generation queued`);
  };

  const addNewLane = (kind: "tram" | "car" | "walker") => {
    if (!project) return;
    const count = project.lanes.length + 1;
    const newLane: PerspectiveLane = {
      id: `${kind}_lane_${count}`,
      label:
        kind === "walker"
          ? `Sidewalk Walkers ${count}`
          : kind === "tram"
            ? `Tram Rail ${count}`
            : `Avenue Lane ${count}`,
      kind,
      enabled: true,
      direction: "toward",
      vp: { x: 0.22, y: 0.255 },
      bottom: { x: kind === "walker" ? 0.18 : 0.45, y: 1.0 },
      z_min: kind === "walker" ? 0.75 : 0.66,
      z_span: kind === "walker" ? 9.5 : 10.8,
      count: kind === "walker" ? 4 : 5,
      slots_per_loop: kind === "walker" ? 1 : 2,
      phase_offset: 0.15,
      height_at_bottom_norm: kind === "tram" ? 0.36 : kind === "walker" ? 0.15 : 0.2,
      walk_bob_amp: kind === "walker" ? 0.018 : 0.0,
      walk_steps_per_loop: kind === "walker" ? 20 : 0,
      sprites: [],
    };
    mutateProject((p) => ({ ...p, lanes: [...p.lanes, newLane] }));
  };

  // Interactive SVG handle dragging
  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragRef.current || !stageRef.current || !project) return;
    const rect = stageRef.current.getBoundingClientRect();
    const nx = Math.max(0.0, Math.min(1.0, (e.clientX - rect.left) / rect.width));
    const ny = Math.max(0.0, Math.min(1.0, (e.clientY - rect.top) / rect.height));
    const handle = dragRef.current;

    if (handle.type === "vp") {
      mutateProject((p) => ({
        ...p,
        lanes: p.lanes.map((lane, i) =>
          i === handle.laneIdx ? { ...lane, vp: { x: nx, y: ny } } : lane
        ),
      }));
    } else if (handle.type === "bottom") {
      mutateProject((p) => ({
        ...p,
        lanes: p.lanes.map((lane, i) =>
          i === handle.laneIdx ? { ...lane, bottom: { x: nx, y: ny } } : lane
        ),
      }));
    } else if (handle.type === "star") {
      mutateProject((p) => ({
        ...p,
        lights: { ...p.lights, star_point: { x: nx, y: ny } },
      }));
    } else if (handle.type === "chimney") {
      mutateProject((p) => ({
        ...p,
        chimneys: p.chimneys.map((c, i) => (i === handle.idx ? { ...c, x: nx, y: ny } : c)),
      }));
    }
  };

  const onPointerUp = () => {
    if (dragRef.current) {
      dragRef.current = null;
    }
  };

  if (!project) {
    return (
      <div className="studio-shell" style={{ placeItems: "center" }}>
        <div style={{ color: "var(--gold)", fontSize: 15 }}>Loading Atelier Web Studio...</div>
      </div>
    );
  }

  const previewUrl = `/api/projects/${project.id}/preview-frame?t=${tNorm.toFixed(3)}&width=960&rev=${previewRev}`;

  return (
    <div className="studio-shell" onPointerMove={onPointerMove} onPointerUp={onPointerUp}>
      {/* Top Bar */}
      <header className="topbar">
        <div className="brand-group">
          <div className="brand">
            <span className="brand-title">Atelier</span>
            <span className="brand-sub">Living Oil Painting Studio</span>
          </div>
          <select
            className="project-select"
            value={project.id}
            onChange={(e) => loadProject(e.target.value)}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </select>
        </div>

        <div className="topbar-actions">
          {health && (
            <span className={`pill ${health.ffmpeg ? "ok" : ""}`}>
              <span className="dot" />
              {health.ffmpeg ? "FFmpeg Ready" : "FFmpeg Missing"} · {health.gcp_project}
            </span>
          )}
          <button
            className="btn"
            onClick={() => saveProject()}
            disabled={saving || !dirty}
          >
            {saving ? "Saving..." : dirty ? "Save & Apply *" : "Saved"}
          </button>
          <button
            className="btn btn-gold"
            onClick={() => triggerRender("preview_20s")}
          >
            Render 20s Loop
          </button>
        </div>
      </header>

      {/* Main Workspace */}
      <div className="workspace-grid">
        {/* Left: Live 16:9 Stage & Calibration Overlay */}
        <section className="stage-column">
          <div className="stage-toolbar">
            <div className="stage-meta">
              <strong style={{ color: "var(--text-main)", fontSize: 14 }}>{project.title}</strong>
              <span>·</span>
              <span>
                {project.resolution.toUpperCase()} · {project.fps} fps · {project.loop_duration_sec}s seamless loop
              </span>
              <span>·</span>
              <span>{project.frame.enabled ? "Slim Gold Frame ON" : "Frameless Full-Bleed"}</span>
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                className="btn btn-sm"
                onClick={() => setShowOverlay((v) => !v)}
              >
                {showOverlay ? "Hide Calibration Rays" : "Show Calibration Rays"}
              </button>
              <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                Replace Canvas PNG
                <input
                  type="file"
                  accept="image/*"
                  hidden
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleUpload("background", f);
                  }}
                />
              </label>
            </div>
          </div>

          <div className="canvas-frame" ref={stageRef}>
            <img className="canvas-img" src={previewUrl} alt="Live Atelier composite preview" />
            <div className="canvas-badge">
              t = {(tNorm * project.loop_duration_sec).toFixed(2)}s / {project.loop_duration_sec}s
              {dirty ? " · Unsaved calibration" : ""}
            </div>

            {showOverlay && (
              <svg className="canvas-svg" viewBox="0 0 1000 562.5" preserveAspectRatio="none">
                {/* Tree Box */}
                {project.lights.tree_enabled && (
                  <rect
                    x={project.lights.tree_box.x0 * 1000}
                    y={project.lights.tree_box.y0 * 562.5}
                    width={(project.lights.tree_box.x1 - project.lights.tree_box.x0) * 1000}
                    height={(project.lights.tree_box.y1 - project.lights.tree_box.y0) * 562.5}
                    fill="rgba(251, 191, 36, 0.06)"
                    stroke="#fbbf24"
                    strokeDasharray="6 4"
                    strokeWidth="1.4"
                  />
                )}

                {/* Star Glint Pin */}
                {project.lights.tree_enabled && (
                  <circle
                    className="handle"
                    cx={project.lights.star_point.x * 1000}
                    cy={project.lights.star_point.y * 562.5}
                    r="8"
                    fill="#fef08a"
                    stroke="#0b0e15"
                    strokeWidth="2"
                    onPointerDown={(e) => {
                      e.stopPropagation();
                      dragRef.current = { type: "star" };
                    }}
                  >
                    <title>Drag Christmas Tree Star Glint</title>
                  </circle>
                )}

                {/* Chimney Smoke Pins */}
                {project.chimneys.map((ch, idx) => (
                  <g key={idx}>
                    <line
                      x1={ch.x * 1000}
                      y1={ch.y * 562.5}
                      x2={(ch.x + 0.014) * 1000}
                      y2={(ch.y - ch.rise_norm) * 562.5}
                      stroke="rgba(226, 232, 240, 0.55)"
                      strokeDasharray="3 3"
                      strokeWidth="1.5"
                    />
                    <circle
                      className="handle"
                      cx={ch.x * 1000}
                      cy={ch.y * 562.5}
                      r="5.5"
                      fill="#e2e8f0"
                      stroke="#0b0e15"
                      strokeWidth="1.5"
                      onPointerDown={(e) => {
                        e.stopPropagation();
                        dragRef.current = { type: "chimney", idx };
                      }}
                    >
                      <title>Drag Chimney #{idx + 1}</title>
                    </circle>
                  </g>
                ))}

                {/* Perspective Lanes */}
                {project.lanes.map((lane, idx) => {
                  const col = LANE_COLORS[lane.kind];
                  const opacity = lane.enabled ? 0.92 : 0.35;
                  return (
                    <g key={lane.id} opacity={opacity}>
                      <line
                        x1={lane.vp.x * 1000}
                        y1={lane.vp.y * 562.5}
                        x2={lane.bottom.x * 1000}
                        y2={lane.bottom.y * 562.5}
                        stroke={col}
                        strokeWidth="2.4"
                        strokeDasharray={lane.enabled ? undefined : "6 5"}
                      />
                      <circle
                        className="handle"
                        cx={lane.vp.x * 1000}
                        cy={lane.vp.y * 562.5}
                        r="7"
                        fill={col}
                        stroke="#0b0e15"
                        strokeWidth="2"
                        onPointerDown={(e) => {
                          e.stopPropagation();
                          dragRef.current = { type: "vp", laneIdx: idx };
                        }}
                      >
                        <title>{lane.label} — Vanishing Point</title>
                      </circle>
                      <circle
                        className="handle"
                        cx={lane.bottom.x * 1000}
                        cy={lane.bottom.y * 562.5}
                        r="8"
                        fill="#0b0e15"
                        stroke={col}
                        strokeWidth="3"
                        onPointerDown={(e) => {
                          e.stopPropagation();
                          dragRef.current = { type: "bottom", laneIdx: idx };
                        }}
                      >
                        <title>{lane.label} — Foreground Exit Point</title>
                      </circle>
                    </g>
                  );
                })}
              </svg>
            )}
          </div>

          {/* Scrub & Playback Bar */}
          <div className="scrubber-bar">
            <button
              className="btn btn-sm"
              onClick={() => setIsPlaying((p) => !p)}
              style={{ minWidth: 112 }}
            >
              {isPlaying ? "Pause Preview" : "Play Preview"}
            </button>
            <input
              type="range"
              min={0}
              max={0.99}
              step={0.01}
              value={tNorm}
              onChange={(e) => {
                setIsPlaying(false);
                setTNorm(parseFloat(e.target.value));
              }}
            />
            <span className="mono">{Math.round(tNorm * 100)}%</span>
          </div>

          <div className="legend-row">
            <span className="legend-chip">
              <span className="legend-swatch" style={{ background: "#f59e0b" }} />
              Tram Rail Ray
            </span>
            <span className="legend-chip">
              <span className="legend-swatch" style={{ background: "#60a5fa" }} />
              Vehicle Avenue Ray
            </span>
            <span className="legend-chip">
              <span className="legend-swatch" style={{ background: "#4ade80" }} />
              Sidewalk Walker Ray
            </span>
            <span className="legend-chip">
              <span className="legend-swatch" style={{ background: "#fef08a" }} />
              Treetop Star & Twinkle Box
            </span>
            <span className="legend-chip">
              <span className="legend-swatch" style={{ background: "#e2e8f0" }} />
              Chimney Smoke Pins (drag any node, then click Save & Apply)
            </span>
          </div>
        </section>

        {/* Right: Inspector Tabs */}
        <aside className="inspector">
          <nav className="tab-bar">
            {(
              [
                ["fleet", "Fleet & People"],
                ["atmosphere", "Lights & Frame"],
                ["export", "Audio & Export"],
                ["generate", "AI Generate"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                className={`tab-btn ${activeTab === id ? "active" : ""}`}
                onClick={() => setActiveTab(id)}
              >
                {label}
              </button>
            ))}
          </nav>

          <div className="inspector-body">
            {/* TAB 1: FLEET & SIDEWALK WALKERS */}
            {activeTab === "fleet" && (
              <>
                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">1-Point Perspective Lanes</h3>
                    <div style={{ display: "flex", gap: 6 }}>
                      <button className="btn btn-sm" onClick={() => addNewLane("car")}>
                        + Car Lane
                      </button>
                      <button className="btn btn-sm" onClick={() => addNewLane("walker")}>
                        + Walkers
                      </button>
                    </div>
                  </div>
                  <div className="card-sub">
                    Every lane follows exact pinhole 1/z scaling: tiny at the vanishing point, smoothly growing larger toward the bottom edge with zero mid-street dissolving.
                  </div>
                </div>

                {project.lanes.map((lane, lIdx) => (
                  <div className="card" key={lane.id}>
                    <div className="card-head">
                      <label style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 600, fontSize: 13 }}>
                        <input
                          type="checkbox"
                          checked={lane.enabled}
                          onChange={(e) =>
                            mutateProject((p) => ({
                              ...p,
                              lanes: p.lanes.map((l, i) =>
                                i === lIdx ? { ...l, enabled: e.target.checked } : l
                              ),
                            }))
                          }
                        />
                        <span
                          className="legend-swatch"
                          style={{ background: LANE_COLORS[lane.kind] }}
                        />
                        {lane.label}
                      </label>
                      <span className="pill">{lane.kind}</span>
                    </div>

                    <div className="field-grid">
                      <div className="field-col">
                        <span>Count ({lane.count})</span>
                        <input
                          type="range"
                          min={1}
                          max={12}
                          value={lane.count}
                          onChange={(e) =>
                            mutateProject((p) => ({
                              ...p,
                              lanes: p.lanes.map((l, i) =>
                                i === lIdx ? { ...l, count: parseInt(e.target.value, 10) } : l
                              ),
                            }))
                          }
                        />
                      </div>
                      <div className="field-col">
                        <span>Speed (slots/loop: {lane.slots_per_loop})</span>
                        <input
                          type="range"
                          min={1}
                          max={6}
                          value={lane.slots_per_loop}
                          onChange={(e) =>
                            mutateProject((p) => ({
                              ...p,
                              lanes: p.lanes.map((l, i) =>
                                i === lIdx
                                  ? { ...l, slots_per_loop: parseInt(e.target.value, 10) }
                                  : l
                              ),
                            }))
                          }
                        />
                      </div>
                      <div className="field-col">
                        <span>Direction</span>
                        <select
                          value={lane.direction}
                          onChange={(e) =>
                            mutateProject((p) => ({
                              ...p,
                              lanes: p.lanes.map((l, i) =>
                                i === lIdx
                                  ? { ...l, direction: e.target.value as "toward" | "away" }
                                  : l
                              ),
                            }))
                          }
                        >
                          <option value="toward">Toward Viewer (grows larger)</option>
                          <option value="away">Away Into Distance</option>
                        </select>
                      </div>
                      <div className="field-col">
                        <span>Scale at Bottom ({Math.round(lane.height_at_bottom_norm * 100)}%)</span>
                        <input
                          type="range"
                          min={0.08}
                          max={0.5}
                          step={0.01}
                          value={lane.height_at_bottom_norm}
                          onChange={(e) =>
                            mutateProject((p) => ({
                              ...p,
                              lanes: p.lanes.map((l, i) =>
                                i === lIdx
                                  ? { ...l, height_at_bottom_norm: parseFloat(e.target.value) }
                                  : l
                              ),
                            }))
                          }
                        />
                      </div>
                    </div>

                    {lane.kind === "walker" && (
                      <div className="field-row">
                        <span>Walk Stride Bob ({(lane.walk_bob_amp * 100).toFixed(1)}%)</span>
                        <input
                          type="range"
                          min={0}
                          max={0.04}
                          step={0.002}
                          value={lane.walk_bob_amp}
                          onChange={(e) =>
                            mutateProject((p) => ({
                              ...p,
                              lanes: p.lanes.map((l, i) =>
                                i === lIdx ? { ...l, walk_bob_amp: parseFloat(e.target.value) } : l
                              ),
                            }))
                          }
                        />
                      </div>
                    )}

                    <div className="sprite-list">
                      {lane.sprites.length === 0 ? (
                        <div className="card-sub">
                          No cutouts attached yet — upload a PNG or generate one in the AI Generate tab.
                        </div>
                      ) : (
                        lane.sprites.map((sp, sIdx) => (
                          <div className="sprite-row" key={sp.id}>
                            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                              <img
                                className="sprite-thumb"
                                src={`/api/projects/${project.id}/asset?path=${encodeURIComponent(sp.path)}`}
                                alt={sp.label}
                              />
                              <div>
                                <div>{sp.label}</div>
                                <label style={{ fontSize: 11, color: "var(--text-muted)", display: "flex", gap: 6 }}>
                                  <input
                                    type="checkbox"
                                    checked={sp.flip_x}
                                    onChange={(e) =>
                                      mutateProject((p) => ({
                                        ...p,
                                        lanes: p.lanes.map((l, i) =>
                                          i === lIdx
                                            ? {
                                                ...l,
                                                sprites: l.sprites.map((s, j) =>
                                                  j === sIdx ? { ...s, flip_x: e.target.checked } : s
                                                ),
                                              }
                                            : l
                                        ),
                                      }))
                                    }
                                  />
                                  Mirror X
                                </label>
                              </div>
                            </div>
                            <button
                              className="btn btn-sm btn-danger"
                              onClick={() =>
                                mutateProject((p) => ({
                                  ...p,
                                  lanes: p.lanes.map((l, i) =>
                                    i === lIdx
                                      ? { ...l, sprites: l.sprites.filter((_, j) => j !== sIdx) }
                                      : l
                                  ),
                                }))
                              }
                            >
                              Remove
                            </button>
                          </div>
                        ))
                      )}
                    </div>

                    <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                      + Upload {lane.kind === "walker" ? "Walker" : "Vehicle"} PNG
                      <input
                        type="file"
                        accept="image/*"
                        hidden
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) handleUpload("sprite", f, lane.id);
                        }}
                      />
                    </label>
                  </div>
                ))}
              </>
            )}

            {/* TAB 2: LIGHTS, SNOW & FRAME */}
            {activeTab === "atmosphere" && (
              <>
                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Shining House & Shopfront Lights</h3>
                    <input
                      type="checkbox"
                      checked={project.lights.window_glow_enabled}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          lights: { ...p.lights, window_glow_enabled: e.target.checked },
                        }))
                      }
                    />
                  </div>
                  <div className="field-row">
                    <span>Warm Window Breath ({project.lights.window_glow_intensity.toFixed(2)})</span>
                    <input
                      type="range"
                      min={0}
                      max={2.2}
                      step={0.05}
                      value={project.lights.window_glow_intensity}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          lights: {
                            ...p.lights,
                            window_glow_intensity: parseFloat(e.target.value),
                          },
                        }))
                      }
                    />
                  </div>
                </div>

                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Christmas Tree Lights & Star Glint</h3>
                    <input
                      type="checkbox"
                      checked={project.lights.tree_enabled}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          lights: { ...p.lights, tree_enabled: e.target.checked },
                        }))
                      }
                    />
                  </div>
                  <div className="field-row">
                    <span>Tree Twinkle ({project.lights.tree_twinkle_intensity.toFixed(2)})</span>
                    <input
                      type="range"
                      min={0}
                      max={2.2}
                      step={0.05}
                      value={project.lights.tree_twinkle_intensity}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          lights: {
                            ...p.lights,
                            tree_twinkle_intensity: parseFloat(e.target.value),
                          },
                        }))
                      }
                    />
                  </div>
                  <div className="field-row">
                    <span>4-Point Star Glint ({project.lights.star_glint_intensity.toFixed(2)})</span>
                    <input
                      type="range"
                      min={0}
                      max={2.2}
                      step={0.05}
                      value={project.lights.star_glint_intensity}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          lights: {
                            ...p.lights,
                            star_glint_intensity: parseFloat(e.target.value),
                          },
                        }))
                      }
                    />
                  </div>
                </div>

                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Depth-Sorted Snowfall</h3>
                    <input
                      type="checkbox"
                      checked={project.snow.enabled}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          snow: { ...p.snow, enabled: e.target.checked },
                        }))
                      }
                    />
                  </div>
                  <div className="field-row">
                    <span>Snow Density ({Math.round(project.snow.density * 100)}%)</span>
                    <input
                      type="range"
                      min={0}
                      max={2.2}
                      step={0.1}
                      value={project.snow.density}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          snow: { ...p.snow, density: parseFloat(e.target.value) },
                        }))
                      }
                    />
                  </div>
                  <div className="field-row">
                    <span>Flake Style</span>
                    <select
                      style={{ width: 170 }}
                      value={project.snow.style}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          snow: { ...p.snow, style: e.target.value as "storybook" | "soft" },
                        }))
                      }
                    >
                      <option value="storybook">Storybook Oil Dots</option>
                      <option value="soft">Soft Bokeh Flakes</option>
                    </select>
                  </div>
                </div>

                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Optional Slim Gold Frame (~3%)</h3>
                    <input
                      type="checkbox"
                      checked={project.frame.enabled}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          frame: { ...p.frame, enabled: e.target.checked },
                        }))
                      }
                    />
                  </div>
                  <div className="card-sub">
                    Frameless full-bleed is the default. Toggle ON and upload a slim gilded border image to add a gallery frame with inner drop shadow.
                  </div>
                  <div className="field-row">
                    <span>Inner Shadow ({Math.round(project.frame.shadow_strength * 100)}%)</span>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={project.frame.shadow_strength}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          frame: { ...p.frame, shadow_strength: parseFloat(e.target.value) },
                        }))
                      }
                    />
                  </div>
                  <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                    Upload Slim Frame Image
                    <input
                      type="file"
                      accept="image/*"
                      hidden
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleUpload("frame", f);
                      }}
                    />
                  </label>
                </div>
              </>
            )}

            {/* TAB 3: AUDIO & EXPORT */}
            {activeTab === "export" && (
              <>
                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Soundtrack Mastering (-15 LUFS)</h3>
                    <span className="pill">{project.audio.tracks.length} tracks</span>
                  </div>
                  <div className="field-grid">
                    <div className="field-col">
                      <span>Target Loudness (LUFS)</span>
                      <input
                        type="number"
                        step={0.5}
                        value={project.audio.target_lufs}
                        onChange={(e) =>
                          mutateProject((p) => ({
                            ...p,
                            audio: { ...p.audio, target_lufs: parseFloat(e.target.value) || -15 },
                          }))
                        }
                      />
                    </div>
                    <div className="field-col">
                      <span>Crossfade (seconds)</span>
                      <input
                        type="number"
                        step={0.5}
                        value={project.audio.crossfade_sec}
                        onChange={(e) =>
                          mutateProject((p) => ({
                            ...p,
                            audio: { ...p.audio, crossfade_sec: parseFloat(e.target.value) || 4 },
                          }))
                        }
                      />
                    </div>
                  </div>
                  {project.audio.tracks.length > 0 && (
                    <div className="sprite-list">
                      {project.audio.tracks.map((tr, idx) => (
                        <div className="sprite-row" key={tr + idx}>
                          <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
                            {tr.split("/").pop()}
                          </span>
                          <button
                            className="btn btn-sm btn-danger"
                            onClick={() =>
                              mutateProject((p) => ({
                                ...p,
                                audio: {
                                  ...p.audio,
                                  tracks: p.audio.tracks.filter((_, i) => i !== idx),
                                },
                              }))
                            }
                          >
                            Remove
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                  <div style={{ display: "flex", gap: 8 }}>
                    <label className="btn btn-sm" style={{ flex: 1, cursor: "pointer" }}>
                      + Upload Jazz Track (WAV/MP3)
                      <input
                        type="file"
                        accept="audio/*"
                        hidden
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) handleUpload("audio", f);
                        }}
                      />
                    </label>
                    <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                      + Ambient SFX
                      <input
                        type="file"
                        accept="audio/*"
                        hidden
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) handleUpload("sfx", f);
                        }}
                      />
                    </label>
                  </div>
                </div>

                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">YouTube Release Export</h3>
                    <select
                      style={{ width: 92 }}
                      value={project.resolution}
                      onChange={(e) =>
                        mutateProject((p) => ({
                          ...p,
                          resolution: e.target.value as "1080p" | "4k",
                        }))
                      }
                    >
                      <option value="1080p">1080p</option>
                      <option value="4k">4K UHD</option>
                    </select>
                  </div>
                  <div className="card-sub">
                    Zero-re-encode FFmpeg muxing builds 1-hour & 3-hour masters in ~1–2 minutes with thumbnail PNG + YouTube SEO JSON.
                  </div>
                  <div className="export-grid">
                    <button className="btn" onClick={() => triggerRender("preview_20s")}>
                      20s Seamless Loop
                    </button>
                    <button className="btn" onClick={() => triggerRender("release_10m")}>
                      10-Min Preview
                    </button>
                    <button className="btn btn-gold" onClick={() => triggerRender("release_1h")}>
                      1-Hour Master (Default)
                    </button>
                    <button className="btn" onClick={() => triggerRender("release_3h")}>
                      3-Hour Marathon
                    </button>
                  </div>
                  <button className="btn" onClick={() => triggerRender("short_9x16")}>
                    Export 9:16 Vertical YouTube Short
                  </button>
                </div>

                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Render & Generation Jobs</h3>
                    <span className="pill">{jobs.length}</span>
                  </div>
                  {jobs.length === 0 ? (
                    <div className="card-sub">No jobs yet. Start a render or AI generation above.</div>
                  ) : (
                    jobs.map((job) => (
                      <div className="job-card" key={job.id}>
                        <div className="card-head">
                          <strong>{job.kind}</strong>
                          <span className={`pill ${job.status === "completed" ? "ok" : ""}`}>
                            {job.status} · {Math.round(job.progress * 100)}%
                          </span>
                        </div>
                        <div className="card-sub">{job.message}</div>
                        <div className="progress-track">
                          <div
                            className="progress-fill"
                            style={{ width: `${Math.round(job.progress * 100)}%` }}
                          />
                        </div>
                        {Object.keys(job.outputs).length > 0 && (
                          <div className="output-links">
                            {Object.entries(job.outputs).map(([k, relPath]) => (
                              <a
                                key={k}
                                className="output-link"
                                href={`/api/projects/${project.id}/asset?path=${encodeURIComponent(relPath)}`}
                                target="_blank"
                                rel="noreferrer"
                              >
                                Download {k}
                              </a>
                            ))}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </>
            )}

            {/* TAB 4: VERTEX AI GENERATION */}
            {activeTab === "generate" && (
              <>
                <div className="card">
                  <h3 className="card-title">Generate Empty-Road Impasto Canvas</h3>
                  <div className="card-sub">
                    Creates a new 16:9 1-point perspective painting via Vertex AI (project: {health?.gcp_project ?? "atelier-living-art"}) with an empty avenue ready for moving traffic.
                  </div>
                  <textarea value={bgPrompt} onChange={(e) => setBgPrompt(e.target.value)} />
                  <button className="btn btn-gold" onClick={() => triggerGenerate("background")}>
                    Generate Painting Canvas
                  </button>
                </div>

                <div className="card">
                  <h3 className="card-title">Generate New Vehicle or Walking Couple</h3>
                  <div className="card-sub">
                    Generates a style-matched impasto cutout on pure #00FF00 chroma key and attaches it to the selected perspective lane.
                  </div>
                  <div className="field-grid">
                    <div className="field-col">
                      <span>Subject Type</span>
                      <select
                        value={spriteKind}
                        onChange={(e) =>
                          setSpriteKind(e.target.value as "tram" | "car" | "walker")
                        }
                      >
                        <option value="car">Vintage Car / Van / Bus</option>
                        <option value="tram">Vintage Trolley / Tram</option>
                        <option value="walker">Sidewalk Strolling People</option>
                      </select>
                    </div>
                    <div className="field-col">
                      <span>Target Lane</span>
                      <select
                        value={spriteLaneId}
                        onChange={(e) => setSpriteLaneId(e.target.value)}
                      >
                        {project.lanes.map((l) => (
                          <option key={l.id} value={l.id}>
                            {l.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <textarea value={spritePrompt} onChange={(e) => setSpritePrompt(e.target.value)} />
                  <button className="btn btn-gold" onClick={() => triggerGenerate("sprite")}>
                    Generate Cutout Sprite
                  </button>
                </div>

                <div className="card">
                  <h3 className="card-title">Generate Vintage Jazz Soundtrack Track</h3>
                  <div className="card-sub">
                    Generates a 48 kHz instrumental jazz stem via Vertex AI and appends it to your mastering playlist.
                  </div>
                  <textarea value={musicPrompt} onChange={(e) => setMusicPrompt(e.target.value)} />
                  <button className="btn btn-gold" onClick={() => triggerGenerate("music")}>
                    Generate Jazz Track
                  </button>
                </div>
              </>
            )}
          </div>
        </aside>
      </div>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
