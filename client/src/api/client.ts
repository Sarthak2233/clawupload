import { getApiBase, getBearerToken } from "./settings";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly body?: unknown,
  ) {
    super(message);
  }
}

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(fn: (() => void) | null): void {
  unauthorizedHandler = fn;
}

export function formatApiError(e: unknown): string {
  if (e instanceof ApiError) {
    const detail =
      e.body && typeof e.body === "object" && "detail" in (e.body as object)
        ? String((e.body as { detail: unknown }).detail)
        : e.message;
    return `${e.status}: ${detail}`;
  }
  return String(e);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const base = getApiBase();
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  const token = getBearerToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(`${base}${path}`, { ...init, headers });
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      data = text;
    }
  }
  if (!res.ok) {
    if (res.status === 401 && unauthorizedHandler) {
      unauthorizedHandler();
    }
    throw new ApiError(`API ${res.status}`, res.status, data);
  }
  return data as T;
}

const chQuery = (channel?: string) =>
  channel ? `?channel=${encodeURIComponent(channel)}` : "";

export type TopicRow = { topic_text: string; topic_hash: string; images?: number };
export type TopicAudit = {
  channel: string;
  pending: TopicRow[];
  processed: TopicRow[];
  pending_count: number;
  processed_count: number;
  exhausted: boolean;
};

export type LongTopicAudit = {
  niche: string;
  pending: TopicRow[];
  processed: Record<string, unknown>[];
  pending_count: number;
  processed_count: number;
  exhausted: boolean;
};

export type SettingSourceMeta = {
  source: "env" | "channel" | "global" | "default";
  env_key?: string | null;
};

export type EffectiveVoiceInfo = {
  selected: string;
  selected_backend: "colab_hub" | "openrouter" | "gtts";
  selected_model: string;
  selected_source: string;
  effective_backend: "colab_hub" | "openrouter" | "gtts";
  effective_model: string;
  effective_voice_provider: string;
  reason: string;
  openrouter_fallback_enabled: boolean;
  openrouter_tts_model: string;
  openrouter_voice: string;
  openrouter_configured: boolean;
  colab_hub_online: boolean;
  colab_voice_route_enabled: boolean;
};

export type VoiceCatalogModel = {
  id: string;
  slug: string;
  label: string;
  backend: "colab_hub" | "openrouter" | "gtts";
  badge: string;
  flag: string;
  cost_tier: string;
  pricing_source?: string;
  license?: string;
  cloning?: boolean;
  voice_design?: boolean;
  voices?: string[];
  supported_formats?: string[];
  available: boolean;
  unavailable_reason?: string | null;
  custom?: boolean;
};

export type VoiceCatalogPayload = {
  selected: string;
  effective: EffectiveVoiceInfo;
  openrouter_configured: boolean;
  openrouter_catalog_source: "live" | "curated_fallback";
  colab_hub_online: boolean;
  models: VoiceCatalogModel[];
};

export type CostLineItem = {
  task: string;
  label: string;
  backend: string;
  model: string;
  quantity: number;
  unit_label: string;
  unit_price_label: string;
  cost_usd: number;
  source: string;
};

export type VerticalCostEstimate = {
  pipeline: "shorts" | "long" | "movie";
  channel: string | null;
  deposit_fee_pct: number;
  retake_multiplier: number;
  total_1x_usd: number;
  total_with_retakes_usd: number;
  if_colab_offline_usd: number;
  max_movie_cost_usd: number | null;
  within_cap: boolean;
  colab_hub_online: boolean;
  catalog_sources: { text: string; image: string; video: string; voice: string };
  items: CostLineItem[];
};

export type EffectiveModelEntry = {
  model: string;
  backend: string;
  source: string;
  configured?: string;
  reason?: string;
  unit_price_label?: string;
  pricing_source?: string;
};

