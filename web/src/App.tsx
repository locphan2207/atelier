import React, { useCallback, useEffect, useRef, useState } from "react";
import { LiveStageCanvas } from "./LiveStageCanvas";
import type {
  JobRecord,
  PerspectiveLane,
  ProjectSummary,
  SceneProject,
  SpritePreset,
  SpriteSpec,
} from "./types";

type TabId = "motion" | "atmosphere" | "export";
type StageMode = "live" | "edit" | "video";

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

const FALLBACK_SPRITE_PRESETS: SpritePreset[] = [
  {
    id: "delivery_van",
    label: "Holiday Delivery Van",
    kind: "car",
    subtype: "delivery_van",
    prompt:
      "1950s deep pine-green Parisian holiday delivery van with cream trim, crimson wreath on the grille, warm brass headlights, and snow-dusted roof",
  },
  {
    id: "parisian_taxi",
    label: "Classic Parisian Taxi",
    kind: "car",
    subtype: "parisian_taxi",
    prompt:
      "1950s classic black-and-ochre Parisian taxi with glowing golden roof TAXI lantern, rounded fenders, chrome grille, and warm round headlights",
  },
  {
    id: "holiday_bus",
    label: "Festive Vintage Bus",
    kind: "car",
    subtype: "holiday_bus",
    prompt:
      "1950s burgundy-and-cream European vintage city bus with warm glowing golden passenger windows, festive front garland, and snow-capped roof",
  },
  {
    id: "horse_carriage",
    label: "Horse-Drawn Carriage",
    kind: "car",
    subtype: "horse_carriage",
    prompt:
      "vintage midnight-navy and antique-brass horse-drawn winter carriage with glowing warm side lanterns, spoked wheels, and harnessed chestnut horse",
  },
  {
    id: "walker_couple",
    label: "Strolling Winter Couple",
    kind: "walker",
    subtype: "walker_couple",
    prompt:
      "cozy 1950s Parisian couple strolling arm-in-arm in tailored navy and teal wool winter overcoats, scarves, beret, and winter boots",
  },
  {
    id: "walker_gentleman",
    label: "Gentleman in Overcoat",
    kind: "walker",
    subtype: "walker_solo",
    prompt:
      "1950s European gentleman strolling in a warm camel wool overcoat, burgundy scarf, dark fedora hat, leather satchel, and winter boots",
  },
  {
    id: "walker_lady",
    label: "Lady in Crimson Coat",
    kind: "walker",
    subtype: "walker_solo",
    prompt:
      "1950s Parisian lady strolling in a flared crimson wool winter coat with cream fur collar, beret, handbag, and winter boots",
  },
  {
    id: "vintage_tram",
    label: "Crimson Vintage Tram",
    kind: "tram",
    subtype: "tram",
    prompt:
      "1950s crimson-and-cream European vintage streetcar trolley with glowing golden passenger windows, brass headlight, snow-capped roof, and pantograph pole",
  },
];

function thumbUrl(projectId: string, sp: SpriteSpec): string {
  const params = new URLSearchParams({
    path: sp.path,
    flip_x: String(sp.flip_x),
    despill: String(sp.despill_windshield),
    thresh: String(sp.green_thresh),
    max_h: "120",
  });
  return `/api/projects/${projectId}/sprite-rgba?${params.toString()}`;
}

function downloadAssetUrl(projectId: string, relPath: string): string {
  return `/api/projects/${projectId}/asset?path=${encodeURIComponent(relPath)}&download=1`;
}

