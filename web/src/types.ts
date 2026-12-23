export interface Point2D {
  x: number;
  y: number;
}

export interface Rect2D {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface SpriteSpec {
  id: string;
  label: string;
  path: string;
  flip_x: boolean;
  despill_windshield: boolean;
  green_thresh: number;
  headlight_offset_x: number;
  headlight_offset_y: number;
  has_headlights: boolean;
}

export interface PerspectiveLane {
  id: string;
  label: string;
  kind: "tram" | "car" | "walker";
  enabled: boolean;
  direction: "toward" | "away";
  vp: Point2D;
  bottom: Point2D;
  z_min: number;
  z_span: number;
  count: number;
  slots_per_loop: number;
  phase_offset: number;
  height_at_bottom_norm: number;
  walk_bob_amp: number;
  walk_steps_per_loop: number;
  sprites: SpriteSpec[];
}

export interface ChimneySpec {
  x: number;
  y: number;
  rise_norm: number;
  intensity: number;
}

export interface LightsConfig {
  tree_enabled: boolean;
  tree_box: Rect2D;
  star_point: Point2D;
  tree_clusters: number;
  tree_twinkle_intensity: number;
  star_glint_intensity: number;
  window_glow_enabled: boolean;
  window_glow_intensity: number;
}

export interface SnowConfig {
  enabled: boolean;
  density: number;
  style: "storybook" | "soft";
}

export interface FrameConfig {
  enabled: boolean;
  path: string | null;
  shadow_strength: number;
}

export interface AudioConfig {
  tracks: string[];
  ambient_sfx: string | null;
  ambient_gain_db: number;
  target_lufs: number;
  crossfade_sec: number;
}

export interface SceneProject {
  id: string;
  title: string;
  description: string;
  resolution: "1080p" | "4k";
  fps: number;
  loop_duration_sec: number;
  background_path: string;
  lanes: PerspectiveLane[];
  lights: LightsConfig;
  chimneys: ChimneySpec[];
  snow: SnowConfig;
  frame: FrameConfig;
  audio: AudioConfig;
}

export interface ProjectSummary {
  id: string;
  title: string;
  description: string;
  resolution: string;
  fps: number;
  loop_duration_sec: number;
  frame_enabled: boolean;
  lanes_count: number;
  tracks_count: number;
}

export interface HealthInfo {
  status: string;
  ffmpeg: boolean;
  ffprobe: boolean;
  gcp_project: string;
  workspace: string;
  storage_backend?: string;
  gcs_bucket?: string | null;
  render_executor?: string;
  cloud_run_job?: string | null;
  projects_count: number;
}

export interface JobRecord {
  id: string;
  project_id: string;
  kind: string;
  status: "queued" | "running" | "completed" | "failed";
  progress: number;
  message: string;
  created_at: string;
  updated_at: string;
  outputs: Record<string, string>;
  error: string | null;
  executor?: "local" | "cloud_run_job" | string | null;
  params?: Record<string, unknown>;
}

export interface SpritePreset {
  id: string;
  label: string;
  kind: "tram" | "car" | "walker";
  subtype: string;
  prompt: string;
}