export type EffectiveConfigPayload = {
  channel: string | null;
  values: Record<string, unknown>;
  sources: Record<string, SettingSourceMeta>;
  model_map: Record<string, EffectiveModelEntry>;
  voice_effective: string;
  voice?: EffectiveVoiceInfo;
  warnings: string[];
};

export type RunRecord = {
  run_id: string;
  pipeline: string;
  status: string;
  stage: string;
  created_at: string;
  result?: Record<string, unknown>;
  error?: string | null;
  channel?: string | null;
  movie_run_id?: string;
};

export type StudioStatus = {
  runtime: {
    pause_all_uploads?: boolean;
    max_uploads_per_run?: number;
    scheduler_enabled?: boolean;
  };
  infra: {
    redis_online?: boolean;
    effective_voice_provider?: string;
    voice?: EffectiveVoiceInfo;
  };
  activity: { generated_shorts?: number; generated_long?: number };
  readiness?: {
    openrouter_configured?: boolean;
    active_channel?: string | null;
    channel_oauth_ready?: boolean;
    uploads_paused?: boolean;
  };
};

export type ActiveWindow = {
  enabled: boolean;
  start: string;
  end: string;
  days: string[];
  timezone: string;
};

export type KeepAlive = {
  mode: "manual" | "duration" | "until";
  expires_at?: string | null;
  duration_hours?: number | null;
};

export type ChannelScheduleProfile = {
  enabled: boolean;
  mode: "interval" | "cron";
  interval_minutes: number;
  cron?: string | null;
  active_window: ActiveWindow;
  keep_alive: KeepAlive;
  max_runs_per_day: number;
  skip_if_paused: boolean;
  runs_today?: number;
  runs_today_date?: string | null;
  last_run_at?: string | null;
  last_error?: string | null;
};

export type ChannelScheduleSummary = {
  channel: string;
  enabled: boolean;
  status_label: string;
  mode: string;
  interval_minutes: number;
  active_window: ActiveWindow;
  keep_alive: KeepAlive;
  max_runs_per_day: number;
  runs_today: number;
  next_runs: string[];
  last_run_at?: string | null;
  last_error?: string | null;
};

export type SchedulerPayload = {
  enabled: boolean;
  running: boolean;
  heartbeat_live: boolean;
  heartbeat_updated_at?: string | null;
  channel?: string | null;
  profile: ChannelScheduleProfile | null;
  status_label: string;
  next_runs: string[];
  runs_today: number;
  jobs: unknown[];
  all_channels: ChannelScheduleSummary[];
};

export type PlaylistProfile = {
  channel?: string;
  niche?: string;
  youtube_playlist?: string;
  category?: string;
  default_tags?: string[];
  hashtags?: string[];
  music_mood?: string;
  [k: string]: unknown;
};

export type ConfigField = {
  key: string;
  label: string;
  group?: string;
  scope?: "channel" | "global";
  kind: "bool" | "number" | "text" | "path" | "url" | "select";
  min?: number;
  max?: number;
  step?: number;
  help?: string;
  options?: string[];
  options_source?: "niches" | "music" | "voice_models" | "openrouter_voice_models";
};

export type ChannelCredentials = {
  channel: string;
  oauth_client_present: boolean;
  youtube_token_present: boolean;
  youtube_refreshable: boolean;
  openrouter_present: boolean;
  env_keys?: string[];
  updated_at?: string | null;
};

export type ComputeHubStatus = {
  enabled: boolean;
  skip_local_ai: boolean;
  failover_to_openrouter: boolean;
  budget_mode: string;
  tpu_media_policy: string;
  tts_engine: string;
  allow_free_t4_clips: boolean;
  routes: {
    llm: boolean;
    image: boolean;
    video: boolean;
    voice: boolean;
    transcribe: boolean;
    lipsync?: boolean;
  };
  hub_dir: string;
  writable: boolean;
  stop_requested: boolean;
  online: boolean;
  state: string;
  gpu?: string | null;
  profile?: string | null;
  accelerator?: string | null;
  vram_gb?: number | null;
  capabilities?: string[];
  engines?: Record<string, string>;
  current_job?: string | null;
  updated_at?: string | null;
  age_sec?: number | null;
  heartbeat_stale_sec: number;
  counts: { pending: number; running: number; done: number; failed: number };
};