export default function App() {
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [project, setProject] = useState<SceneProject | null>(null);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [spritePresets, setSpritePresets] = useState<SpritePreset[]>(FALLBACK_SPRITE_PRESETS);
  const [activeTab, setActiveTab] = useState<TabId>("motion");
  const [stageMode, setStageMode] = useState<StageMode>("live");
  const [isPlaying, setIsPlaying] = useState<boolean>(true);
  const [audioOn, setAudioOn] = useState<boolean>(false);
  const [tNorm, setTNorm] = useState<number>(0.12);
  const [saveState, setSaveState] = useState<"saved" | "saving" | "unsaved">("saved");
  const [toast, setToast] = useState<string | null>(null);

  // Selected rendered MP4 job to watch in the embedded <video> player
  const [selectedVideoJobId, setSelectedVideoJobId] = useState<string | null>(null);

  // AI Generate forms
  const [aiPanel, setAiPanel] = useState<"none" | "background" | "sprite" | "music">("none");
  const [bgPrompt, setBgPrompt] = useState<string>(
    "Snowy 1950s Parisian Christmas boulevard at blue hour, warm glowing cafe storefronts, ornate tall Christmas tree in the plaza, deep starry midnight sky"
  );
  const [bgRefDataUrl, setBgRefDataUrl] = useState<string | null>(null);
  const [bgEmptyForeground, setBgEmptyForeground] = useState<boolean>(true);
  const [spritePrompt, setSpritePrompt] = useState<string>(FALLBACK_SPRITE_PRESETS[0].prompt);
  const [spriteRefDataUrl, setSpriteRefDataUrl] = useState<string | null>(null);
  const [spriteMatchBackground, setSpriteMatchBackground] = useState<boolean>(true);
  const [spriteKind, setSpriteKind] = useState<"tram" | "car" | "walker">("car");
  const [spriteSubtype, setSpriteSubtype] = useState<string>("delivery_van");
  const [spriteLabel, setSpriteLabel] = useState<string>(FALLBACK_SPRITE_PRESETS[0].label);
  const [spriteLaneId, setSpriteLaneId] = useState<string>("");
  const [musicPrompt, setMusicPrompt] = useState<string>(
    "Cozy 1950s Parisian Christmas jazz, warm upright bass, brushed snare, gentle grand piano and muted trumpet, fireplace winter lounge mood, instrumental only"
  );

  const dragRef = useRef<DragHandle | null>(null);
  const stageRef = useRef<HTMLDivElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const saveTimerRef = useRef<number | null>(null);

  const flash = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((cur) => (cur === msg ? null : cur));
    }, 3400);
  }, []);

  const loadJobs = useCallback(async (projId: string) => {
    const res = await fetch(`/api/projects/${projId}/jobs`);
    if (res.ok) {
      const list: JobRecord[] = await res.json();
      setJobs(list);
      const completedVideo = list.find((j) => j.status === "completed" && j.outputs.video);
      if (completedVideo) {
        setSelectedVideoJobId((prev) => prev || completedVideo.id);
      }
    }
  }, []);

  const loadProject = useCallback(
    async (projId: string) => {
      const res = await fetch(`/api/projects/${projId}`);
      if (!res.ok) return;
      const data: SceneProject = await res.json();
      setProject(data);
      setSaveState("saved");
      if (data.lanes.length > 0) {
        setSpriteLaneId(data.lanes[0].id);
      }
      await loadJobs(projId);
    },
    [loadJobs]
  );

  useEffect(() => {
    (async () => {
      const [pRes, presetRes] = await Promise.all([
        fetch("/api/projects"),
        fetch("/api/sprite-presets"),
      ]);
      if (presetRes.ok) {
        const presets: SpritePreset[] = await presetRes.json();
        if (presets.length > 0) setSpritePresets(presets);
      }
      if (pRes.ok) {
        const list: ProjectSummary[] = await pRes.json();
        setProjects(list);
        if (list.length > 0) {
          await loadProject(list[0].id);
        }
      }
    })();
  }, [loadProject]);

  // Sync optional background jazz preview audio with Live Preview play/pause
  useEffect(() => {
    const el = audioRef.current;
    if (!el) return;
    if (audioOn && isPlaying && stageMode !== "video") {
      el.play().catch(() => {
        setAudioOn(false);
      });
    } else {
      el.pause();
    }
  }, [audioOn, isPlaying, stageMode, project?.audio.tracks.length]);

  // Poll active background render/generation jobs
  useEffect(() => {
    if (!project) return;
    const hasActive = jobs.some((j) => j.status === "queued" || j.status === "running");
    if (!hasActive) return;
    const id = window.setInterval(async () => {
      const res = await fetch(`/api/projects/${project.id}/jobs`);
      if (!res.ok) return;
      const updated: JobRecord[] = await res.json();
      setJobs(updated);

      for (const j of updated) {
        const prev = jobs.find((old) => old.id === j.id);
        if (j.status === "completed" && prev?.status !== "completed") {
          if (j.outputs.video) {
            setSelectedVideoJobId(j.id);
            setStageMode("video");
            setAudioOn(false);
            flash("Video ready — playing in the Studio stage!");
          } else if (j.kind.startsWith("generate:")) {
            await loadProject(project.id);
            flash("Generated asset added to your live scene!");
          }
        } else if (j.status === "failed" && prev?.status !== "failed") {
          flash(j.error ? `Job failed: ${j.error}` : "Job failed — check Recent Exports & Jobs");
        }
      }
    }, 1500);
    return () => window.clearInterval(id);
  }, [jobs, project, loadProject, flash]);

  // Debounced auto-save so every toggle/slider/drag saves silently without extra clicks
  const persistProject = useCallback(async (target: SceneProject) => {
    setSaveState("saving");
    try {
      const res = await fetch(`/api/projects/${target.id}/save`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(target),
      });
      if (!res.ok) throw new Error(await res.text());
      setSaveState("saved");
    } catch {
      setSaveState("unsaved");
    }
  }, []);

  const mutateProject = useCallback(
    (updater: (draft: SceneProject) => SceneProject) => {
      setProject((prev) => {
        if (!prev) return prev;
        const next = updater(prev);
        setSaveState("unsaved");
        if (saveTimerRef.current) window.clearTimeout(saveTimerRef.current);
        saveTimerRef.current = window.setTimeout(() => {
          persistProject(next);
        }, 650);
        return next;
      });
    },
    [persistProject]
  );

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
    setSaveState("saved");
    flash(`Added ${file.name} to your live scene`);
  };

  const triggerRender = async (
    mode: "preview_20s" | "release_10m" | "release_1h" | "release_3h" | "short_9x16"
  ) => {
    if (!project) return;
    if (saveTimerRef.current) {
      window.clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    await persistProject(project);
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
    flash("Rendering MP4 video — it will play automatically when done");
  };

  const applySpritePreset = (preset: SpritePreset) => {
    setSpriteKind(preset.kind);
    setSpriteSubtype(preset.subtype);
    setSpriteLabel(preset.label);
    setSpritePrompt(preset.prompt);
    if (project) {
      const matchLane = project.lanes.find((l) => l.kind === preset.kind);
      if (matchLane) {
        setSpriteLaneId(matchLane.id);
      }
    }
  };

  const readRefImageFile = (file: File | undefined, setter: (val: string | null) => void) => {
    if (!file) return;
    if (file.size > 14 * 1024 * 1024) {
      flash("Reference image must be under 14 MB.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setter(reader.result);
      }
    };
    reader.readAsDataURL(file);
  };

  const triggerGenerate = async (target: "background" | "sprite" | "music") => {
    if (!project) return;
    let body: Record<string, unknown> = {};
    if (target === "background") {
      body = {
        prompt: bgPrompt,
        reference_image_b64: bgRefDataUrl,
        empty_foreground: bgEmptyForeground,
      };
    } else if (target === "sprite") {
      body = {
        prompt: spritePrompt,
        kind: spriteKind,
        subtype: spriteSubtype || null,
        label: spriteLabel || null,
        lane_id: spriteLaneId || null,
        reference_image_b64: spriteRefDataUrl,
        match_project_background: spriteMatchBackground,
      };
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
    setAiPanel("none");
    flash(`Generating ${target} via Vertex AI...`);
  };

  const addNewLane = (kind: "tram" | "car" | "walker") => {
    if (!project) return;
    const n = project.lanes.length + 1;
    const newLane: PerspectiveLane = {
      id: `${kind}_lane_${n}`,
      label:
        kind === "walker"
          ? `Sidewalk Walkers ${n}`
          : kind === "tram"
            ? `Tram Rail ${n}`
            : `Vehicle Lane ${n}`,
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
    setStageMode("edit");
  };

  // Drag perspective nodes directly while watching the 60 FPS canvas update in real time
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
    dragRef.current = null;
  };

  const toggleFullscreen = () => {
    const el = stageRef.current;
    if (!el) return;
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    } else {
      el.requestFullscreen().catch(() => {});
    }
  };

  if (!project) {
    return (
      <div className="studio-shell" style={{ placeItems: "center" }}>
        <div style={{ color: "var(--gold-bright)", fontSize: 15 }}>Opening Atelier Studio...</div>
      </div>
    );
  }

  const activeJob = jobs.find((j) => j.status === "queued" || j.status === "running");
  const videoJobs = jobs.filter((j) => j.status === "completed" && j.outputs.video);
  const currentVideoJob =
    videoJobs.find((j) => j.id === selectedVideoJobId) ?? videoJobs[0] ?? null;
  const firstTrack = project.audio.tracks[0] ?? null;

  return (
    <div className="studio-shell" onPointerMove={onPointerMove} onPointerUp={onPointerUp}>
      {/* Hidden synced jazz track for Live Preview audio */}
      {firstTrack && (
        <audio
          ref={audioRef}
          loop
          src={`/api/projects/${project.id}/asset?path=${encodeURIComponent(firstTrack)}`}
        />
      )}

      {/* Clean Top Bar */}
      <header className="topbar">
        <div className="brand-group">
          <span className="brand-title">Atelier</span>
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
          <span className={`save-badge ${saveState === "saved" ? "saved" : ""}`}>
            {saveState === "saving"
              ? "Saving..."
              : saveState === "unsaved"
                ? "Auto-saving..."
                : "All changes saved"}
          </span>
          <button
            className="btn btn-gold"
            onClick={() => triggerRender("preview_20s")}
            disabled={Boolean(activeJob)}
          >
            {activeJob
              ? `Rendering ${Math.round(activeJob.progress * 100)}%...`
              : "Render 20s MP4"}
          </button>
        </div>
      </header>

      {/* Main Studio Grid */}
      <div className="workspace-grid">
        {/* Left: Instant 60 FPS Live Stage & Embedded Video Player */}
        <section className="stage-column">
          <div className="stage-header">
            <div className="mode-pills">
              <button
                className={`mode-pill ${stageMode === "live" ? "active" : ""}`}
                onClick={() => setStageMode("live")}
              >
                <span className="live-dot" />
                Live Preview (60 FPS)
              </button>
              <button
                className={`mode-pill ${stageMode === "edit" ? "active" : ""}`}
                onClick={() => setStageMode("edit")}
              >
                Edit Paths
              </button>
              <button
                className={`mode-pill ${stageMode === "video" ? "active" : ""}`}
                onClick={() => setStageMode("video")}
              >
                Rendered Video {videoJobs.length > 0 ? `(${videoJobs.length})` : ""}
              </button>
            </div>

            <div style={{ display: "flex", gap: 8 }}>
              <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                Change Painting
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
              <button className="btn btn-sm" onClick={toggleFullscreen}>
                Fullscreen
              </button>
            </div>
          </div>

          <div className="canvas-frame" ref={stageRef}>
            {stageMode === "video" ? (
              currentVideoJob?.outputs.video ? (
                <video
                  key={currentVideoJob.id}
                  className="video-player"
                  controls
                  autoPlay
                  loop
                  playsInline
                  src={`/api/projects/${project.id}/asset?path=${encodeURIComponent(currentVideoJob.outputs.video)}`}
                />
              ) : (
                <div className="canvas-loading" style={{ flexDirection: "column", gap: 12 }}>
                  <div>No rendered MP4 yet in this session.</div>
                  <button
                    className="btn btn-gold"
                    onClick={() => triggerRender("preview_20s")}
                    disabled={Boolean(activeJob)}
                  >
                    {activeJob
                      ? `Rendering (${Math.round(activeJob.progress * 100)}%)...`
                      : "Render 20s MP4 Now"}
                  </button>
                </div>
              )
            ) : (
              <>
                <LiveStageCanvas
                  project={project}
                  isPlaying={isPlaying}
                  tNorm={tNorm}
                  onTimeTick={setTNorm}
                />

                {stageMode === "edit" && (
                  <svg className="canvas-svg" viewBox="0 0 1000 562.5" preserveAspectRatio="none">
                    {project.lights.tree_enabled && (
                      <>
                        <rect
                          x={project.lights.tree_box.x0 * 1000}
                          y={project.lights.tree_box.y0 * 562.5}
                          width={(project.lights.tree_box.x1 - project.lights.tree_box.x0) * 1000}
                          height={(project.lights.tree_box.y1 - project.lights.tree_box.y0) * 562.5}
                          fill="rgba(251, 191, 36, 0.05)"
                          stroke="#fbbf24"
                          strokeDasharray="6 4"
                          strokeWidth="1.4"
                        />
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
                        />
                      </>
                    )}

                    {project.chimneys.map((ch, idx) => (
                      <circle
                        key={idx}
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
                      />
                    ))}

                    {project.lanes.map((lane, idx) => {
                      const col = LANE_COLORS[lane.kind];
                      return (
                        <g key={lane.id} opacity={lane.enabled ? 0.95 : 0.35}>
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
                            r="7.5"
                            fill={col}
                            stroke="#0b0e15"
                            strokeWidth="2"
                            onPointerDown={(e) => {
                              e.stopPropagation();
                              dragRef.current = { type: "vp", laneIdx: idx };
                            }}
                          />
                          <circle
                            className="handle"
                            cx={lane.bottom.x * 1000}
                            cy={lane.bottom.y * 562.5}
                            r="8.5"
                            fill="#0b0e15"
                            stroke={col}
                            strokeWidth="3"
                            onPointerDown={(e) => {
                              e.stopPropagation();
                              dragRef.current = { type: "bottom", laneIdx: idx };
                            }}
                          />
                        </g>
                      );
                    })}
                  </svg>
                )}
              </>
            )}
          </div>

          {/* Player Transport Bar or Video Download Bar */}
          {stageMode !== "video" ? (
            <div className="player-bar">
              <button
                className="btn btn-sm"
                style={{ minWidth: 84 }}
                onClick={() => setIsPlaying((p) => !p)}
              >
                {isPlaying ? "Pause" : "Play"}
              </button>

              {firstTrack && (
                <button
                  className={`btn btn-sm ${audioOn ? "btn-gold" : ""}`}
                  onClick={() => setAudioOn((v) => !v)}
                >
                  {audioOn ? "Jazz: ON" : "Jazz: OFF"}
                </button>
              )}

              <input
                type="range"
                min={0}
                max={0.999}
                step={0.002}
                value={tNorm}
                onChange={(e) => {
                  setIsPlaying(false);
                  setTNorm(parseFloat(e.target.value));
                }}
              />
              <span className="mono">
                {(tNorm * project.loop_duration_sec).toFixed(1)}s / {project.loop_duration_sec}s
              </span>
            </div>
          ) : (
            currentVideoJob && (
              <div className="video-actions-bar">
                <div style={{ fontSize: 13 }}>
                  <strong>{currentVideoJob.message}</strong>
                </div>
                <div className="output-links">
                  {currentVideoJob.outputs.video && (
                    <a
                      className="btn btn-sm btn-gold"
                      download
                      href={downloadAssetUrl(project.id, currentVideoJob.outputs.video)}
                    >
                      Download MP4
                    </a>
                  )}
                  {currentVideoJob.outputs.thumbnail && (
                    <a
                      className="btn btn-sm"
                      download
                      href={downloadAssetUrl(project.id, currentVideoJob.outputs.thumbnail)}
                    >
                      Thumbnail PNG
                    </a>
                  )}
                  {currentVideoJob.outputs.seo && (
                    <a
                      className="btn btn-sm"
                      download
                      href={downloadAssetUrl(project.id, currentVideoJob.outputs.seo)}
                    >
                      YouTube SEO JSON
                    </a>
                  )}
                </div>
              </div>
            )
          )}

          {stageMode === "edit" && (
            <div className="edit-hint">
              <span>
                Drag any colored dot to align the tram rail, car lane, treetop star, or chimney smoke — changes update live at 60 FPS.
              </span>
              <button className="btn btn-sm" onClick={() => setStageMode("live")}>
                Done Editing
              </button>
            </div>
          )}
        </section>

        {/* Right: Clean 3-Tab Inspector */}
        <aside className="inspector">
          <nav className="tab-bar">
            {(
              [
                ["motion", "Motion"],
                ["atmosphere", "Lights & Frame"],
                ["export", "Export & AI"],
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
            {/* TAB 1: MOTION (TRAFFIC & WALKERS) */}
            {activeTab === "motion" && (
              <>
                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Vehicles & People</h3>
                    <div style={{ display: "flex", gap: 6 }}>
                      <button className="btn btn-sm" onClick={() => addNewLane("car")}>
                        + Cars
                      </button>
                      <button className="btn btn-sm" onClick={() => addNewLane("walker")}>
                        + People
                      </button>
                    </div>
                  </div>
                  <div className="card-sub">
                    Every slider updates the live preview immediately. Switch to <strong>Edit Paths</strong> above if you want to move a road or sidewalk line.
                  </div>
                </div>

                {project.lanes.map((lane, lIdx) => (
                  <div className="card" key={lane.id}>
                    <div className="card-head">
                      <h4 className="card-title">
                        <span className="swatch" style={{ background: LANE_COLORS[lane.kind] }} />
                        {lane.label}
                      </h4>
                      <label className="switch">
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
                        <span className="switch-slider" />
                      </label>
                    </div>

                    {lane.enabled && (
                      <>
                        <div className="field-grid">
                          <div className="slider-row">
                            <div className="slider-head">
                              <span>Count</span>
                              <strong>{lane.count}</strong>
                            </div>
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

                          <div className="slider-row">
                            <div className="slider-head">
                              <span>Speed</span>
                              <strong>{lane.slots_per_loop}x</strong>
                            </div>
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
                        </div>

                        <div className="field-grid">
                          <div className="slider-row">
                            <div className="slider-head">
                              <span>Size</span>
                              <strong>{Math.round(lane.height_at_bottom_norm * 100)}%</strong>
                            </div>
                            <input
                              type="range"
                              min={0.08}
                              max={0.48}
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

                          <div className="slider-row">
                            <div className="slider-head">
                              <span>Direction</span>
                            </div>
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
                              <option value="toward">Toward viewer</option>
                              <option value="away">Into distance</option>
                            </select>
                          </div>
                        </div>

                        <div className="sprite-grid">
                          {lane.sprites.length === 0 ? (
                            <div className="card-sub">
                              No cutouts in this lane yet — upload one below or generate one in <strong>Export & AI</strong>.
                            </div>
                          ) : (
                            lane.sprites.map((sp, sIdx) => (
                              <div className="sprite-row" key={sp.id}>
                                <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
                                  <img
                                    className="sprite-thumb"
                                    src={thumbUrl(project.id, sp)}
                                    alt={sp.label}
                                  />
                                  <span>{sp.label}</span>
                                </div>
                                <div style={{ display: "flex", gap: 6 }}>
                                  <button
                                    className="btn btn-sm"
                                    title="Flip left/right"
                                    onClick={() =>
                                      mutateProject((p) => ({
                                        ...p,
                                        lanes: p.lanes.map((l, i) =>
                                          i === lIdx
                                            ? {
                                                ...l,
                                                sprites: l.sprites.map((s, j) =>
                                                  j === sIdx ? { ...s, flip_x: !s.flip_x } : s
                                                ),
                                              }
                                            : l
                                        ),
                                      }))
                                    }
                                  >
                                    Flip
                                  </button>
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
                                    ×
                                  </button>
                                </div>
                              </div>
                            ))
                          )}
                        </div>

                        <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                          + Upload {lane.kind === "walker" ? "Walker" : "Vehicle"} Image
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
                      </>
                    )}
                  </div>
                ))}
              </>
            )}

            {/* TAB 2: LIGHTS, SNOW & FRAME */}
            {activeTab === "atmosphere" && (
              <>
                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Slim Gold Frame</h3>
                    <label className="switch">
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
                      <span className="switch-slider" />
                    </label>
                  </div>
                  <div className="card-sub">
                    {project.frame.enabled
                      ? "Showing slim ~3% gilded frame with gallery shadow."
                      : "Frameless full-bleed mode (default). Toggle ON to preview the slim gold frame."}
                  </div>
                  {project.frame.enabled && (
                    <div className="slider-row">
                      <div className="slider-head">
                        <span>Inner Shadow</span>
                        <strong>{Math.round(project.frame.shadow_strength * 100)}%</strong>
                      </div>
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
                  )}
                  <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                    Upload Custom Frame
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

                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">House & Shopfront Lights</h3>
                    <label className="switch">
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
                      <span className="switch-slider" />
                    </label>
                  </div>
                  {project.lights.window_glow_enabled && (
                    <div className="slider-row">
                      <div className="slider-head">
                        <span>Warm Glow</span>
                        <strong>{Math.round(project.lights.window_glow_intensity * 100)}%</strong>
                      </div>
                      <input
                        type="range"
                        min={0}
                        max={3.0}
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
                  )}
                </div>

                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Christmas Tree & Star</h3>
                    <label className="switch">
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
                      <span className="switch-slider" />
                    </label>
                  </div>
                  {project.lights.tree_enabled && (
                    <>
                      <div className="slider-row">
                        <div className="slider-head">
                          <span>Tree Twinkle</span>
                          <strong>{Math.round(project.lights.tree_twinkle_intensity * 100)}%</strong>
                        </div>
                        <input
                          type="range"
                          min={0}
                          max={3.0}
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
                      <div className="slider-row">
                        <div className="slider-head">
                          <span>Star Glint</span>
                          <strong>{Math.round(project.lights.star_glint_intensity * 100)}%</strong>
                        </div>
                        <input
                          type="range"
                          min={0}
                          max={3.0}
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
                    </>
                  )}
                </div>

                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Falling Snow</h3>
                    <label className="switch">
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
                      <span className="switch-slider" />
                    </label>
                  </div>
                  {project.snow.enabled && (
                    <>
                      <div className="slider-row">
                        <div className="slider-head">
                          <span>Snow Density</span>
                          <strong>{Math.round(project.snow.density * 100)}%</strong>
                        </div>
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
                      <select
                        value={project.snow.style}
                        onChange={(e) =>
                          mutateProject((p) => ({
                            ...p,
                            snow: { ...p.snow, style: e.target.value as "storybook" | "soft" },
                          }))
                        }
                      >
                        <option value="storybook">Storybook Oil Flakes</option>
                        <option value="soft">Soft Bokeh Snow</option>
                      </select>
                    </>
                  )}
                </div>
              </>
            )}

            {/* TAB 3: EXPORT & AI GENERATE */}
            {activeTab === "export" && (
              <>
                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Export MP4 Video</h3>
                    <select
                      style={{ width: 96 }}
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
                    Renders the full-quality H.264 MP4 with -15 LUFS vintage jazz and plays it right in the Studio stage.
                  </div>
                  <div className="export-grid">
                    <button
                      className="btn btn-gold"
                      disabled={Boolean(activeJob)}
                      onClick={() => triggerRender("preview_20s")}
                    >
                      20s Seamless MP4
                    </button>
                    <button
                      className="btn"
                      disabled={Boolean(activeJob)}
                      onClick={() => triggerRender("short_9x16")}
                    >
                      9:16 YouTube Short
                    </button>
                    <button
                      className="btn"
                      disabled={Boolean(activeJob)}
                      onClick={() => triggerRender("release_10m")}
                    >
                      10-Min Video
                    </button>
                    <button
                      className="btn"
                      disabled={Boolean(activeJob)}
                      onClick={() => triggerRender("release_1h")}
                    >
                      1-Hour Master
                    </button>
                  </div>
                  <button
                    className="btn btn-sm"
                    disabled={Boolean(activeJob)}
                    onClick={() => triggerRender("release_3h")}
                  >
                    3-Hour Master (Ambient TV)
                  </button>
                </div>

                {/* Soundtrack card */}
                <div className="card">
                  <div className="card-head">
                    <h3 className="card-title">Soundtrack ({project.audio.tracks.length})</h3>
                    <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                      + Upload Audio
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
                  </div>
                  {project.audio.tracks.length === 0 ? (
                    <div className="card-sub">No jazz track attached yet.</div>
                  ) : (
                    <div className="sprite-grid">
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
                            ×
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Collapsible AI Generate Suite */}
                <div className="card">
                  <h3 className="card-title">Generate with AI (Vertex AI)</h3>
                  <div className="export-grid">
                    <button
                      className={`btn btn-sm ${aiPanel === "background" ? "btn-gold" : ""}`}
                      onClick={() => setAiPanel(aiPanel === "background" ? "none" : "background")}
                    >
                      New Painting
                    </button>
                    <button
                      className={`btn btn-sm ${aiPanel === "sprite" ? "btn-gold" : ""}`}
                      onClick={() => setAiPanel(aiPanel === "sprite" ? "none" : "sprite")}
                    >
                      New Vehicle / People
                    </button>
                  </div>
                  <button
                    className={`btn btn-sm ${aiPanel === "music" ? "btn-gold" : ""}`}
                    onClick={() => setAiPanel(aiPanel === "music" ? "none" : "music")}
                  >
                    Compose Vintage Jazz Track
                  </button>

                  {aiPanel === "background" && (
                    <>
                      <div className="card-sub">
                        Optional style reference screenshot (matches brushwork, palette &amp; lighting):
                      </div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                          {bgRefDataUrl ? "Change Reference Image" : "Upload Style Reference"}
                          <input
                            type="file"
                            accept="image/png,image/jpeg,image/webp"
                            style={{ display: "none" }}
                            onChange={(e) => {
                              readRefImageFile(e.target.files?.[0], setBgRefDataUrl);
                              e.target.value = "";
                            }}
                          />
                        </label>
                        {bgRefDataUrl && (
                          <>
                            <img
                              src={bgRefDataUrl}
                              alt="Style reference"
                              style={{ height: 42, borderRadius: 6, border: "1px solid rgba(255,255,255,0.2)" }}
                            />
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setBgRefDataUrl(null)}
                            >
                              Clear
                            </button>
                          </>
                        )}
                      </div>
                      <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, opacity: 0.9 }}>
                        <input
                          type="checkbox"
                          checked={bgEmptyForeground}
                          onChange={(e) => setBgEmptyForeground(e.target.checked)}
                        />
                        Keep foreground road / square empty for animated lanes
                      </label>
                      <textarea
                        rows={6}
                        maxLength={4000}
                        value={bgPrompt}
                        onChange={(e) => setBgPrompt(e.target.value)}
                      />
                      <div style={{ fontSize: 11, opacity: 0.65, textAlign: "right" }}>
                        {bgPrompt.length} / 4000
                      </div>
                      <button
                        className="btn btn-gold"
                        disabled={Boolean(activeJob)}
                        onClick={() => triggerGenerate("background")}
                      >
                        Generate Painting
                      </button>
                    </>
                  )}

                  {aiPanel === "sprite" && (
                    <>
                      <div className="card-sub">Quick-pick vintage vehicles &amp; sidewalk walkers:</div>
                      <div className="preset-chips">
                        {spritePresets.map((preset) => (
                          <button
                            key={preset.id}
                            type="button"
                            className={`preset-chip ${spritePrompt === preset.prompt ? "active" : ""}`}
                            onClick={() => applySpritePreset(preset)}
                          >
                            {preset.label}
                          </button>
                        ))}
                      </div>
                      <div className="field-grid">
                        <select
                          value={spriteKind}
                          onChange={(e) => {
                            const nextKind = e.target.value as "tram" | "car" | "walker";
                            setSpriteKind(nextKind);
                            setSpriteSubtype("");
                            const matchLane = project.lanes.find((l) => l.kind === nextKind);
                            if (matchLane) setSpriteLaneId(matchLane.id);
                          }}
                        >
                          <option value="car">Vehicle (Car / Van / Taxi / Bus)</option>
                          <option value="tram">Vintage Tram / Trolley</option>
                          <option value="walker">Walking People</option>
                        </select>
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
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                          {spriteRefDataUrl ? "Change Style Reference" : "Upload Style Reference (Optional)"}
                          <input
                            type="file"
                            accept="image/png,image/jpeg,image/webp"
                            style={{ display: "none" }}
                            onChange={(e) => {
                              readRefImageFile(e.target.files?.[0], setSpriteRefDataUrl);
                              e.target.value = "";
                            }}
                          />
                        </label>
                        {spriteRefDataUrl && (
                          <>
                            <img
                              src={spriteRefDataUrl}
                              alt="Cutout style reference"
                              style={{ height: 38, borderRadius: 6, border: "1px solid rgba(255,255,255,0.2)" }}
                            />
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => setSpriteRefDataUrl(null)}
                            >
                              Clear
                            </button>
                          </>
                        )}
                      </div>
                      <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, opacity: 0.9 }}>
                        <input
                          type="checkbox"
                          checked={spriteMatchBackground}
                          onChange={(e) => setSpriteMatchBackground(e.target.checked)}
                        />
                        Auto-match current scene background style
                      </label>
                      <textarea
                        rows={4}
                        maxLength={4000}
                        value={spritePrompt}
                        onChange={(e) => {
                          setSpritePrompt(e.target.value);
                          setSpriteLabel("");
                        }}
                      />
                      <div style={{ fontSize: 11, opacity: 0.65, textAlign: "right" }}>
                        {spritePrompt.length} / 4000
                      </div>
                      <button
                        className="btn btn-gold"
                        disabled={Boolean(activeJob)}
                        onClick={() => triggerGenerate("sprite")}
                      >
                        Generate Cutout
                      </button>
                    </>
                  )}

                  {aiPanel === "music" && (
                    <>
                      <textarea
                        value={musicPrompt}
                        onChange={(e) => setMusicPrompt(e.target.value)}
                      />
                      <button
                        className="btn btn-gold"
                        disabled={Boolean(activeJob)}
                        onClick={() => triggerGenerate("music")}
                      >
                        Generate Jazz Track
                      </button>
                    </>
                  )}
                </div>

                {/* Recent Jobs */}
                {jobs.length > 0 && (
                  <div className="card">
                    <h3 className="card-title">Recent Exports &amp; Jobs</h3>
                    {jobs.map((job) => (
                      <div className="job-card" key={job.id}>
                        <div className="card-head">
                          <div className="job-title-group">
                            <strong>{job.kind.replace("render:", "Video: ")}</strong>
                            {job.executor && (
                              <span
                                className={`executor-badge ${job.executor === "cloud_run_job" ? "cloud" : ""}`}
                              >
                                {job.executor === "cloud_run_job" ? "Cloud Worker" : "Local"}
                              </span>
                            )}
                          </div>
                          <span
                            className={
                              job.status === "failed"
                                ? "job-status-failed"
                                : job.status === "completed"
                                  ? "job-status-ready"
                                  : undefined
                            }
                          >
                            {job.status === "completed"
                              ? "Ready"
                              : job.status === "failed"
                                ? "Failed"
                                : `${Math.round(job.progress * 100)}%`}
                          </span>
                        </div>
                        <div className="card-sub">{job.message}</div>
                        <div className="progress-track">
                          <div
                            className={`progress-fill ${job.status === "failed" ? "failed" : ""}`}
                            style={{ width: `${Math.round(job.progress * 100)}%` }}
                          />
                        </div>
                        {job.status === "failed" && job.error && (
                          <div className="job-error">{job.error}</div>
                        )}
                        {job.status === "completed" &&
                          (job.outputs.video || job.outputs.thumbnail || job.outputs.seo) && (
                            <div className="output-links">
                              {job.outputs.video && (
                                <button
                                  className="btn btn-sm btn-gold"
                                  onClick={() => {
                                    setSelectedVideoJobId(job.id);
                                    setStageMode("video");
                                    setAudioOn(false);
                                  }}
                                >
                                  Play in Stage
                                </button>
                              )}
                              {job.outputs.video && (
                                <a
                                  className="btn btn-sm"
                                  download
                                  href={downloadAssetUrl(project.id, job.outputs.video)}
                                >
                                  Download MP4
                                </a>
                              )}
                              {job.outputs.thumbnail && (
                                <a
                                  className="btn btn-sm"
                                  download
                                  href={downloadAssetUrl(project.id, job.outputs.thumbnail)}
                                >
                                  Thumbnail
                                </a>
                              )}
                              {job.outputs.seo && (
                                <a
                                  className="btn btn-sm"
                                  download
                                  href={downloadAssetUrl(project.id, job.outputs.seo)}
                                >
                                  SEO JSON
                                </a>
                              )}
                            </div>
                          )}
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
        </aside>
      </div>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