export type MovieCostEstimate = {
  duration_sec: number;
  scene_count: number;
  render_mode: string;
  resolution: string;
  recommended_model: string;
  lipsync_failover_model: string;
  stills_usd: number;
  video_usd: number;
  lipsync_failover_usd: number;
  deposit_fee_pct: number;
  estimated_usd_1x: number;
  estimated_usd_with_retakes: number;
  max_movie_cost_usd: number;
  within_cap: boolean;
  hub_online_lipsync: boolean;
  retake_multiplier: number;
};

export type TraceEvent = {
  seq: number;
  ts: string;
  event_type: string;
  task_type?: string;
  scene_index?: number | null;
  shot_index?: number | null;
  chosen_backend?: string;
  reason?: string;
  provider?: string;
  model?: string;
  prompt_preview?: string;
  response_preview?: string;
  latency_ms?: number | null;
  estimated_usd?: number | null;
  status?: string;
  decision?: string;
  lipsync_provider?: string;
  voice_timbre_warning?: boolean;
  [k: string]: unknown;
};

export type CastingProposal = {
  action: "add_character" | "add_outfit" | "update_voice" | "change_status" | "add_location" | "add_plot_mandate" | string;
  target_id?: string;
  display_name?: string;
  role?: string;
  cast_status?: string;
  immutable_traits?: string;
  outfits?: Record<string, string>;
  voice_profile?: string;
  personality_notes?: string;
  relationships?: Record<string, string>;
  summary?: string;
  scope?: string;
  episode_ref?: string;
  arc_note?: string;
  [k: string]: unknown;
};

export type CastingMessage = {
  role: "user" | "assistant" | string;
  content: string;
  proposals?: CastingProposal[];
  ts?: string;
};

export type PlotMandate = {
  id: string;
  summary: string;
  scope: string;
  status: string;
  authority: string;
  episode_ref?: string | null;
  created_at?: string;
};

export type CastingLedgerEvent = {
  event_id: string;
  ts: string;
  action: string;
  target_id: string;
  locked_by: string;
  episode_ref?: string | null;
  cast_status?: string | null;
  role?: string | null;
  note?: string;
};

export type RunTrace = {
  run_id: string;
  pipeline: string;
  channel?: string | null;
  universe_id?: string | null;
  status: string;
  duration_ms?: number | null;
  summary: {
    event_count: number;
    cache_hits: number;
    colab_calls: number;
    openrouter_calls: number;
    gtts_calls: number;
    musetalk_calls: number;
    errors: number;
    total_estimated_usd: number;
  };
  events: TraceEvent[];
};

export const api = {
  health: () => request<{ status: string }>("/v1/health"),
  status: (channel?: string) => request<StudioStatus>(`/v1/status${chQuery(channel)}`),
  computeHubStatus: () => request<ComputeHubStatus>("/v1/compute-hub/status"),
  voice: (channel?: string) => request<EffectiveVoiceInfo>(`/v1/voice${chQuery(channel)}`),
  voiceModels: (channel?: string, refresh = false) => {
    const qs = new URLSearchParams();
    if (channel) qs.set("channel", channel);
    if (refresh) qs.set("refresh", "1");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<VoiceCatalogPayload>(`/v1/voice/models${suffix}`);
  },
  pricingEstimate: (params: {
    pipeline: "shorts" | "long" | "movie";
    channel?: string;
    num_scenes?: number;
    num_images?: number;
    duration_sec?: number;
    render_mode?: "hybrid" | "all_video";
    resolution?: string;
    prompt_chars?: number;
    refresh?: boolean;
  }) => {
    const qs = new URLSearchParams({ pipeline: params.pipeline });
    if (params.channel) qs.set("channel", params.channel);
    if (params.num_scenes !== undefined) qs.set("num_scenes", String(params.num_scenes));
    if (params.num_images !== undefined) qs.set("num_images", String(params.num_images));
    if (params.duration_sec !== undefined) qs.set("duration_sec", String(params.duration_sec));
    if (params.render_mode) qs.set("render_mode", params.render_mode);
    if (params.resolution) qs.set("resolution", params.resolution);
    if (params.prompt_chars !== undefined && params.prompt_chars > 0) {
      qs.set("prompt_chars", String(params.prompt_chars));
    }
    if (params.refresh) qs.set("refresh", "1");
    return request<VerticalCostEstimate>(`/v1/pricing/estimate?${qs.toString()}`);
  },
  capabilities: (channel?: string) =>
    request<Record<string, unknown>>(`/v1/studio/capabilities${chQuery(channel)}`),
  channels: () => request<{ channels: string[]; active_channel?: string | null }>("/v1/channels"),
  createChannel: (channel: string) =>
    request<ChannelCredentials>("/v1/channels", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel }),
    }),
  activateChannel: (channel: string) =>
    request<{ active_channel: string }>("/v1/channels/active", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel }),
    }),
  catalogChannels: () => request<{ channels: string[] }>("/v1/catalog/channels"),
  catalogNiches: () => request<{ niches: string[] }>("/v1/catalog/niches"),
  catalogPlaylists: () =>
    request<{ shorts: PlaylistProfile[]; long: PlaylistProfile[] }>("/v1/catalog/playlists"),
  updatePlaylist: (kind: "shorts" | "long", key: string, updates: Record<string, unknown>) =>
    request<{ playlist: PlaylistProfile }>(
      `/v1/catalog/playlists/${encodeURIComponent(kind)}/${encodeURIComponent(key)}`,
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ updates }),
      },
    ),
  catalogMusic: () => request<{ tracks: string[] }>("/v1/catalog/music"),
  topics: (channel: string) =>
    request<TopicAudit>(`/v1/topics?channel=${encodeURIComponent(channel)}`),
  addTopic: (channel: string, topic_text: string) =>
    request<TopicAudit>("/v1/topics", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel, topic_text }),
    }),
  editTopic: (topic_hash: string, channel: string, topic_text: string) =>
    request<TopicAudit>(`/v1/topics/${encodeURIComponent(topic_hash)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel, topic_text }),
    }),
  deleteTopic: (topic_hash: string, channel: string) =>
    request<TopicAudit>(
      `/v1/topics/${encodeURIComponent(topic_hash)}?channel=${encodeURIComponent(channel)}`,
      { method: "DELETE" },
    ),
  unmarkTopic: (topic_hash: string, channel: string) =>
    request<TopicAudit>(
      `/v1/topics/${encodeURIComponent(topic_hash)}/unmark?channel=${encodeURIComponent(channel)}`,
      { method: "POST" },
    ),
  startRun: (body: Record<string, unknown>) =>
    request<RunRecord>("/v1/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  listRuns: () => request<{ runs: RunRecord[] }>("/v1/runs"),
  getRun: (runId: string) => request<RunRecord>(`/v1/runs/${runId}`),
  getRunTrace: (runId: string, eventType?: string) =>
    request<RunTrace>(
      `/v1/runs/${encodeURIComponent(runId)}/trace${eventType ? `?event_type=${encodeURIComponent(eventType)}` : ""}`,
    ),
  estimateMovie: (params: {
    duration: number;
    scene_count: number;
    render_mode: "hybrid" | "all_video";
    resolution?: "480p" | "720p";
  }) => {
    const qs = new URLSearchParams({
      duration: String(params.duration),
      scene_count: String(params.scene_count),
      render_mode: params.render_mode,
      resolution: params.resolution ?? "720p",
    });
    return request<MovieCostEstimate>(`/v1/movie/estimate?${qs.toString()}`);
  },
  getConfig: (channel?: string) =>
    request<Record<string, unknown>>(`/v1/config${chQuery(channel)}`),
  getEffectiveConfig: (channel?: string) =>
    request<EffectiveConfigPayload>(`/v1/config/effective${chQuery(channel)}`),
  patchConfig: (values: Record<string, unknown>, channel?: string) =>
    request<Record<string, unknown>>("/v1/config", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ channel, values }),
    }),
  resetConfig: () =>
    request<Record<string, unknown>>("/v1/config/reset", { method: "POST" }),
  scheduler: (channel?: string) =>
    request<SchedulerPayload>(`/v1/scheduler${chQuery(channel)}`),
  setScheduler: (enabled: boolean) =>
    request<SchedulerPayload>("/v1/scheduler/global", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled }),
    }),
  updateScheduler: (body: {
    channel: string;
    enabled: boolean;
    mode: "interval" | "cron";
    interval_minutes: number;
    cron?: string | null;
    active_window: ActiveWindow;
    keep_alive: KeepAlive;
    max_runs_per_day: number;
    skip_if_paused: boolean;
  }) =>
    request<SchedulerPayload>("/v1/scheduler", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  publishCatalogStats: () =>
    request<{ publish_runs: number; generations: number; blobs: number }>(
      "/v1/publish/catalog/stats",
    ),
  cinemaCatalogStats: () =>
    request<{ cinema_universes: number; cinema_runs: number; cinema_generations: number }>(
      "/v1/cinema/catalog/stats",
    ),
  channelCredentials: (channel: string) =>
    request<ChannelCredentials>(`/v1/channels/${encodeURIComponent(channel)}/credentials`),
  uploadOauthClient: (channel: string, client: Record<string, unknown>) =>
    request<ChannelCredentials>(`/v1/channels/${encodeURIComponent(channel)}/oauth-client`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ client }),
    }),
  saveChannelOpenRouter: (channel: string, OPENROUTER_API_KEY: string) =>
    request<ChannelCredentials>(`/v1/channels/${encodeURIComponent(channel)}/openrouter`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ OPENROUTER_API_KEY }),
    }),
  putChannelEnv: (channel: string, values: Record<string, string>) =>
    request<ChannelCredentials>(`/v1/channels/${encodeURIComponent(channel)}/env`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ values }),
    }),
  deleteChannelEnv: (channel: string, key: string) =>
    request<ChannelCredentials>(
      `/v1/channels/${encodeURIComponent(channel)}/env/${encodeURIComponent(key)}`,
      { method: "DELETE" },
    ),
  connectYoutube: (channel: string) =>
    request<{ auth_url: string; state: string; redirect_uri: string }>(
      `/v1/channels/${encodeURIComponent(channel)}/youtube/connect`,
      { method: "POST" },
    ),
  completeYoutube: (channel: string, code: string, state?: string) =>
    request<ChannelCredentials>(`/v1/channels/${encodeURIComponent(channel)}/youtube/complete`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code, state }),
    }),
  setup: (channel?: string) =>
    request<{
      items: { id: string; label: string; ok: boolean; hint: string }[];
      ready_to_produce: boolean;
      active_channel?: string | null;
      voice_provider?: string;
    }>(`/v1/setup${chQuery(channel)}`),
  configFields: () => request<{ fields: ConfigField[] }>("/v1/config/fields"),
  cleanupTemps: () => request<{ removed: number }>("/v1/maintenance/cleanup", { method: "POST" }),
  listDiagrams: () =>
    request<{ diagrams: { name: string; size_kb: number; path: string }[] }>("/v1/diagrams"),
  syncDiagrams: () =>
    request<{ ok: boolean; output: string }>("/v1/diagrams/sync", { method: "POST" }),
  listCinemaUniverses: () => request<{ universes: string[] }>("/v1/cinema/universes"),
  getCinemaUniverse: (id: string) =>
    request<{
      id: string;
      display_name: string;
      default_aspect_ratio: string;
      style_prefix: string;
      auto_cast_policy?: "confirm_all" | "auto_minor_only" | "auto_all";
      characters: {
        id: string;
        display_name: string;
        immutable_traits: string;
        voice_profile?: string;
        voice_engine?: string;
        voice_preset?: string | null;
        has_voice_seed?: boolean;
        reference_images: string[];
        outfits: Record<string, string>;
        role?: string;
        cast_status?: string;
        authority?: string;
        pinned?: boolean;
        canon_approval_status?: "pending" | "approved" | "rejected";
        canon_approval_note?: string;
        introduced_in?: string | null;
        last_seen_in?: string | null;
        departed_in?: string | null;
        personality_notes?: string;
        relationships?: Record<string, string>;
      }[];
      locations?: {
        id: string;
        display_name: string;
        environment_traits: string;
        lighting_default: string;
        reference_images: string[];
      }[];
      series?: {
        id: string;
        display_name: string;
        description: string;
        inherits_canon: boolean;
      }[];
      plot_mandates?: PlotMandate[];
    }>(`/v1/cinema/universes/${encodeURIComponent(id)}`),
  getCastingLedger: (universeId: string) =>
    request<{ universe_id: string; auto_cast_policy: string; events: CastingLedgerEvent[] }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/casting/ledger`,
    ),
  setAutoCastPolicy: (universeId: string, policy: "confirm_all" | "auto_minor_only" | "auto_all") =>
    request<{ universe_id: string; auto_cast_policy: string }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/casting/policy`,
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ policy }),
      },
    ),
  getCastingSession: (universeId: string, sessionId: string) =>
    request<{ universe_id: string; session_id: string; messages: CastingMessage[] }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/casting/sessions/${encodeURIComponent(sessionId)}`,
    ),
  sendCastingMessage: (universeId: string, sessionId: string, message: string) =>
    request<{
      universe_id: string;
      session_id: string;
      reply: string;
      proposals: CastingProposal[];
      messages: CastingMessage[];
    }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/casting/sessions/${encodeURIComponent(sessionId)}/message`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      },
    ),
  lockCastingProposal: (universeId: string, proposal: CastingProposal, generate_assets = false) =>
    request<{ status: string; action: string; target_id: string; assets_generated: string[] }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/casting/lock`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ proposal, generate_assets }),
      },
    ),
  updateCharacterLifecycle: (
    universeId: string,
    charId: string,
    body: { cast_status?: string; role?: string; authority?: string; pinned?: boolean; departed_in?: string },
  ) =>
    request(`/v1/cinema/universes/${encodeURIComponent(universeId)}/characters/${encodeURIComponent(charId)}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  approveCharacterModel: (universeId: string, charId: string, approved: boolean, note = "") =>
    request<{ id: string; canon_approval_status: string; canon_approval_note: string }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/characters/${encodeURIComponent(charId)}/model/approve`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved, note }),
      },
    ),
  fetchCharacterAssetBlob: async (universeId: string, charId: string, filename: string): Promise<string> => {
    const base = getApiBase();
    const token = getBearerToken();
    const headers: Record<string, string> = {};
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(
      `${base}/v1/cinema/universes/${encodeURIComponent(universeId)}/characters/${encodeURIComponent(charId)}/assets/${encodeURIComponent(filename)}`,
      { headers },
    );
    if (!res.ok) throw new ApiError(`API ${res.status}`, res.status);
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },
  listPlotMandates: (universeId: string) =>
    request<{ mandates: PlotMandate[] }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/plot-mandates`,
    ),
  addPlotMandate: (universeId: string, summary: string, scope = "next_episode", episode_ref?: string) =>
    request<{ mandates: PlotMandate[] }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/plot-mandates`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ summary, scope, episode_ref }),
      },
    ),
  updatePlotMandate: (universeId: string, mandateId: string, status: "active" | "fulfilled" | "archived") =>
    request<{ mandates: PlotMandate[] }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/plot-mandates/${encodeURIComponent(mandateId)}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      },
    ),
  createCinemaUniverse: (body: {
    id: string;
    display_name?: string;
    default_aspect_ratio?: string;
    style_prefix?: string;
  }) =>
    request("/v1/cinema/universes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  createCinemaSeries: (
    universeId: string,
    body: { id: string; display_name?: string; description?: string },
  ) =>
    request<{ universe_id: string; series_id: string }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/series`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      },
    ),
  createCinemaCharacter: (
    universeId: string,
    body: {
      id: string;
      display_name?: string;
      traits?: string;
      outfit_id?: string;
      outfit_description?: string;
      voice_profile?: string;
      voice_engine?: string;
      voice_preset?: string | null;
    },
  ) =>
    request(`/v1/cinema/universes/${encodeURIComponent(universeId)}/characters`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  generateCharacterPortrait: (universeId: string, charId: string) =>
    request<{ reference_image: string }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/characters/${encodeURIComponent(charId)}/portrait`,
      { method: "POST" },
    ),
  generateCharacterCanonPack: (universeId: string, charId: string) =>
    request<{ reference_images: string[] }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/characters/${encodeURIComponent(charId)}/canon-pack`,
      { method: "POST" },
    ),
  generateCharacterVoiceSeed: (universeId: string, charId: string) =>
    request<{ voice_seed: string }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/characters/${encodeURIComponent(charId)}/voice-seed`,
      { method: "POST" },
    ),
  createCinemaLocation: (
    universeId: string,
    body: { id: string; display_name?: string; environment_traits?: string; lighting_default?: string },
  ) =>
    request(`/v1/cinema/universes/${encodeURIComponent(universeId)}/locations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  generateLocationPlate: (universeId: string, locId: string) =>
    request<{ reference_image: string }>(
      `/v1/cinema/universes/${encodeURIComponent(universeId)}/locations/${encodeURIComponent(locId)}/plate`,
      { method: "POST" },
    ),
  listMovieRuns: () => request<{ runs: Record<string, unknown>[] }>("/v1/movie/runs"),
  listLongTopics: (niche: string) =>
    request<LongTopicAudit>(`/v1/topics/long?niche=${encodeURIComponent(niche)}`),
  addLongTopic: (niche: string, topicText: string) =>
    request<LongTopicAudit>("/v1/topics/long", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ niche, topic_text: topicText }),
    }),
  curateLongTopics: (niche: string, count = 5, durationMinutes = 10) =>
    request<LongTopicAudit & { added: string[] }>("/v1/topics/long/curate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ niche, count, duration_minutes: durationMinutes }),
    }),
  getMovieRun: (universeId: string, runId: string) =>
    request<Record<string, unknown>>(
      `/v1/movie/runs/${encodeURIComponent(universeId)}/${encodeURIComponent(runId)}`,
    ),
  startMovie: (body: Record<string, unknown>) =>
    request<RunRecord>("/v1/movie/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  approveMovie: (universeId: string, runId: string, stage: string, note = "", rejected = false) =>
    request<{ approvals: Record<string, unknown> }>(
      `/v1/movie/runs/${encodeURIComponent(universeId)}/${encodeURIComponent(runId)}/approve`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stage, note, rejected }),
      },
    ),
  resumeMovie: (
    universeId: string,
    runId: string,
    body: { channel: string; characters: string[]; outfits: Record<string, string>; profile: string },
  ) =>
    request<RunRecord>(
      `/v1/movie/runs/${encodeURIComponent(universeId)}/${encodeURIComponent(runId)}/resume`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      },
    ),
};
