# Implementation Plan (v3 — Foolproof Red-Team Audit): Strict Channel-Scoped Workspaces + Sequel Memory + Release Gate

## Goal Description

Turn ClawUpload into a **true channel-wise product**: switching the active channel in the top bar switches **every** feature into its own isolated workspace — with **zero `"All channels"` view anywhere**.

In addition, give Cinema **automatic sequel continuity** across episodes and a clean **Prepare → Review & Edit → Release** flow:
1. Finished episodes automatically append a concise recap (`summary`, `ending_state`, `cliffhanger`, `characters_seen`) to `universes/<U>/episode_log.yaml`.
2. Drafting Episode *N+1* automatically injects the **last 3 episode recaps** into `build_beat_sheet()` so the story continues naturally.
3. **Prepare Episode (Review Draft)** generates the full script, beat sheet, shot list, continuity audit, and cost estimate on **CPU + cheap LLM (`$0` GPU)**, pausing at Gate A.
4. During review, you can **edit the title, premise, scene narration/visual prompts, screenplay, and shot notes** right in the UI (re-running continuity + cost check on CPU).
5. Clicking **Release Episode** approves Gate A, resumes the `CinemaCrewGraph` checkpoint, and only *then* kicks off image/video/voice/lip-sync production compute.

---

## Locked Architecture Decisions (From `/grill`)

| Axis | Locked Choice |
|---|---|
| **Universe storage** | Keep files under `universes/<id>/`; add **`owner_channel`** field to `universe.yaml` (strictly filtered by active channel everywhere; `_example` stays an unassigned template). |
| **Isolation scope** | **Strict full isolation:** Universes, Movie runs, Long-Form queues, Playlists, Publish & Cinema catalog stats, RunPod status/history, Recent Runs, and Workflows. |
| **Story format** | **`story_mode`**: `standalone` (1 complete movie, no cliffhanger), `limited_series` (exact `planned_episodes`, e.g., 2-part or 3-part trilogy with automatic **Finale** ending on episode *N*), or `episodic` (open-ended ongoing series). |
| **Sequel memory** | Auto-append each completed episode to `universes/<U>/episode_log.yaml`; inject last **3** episodes into the next episode's script prompt (plus the exact ending/finale directive for `standalone` / `limited_series`). |
| **Review & Release** | Prepare draft (`$0` GPU) → edit full script/scenes in UI → click **Release Episode** → start GPU/API rendering. |
| **UI hard lock** | **Zero `"All channels"` view anywhere** — remove `"Show All Channels"` and `"Include older unscoped runs"` from `/workflows`; every screen obeys the header's active channel. |

---

## Foolproof Red-Team Audit (v3 — 10 Real Codebase Catches)

Auditing `director.py`, `movie_pipeline.py`, `llm_orchestrator.py`, `long_video_pipeline.py`, `watchdog.py`, and all Control API routes caught **10 concrete bugs/leaks** in v2 that are now fixed directly in this plan:

| # | Catch (Verified in Live Code) | Hardening Built Into v3 |
|---|---|---|
| **1** | **`ProductionDirector` (not `MoviePipeline`) owns planning, `manifest.json`, and completion — and `cinema.use_langgraph_crew` defaults to `False`.** Wiring sequel context only into `crew_graph.py` would skip the default non-LangGraph path! | Inject `prior_episodes_context` + `story_mode`/`planned_episodes` in **both** `director.py._run_planning()` and `crew_graph.py.screenwriter()`. Call `record_completed_episode()` in `director.py._attempt_render()` after master QC succeeds. |
| **2** | **Cross-channel IDOR bypasses on direct-ID routes.** Filtering list endpoints alone leaves `/v1/cinema/universes/{u}/*`, `/v1/movie/runs/{u}/{id}/*`, `/v1/runs/{id}/*`, `/v1/workflows/{id}/graph`, and `/v1/runpod/*` accessible across channels. | Add shared `assert_universe_owner(u, channel)` and `assert_run_owner(run_id, channel)` guards returning **`403 Forbidden`** when a channel targets another channel's resource (passing `channel` from UI + checking `manifest.json` / `owner_channel`). |
| **3** | **Double-release & edit-during-render race conditions.** Double-clicking **Release Episode** would spawn two GPU/API render threads and double-bill credits; editing a script mid-render would desync shots and audio. | Add atomic `release_state: "draft" \| "releasing" \| "released" \| "completed"` in `manifest.json`. Reject duplicate `POST /release` and post-release `PUT /script` with **`409 Conflict`**. Reject `POST /v1/movie/runs` with **`409 Conflict`** on a `completed` standalone/limited universe until extended. |
| **4** | **Stale artifacts after `PUT /script` edits.** Updating only `beat_sheet.json` leaves `screenplay.md`, `shot_list.json`, `scene_state_ledger.json`, `continuity_report.json`, and cost estimate out of sync. | `PUT /script` regenerates all dependent CPU artifacts atomically together on disk and returns updated warnings + cost estimate. `resume=True` reads the edited `beat_sheet.json` + `shot_list.json` from disk. |
| **5** | **Silent `LongVideoPipeline` cross-channel queue leak.** `long_video_pipeline.py` lines 95 & 321 call `next_unprocessed_long_topic(niche)` and `mark_long_topic_processed(...)` **without `channel`**. | Pass `channel=os.getenv("CLAWUPLOAD_CHANNEL_SCOPE") or target_channel` (opt-in carve-out; `channel=None` default preserved for legacy unit tests). |
| **6** | **Playlists ignored at upload time if only changed in API.** `run_worker.py` / `shorts_pipeline.py` / `long_video_pipeline.py` call `get_playlists_config()` directly. | Load `output/channels/<CH>/playlists.yaml` overrides inside `run_worker.py` / `effective_config.py` (as well as `/v1/catalog/playlists`) so uploads always hit the active channel's playlist. |
| **7** | **Colab Hub LLM path skipped if prompt text is appended too late.** `_request_llm_beat_sheet()` calls `try_hub_llm(...)` before OpenRouter. | Append the `story_mode` / `planned_episodes` / last-3-recaps block right after `plot_mandates` (before `try_hub_llm(...)`) so **both** Colab Hub and OpenRouter receive it — and stamp `story_mode`/`episode_number`/`planned_episodes` onto `_deterministic_beat_sheet()` too. |
| **8** | **Premature completion on `dry_run`, `review_only`, or failed render.** Appending to `episode_log.yaml` on draft/failure would falsely lock a `standalone` movie as `completed`. | Only append to `episode_log.yaml` and flip `universe_status = "completed"` after a real non-`dry_run`, non-`review_only` render completes cleanly (idempotent by `run_id`, atomic YAML write). |
| **9** | **`RunPodWatchdog` already records `channel` (`watchdog.py:95`), just doesn't filter reads!** | Keep existing `record_session()` schema untouched; add `channel: str | None = None` filtering to `active_sessions(channel=...)` and `history(limit=25, channel=...)`. |
| **10** | **UI stale flash on fast channel switches.** Slow HTTP responses from Channel A can overwrite Channel B's screen after switching the topbar dropdown. | Clear screen state synchronously on `active` channel change and cancel in-flight requests with `AbortController` across `CinemaScreen`, `WorkflowsScreen`, `TopicsScreen`, `ConfigScreen`, `HealthScreen`, and `StatusScreen`. |

---

## User Review Required

> [!IMPORTANT]
> **Long-Form queue naming (`topic_store.py`):** Existing `topics/long_<NICHE>.txt` files are global by niche. Under strict isolation, new channel-scoped queues live at `topics/long_<CHANNEL>_<NICHE>.txt` (with history at `output/topics_processed_long_<CHANNEL>_<NICHE>.csv`). Existing global files remain untouched and can be copied into a channel using a one-shot CLI helper (`topics long-assign --channel <CH> --niche <N>`) — never silently shared between channels.

> [!WARNING]
> **Hard-locking legacy unowned universes / runs:** Existing universes without `owner_channel` (except `_example`), movie runs without `channel` in `manifest.json`, and old RunPod sessions without `channel` will **not** appear inside any channel until assigned via the explicit CLI migration helper (`./run.sh channels claim --channel <CH>`) or recreated inside that channel.

---

## Proposed Changes

### 1. Universe `owner_channel` & Episode Sequel Log (`app/services/universe/`)

#### [MODIFY] [schema.py](file:///home/sarakb/projects/clawupload/app/services/universe/schema.py)
- Add `owner_channel: str | None = None` to `UniverseBible`.
- Add story-format fields to `UniverseBible` (backward-compatible defaults):
  - `story_mode: str = "episodic"` (`"standalone"` | `"limited_series"` | `"episodic"`)
  - `planned_episodes: int | None = None` (`1` for `standalone`; exact count such as `2` or `3` for `limited_series`; `None` for `episodic`)
  - `universe_status: str = "active"` (`"active"` | `"completed"` | `"archived"`)
- Add `EpisodeLogEntry` dataclass:
  ```python
  @dataclass
  class EpisodeLogEntry:
      episode_number: int
      run_id: str
      title: str
      premise: str = ""
      summary: str = ""
      ending_state: str = ""
      cliffhanger: str = ""
      characters_seen: list[str] = field(default_factory=list)
      series_id: str | None = None
      created_at: str = ""
  ```

#### [MODIFY] [registry.py](file:///home/sarakb/projects/clawupload/app/services/universe/registry.py)
- Update `init_universe(..., owner_channel: str | None = None, story_mode: str = "episodic", planned_episodes: int | None = None)` to normalize and persist `owner_channel`, `story_mode` (`standalone` forces `planned_episodes=1`), `planned_episodes`, and `universe_status: "active"` inside `universe.yaml`.
- Update `load_bible()` to read `owner_channel`, `story_mode`, `planned_episodes`, and `universe_status`.
- Add `set_universe_status(universe_id, status)` and `extend_planned_episodes(universe_id, additional=1)` (so if you ever decide to turn a completed trilogy into a 4-part arc, it's one explicit click!).
- Update `list_universes(channel: str | None = None)` to filter strictly by `owner_channel` when `channel` is provided (skipping `_example` and unowned universes).
- Add `assign_universe_channel(universe_id, channel)` helper (used by explicit claim/migration CLI).
- Add episode sequel log helpers backed by `universes/<U>/episode_log.yaml` (atomic YAML write):
  - `read_episode_log(universe_id, series_id=None) -> list[EpisodeLogEntry]`
  - `append_episode_log(universe_id, entry: EpisodeLogEntry) -> EpisodeLogEntry` (idempotent by `run_id`, auto-increments `episode_number`; marks `universe_status = "completed"` when `episode_number >= planned_episodes` for `standalone` / `limited_series`)
  - `get_recent_sequel_context(universe_id, limit=3, series_id=None) -> str` (compact `"Previously on..."` block + **pacing/ending directive**:
    - `standalone`: *"COMPLETE STANDALONE FILM — resolve the entire story with a definitive ending. No cliffhanger or sequel hook."*
    - `limited_series` (mid-part): *"Part {X} of {N} — advance the main arc and end on tension/handoff into Part {X+1}."*
    - `limited_series` (final part): *"FINAL PART ({N} of {N}) — resolve every open thread with a definitive finale. No cliffhanger."*
    - `episodic`: *"Ongoing episodic series — continue prior threads naturally."*
  )

---

### 2. Sequel Injection + Review/Edit/Release Flow (`app/services/cinema/`, `production_harness/`, `pipelines/`)

#### [NEW] [sequel_memory.py](file:///home/sarakb/projects/clawupload/app/services/cinema/sequel_memory.py)
- `build_episode_recap(beat_sheet, run_id, series_id=None) -> EpisodeLogEntry`: deterministically extracts title, premise, summary, last scene ending state, cliffhanger hint, and cast list (zero extra GPU cost; optional cheap LLM summarization later if desired).
- `record_completed_episode(universe_id, run_id, beat_sheet, *, series_id=None, registry=None) -> EpisodeLogEntry`: writes idempotently into `episode_log.yaml`.

#### [MODIFY] [llm_orchestrator.py](file:///home/sarakb/projects/clawupload/app/services/cinema/llm_orchestrator.py)
- Add optional `prior_episodes_context: str | None = None` to `build_beat_sheet()` and `_request_llm_beat_sheet()`, appending the `"Previously on this universe:"` block cleanly alongside `plot_mandates` so Episode *N+1* continues prior threads.

#### [MODIFY] [crew_graph.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/crew_graph.py)
- Add `prior_episodes_context: str` to `MovieProductionState`.
- In `screenwriter`, automatically load `reg.get_recent_sequel_context(state["universe_id"], limit=3)` and pass it into `build_beat_sheet()`.
- Stamp `channel` onto `MovieProductionState` so checkpoints in `output/cinema_graph.db` carry native channel attribution!

#### [MODIFY] [director.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/director.py)
- Stamp `channel`, `story_mode`, `episode_number`, `planned_episodes`, and `release_state: "draft"` in `manifest.json` (`atomic` temp-file + `os.replace()`).
- Reject starting a run on a `completed` standalone/limited universe unless explicitly extended.
- Inject `reg.get_recent_sequel_context(p.universe_id, limit=3, series_id=p.series_id)` into `build_beat_sheet()` in the default **non-LangGraph** path as well as passing it through `CinemaCrewGraph` when `use_langgraph_crew=True`.
- In `_attempt_render()` (only when `not dry_run and not review_only` and render succeeds), call `record_completed_episode(...)` and set `manifest["release_state"] = "completed"`.
- In `_resume_render()`, load saved `beat_sheet.json` + `shot_list.json` + `manifest.json` from disk (honoring any script edits saved during Review!).

#### [MODIFY] [movie_pipeline.py](file:///home/sarakb/projects/clawupload/app/pipelines/movie_pipeline.py)
- Accept optional `plot_prompt` pass-through (already stored on `self.plot_prompt`) and keep thin delegation to `ProductionDirector`.

---

### 3. Strict Per-Channel Isolation for Remaining Global Stores

#### [MODIFY] [topic_store.py](file:///home/sarakb/projects/clawupload/app/services/content/topic_store.py)
- Add optional `channel: str | None = None` to `long_topics_file_path`, `_long_history_path`, `load_long_topics`, `next_unprocessed_long_topic`, `mark_long_topic_processed`, `list_long_topics_audit`, `add_long_topic`, and rewrite helpers.
- When `channel` is provided, store strictly at `topics/long_<CHANNEL>_<NICHE>.txt` and `output/topics_processed_long_<CHANNEL>_<NICHE>.csv` (preserving existing calls without `channel` only for backward-compatible CLI scripts).

#### [NEW] [channel_playlists.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/channel_playlists.py)
- Per-channel playlist override store at `output/channels/<CH>/playlists.yaml`:
  - `load_channel_playlists(channel)` merges base `app/configs/playlists.yaml` defaults with channel overrides.
  - `update_channel_playlist(channel, kind, key, updates)` writes strictly inside `output/channels/<CH>/playlists.yaml` (never mutates shared `app/configs/playlists.yaml`!).

#### [MODIFY] [api.py](file:///home/sarakb/projects/clawupload/app/services/studio_catalog/api.py) & SQLite catalog stats helper
- Add channel-scoped stats methods (public via `services.studio_catalog.api` only, preserving `catalog_fitness.py`):
  - `publish_stats(channel: str | None = None)`
  - `cinema_stats(universe_ids: list[str] | None = None)` (passing only universes owned by the active channel!).

#### [MODIFY] [long_video_pipeline.py](file:///home/sarakb/projects/clawupload/app/pipelines/long_video_pipeline.py)
- Minimal 2-line carve-out: pass `channel=os.getenv("CLAWUPLOAD_CHANNEL_SCOPE") or None` to `next_unprocessed_long_topic(...)` and `mark_long_topic_processed(...)` so Long-Form runs never draw from another channel's queue.

#### [MODIFY] [watchdog.py](file:///home/sarakb/projects/clawupload/app/services/runpod/watchdog.py)
- `record_session()` already stores `channel`; add `channel: str | None = None` filter to `active_sessions(channel=...)` and `history(limit=25, channel=...)`.

---

### 4. Control API Strict Channel Enforcement & Script Review/Release Routes (`app/control_api/main.py`)

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py)
- **Strict channel filtering on existing endpoints:**
  - `GET /v1/cinema/universes?channel=<CH>` — returns only universes where `owner_channel == CH`.
  - `POST /v1/cinema/universes` — requires/saves `owner_channel` from body (active channel).
  - `GET /v1/movie/runs?channel=<CH>` — filters strictly by resolved `manifest.json["channel"]` / universe `owner_channel`.
  - `GET /v1/topics/long?channel=<CH>&niche=<N>` & `POST /v1/topics/long` & `/curate` — pass `channel` into `topic_store`.
  - `GET /v1/catalog/playlists?channel=<CH>` & `PUT /v1/catalog/playlists/{kind}/{key}?channel=<CH>` — use `channel_playlists.py`.
  - `GET /v1/publish/catalog/stats?channel=<CH>` & `GET /v1/cinema/catalog/stats?channel=<CH>` — strictly scoped to active channel (and its owned universes).
  - `GET /v1/runpod/status?channel=<CH>` & `GET /v1/runpod/history?channel=<CH>` — strictly scoped to active channel.
  - `GET /v1/runs?channel=<CH>` — filters registry runs to active channel.
  - `GET /v1/workflows/runs?channel=<CH>` — default strict (`include_unscoped=False`).
- **Shared IDOR guards:** `assert_universe_owner(universe_id, channel)` and `assert_run_owner(run_id, channel)` returning **`403 Forbidden`** across direct-ID routes (`universes/{u}/*`, `movie/runs/{u}/{id}/*`, `runs/{id}/*`, `workflows/{id}/graph`).
- **New Story Format, Sequel Memory & Edit-Before-Release routes:**
  - `GET /v1/cinema/universes/{universe_id}/episodes?channel=<CH>` — returns `episode_log.yaml` entries for the owned universe.
  - `POST /v1/cinema/universes/{universe_id}/extend` — increments `planned_episodes` by `count` (default `1`) and flips `universe_status` back to `"active"`.
  - `PUT /v1/movie/runs/{universe_id}/{run_id}/script` — rejects with `409 Conflict` once `release_state in ("releasing", "released", "completed")`; otherwise atomically updates `beat_sheet.json`, regenerates `screenplay.md`, `shot_list.json`, `scene_state_ledger.json`, `continuity_report.json`, and `manifest["cost_gate"]` on CPU (`$0` GPU).
  - `POST /v1/movie/runs/{universe_id}/{run_id}/release` — rejects wrong channel (`403`) or duplicate release (`409`); atomically sets `release_state="releasing"`, approves Gate A, resumes `CinemaCrewGraph` if waiting on `langgraph_interrupt`, and starts background production render reading the edited artifacts from disk.

---

### 5. Frontend Hard-Locked Channel Workspace & Review/Release UI (`client/`)

#### [MODIFY] [client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts)
- Pass `channel` into `listCinemaUniverses(channel)`, `listMovieRuns(channel)`, `listRuns(channel)`, `publishCatalogStats(channel)`, `cinemaCatalogStats(channel)`, `runpodHistory(channel)`, `catalogPlaylists(channel)`, `updateCatalogPlaylist(..., channel)`, `longTopics(niche, channel)`.
- Add `getUniverseEpisodes(universeId)`, `updateMovieScript(universeId, runId, body)`, and `releaseMovieRun(universeId, runId, body)`.

#### [MODIFY] [WorkflowsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/WorkflowsScreen.tsx)
- **Remove `"Show All Channels"` toggle and `"Include older unscoped runs"` checkbox completely** (hard lock to topbar `active` channel!).
- Automatically clear selected `run` and refetch when the user switches the topbar channel.

#### [MODIFY] [CinemaScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/CinemaScreen.tsx) & [MovieRunsTab.tsx](file:///home/sarakb/projects/clawupload/client/src/components/cinema/MovieRunsTab.tsx)
- Scope universes and movie runs strictly to `active` channel; reset selected universe/run on channel switch so zero stale cross-channel data ever lingers.
- Add **Story Format** selector in the **New Universe** form (`Standalone 1-Part Film` / `Limited Series — 2, 3, … Parts` / `Ongoing Episodic`) and show a clear badge on every universe (`Standalone`, `Part 2 of 3`, `Completed`).
- Prevent launching another episode on a `completed` standalone/limited universe unless the user clicks **Extend +1 Episode**.
- Add **Episode Sequel Timeline** panel (shows Episode 1, 2, 3… recaps from `episode_log.yaml` that feed the next script).
- Add **Script & Scene Review Editor** inside `MovieRunsTab` when a run is in draft/review (`awaiting_story_approval` / `blocked_at_approval`):
  - Editable **Title**, **Premise**, **Scene narration & visual prompts**, and **Screenplay Markdown**.
  - **Save Draft Edits** button (CPU re-check of continuity + cost gate).
  - Prominent vermilion **Release Episode** button (explicitly triggers Gate A approval + `CinemaCrewGraph` resume + GPU/API render start!).

#### [MODIFY] [StatusScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/StatusScreen.tsx), [TopicsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/TopicsScreen.tsx), [ConfigScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/ConfigScreen.tsx), [HealthScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/HealthScreen.tsx)
- Pass `active` channel into every query (`listRuns`, `publishCatalogStats`, `cinemaCatalogStats`, `longTopics`, `catalogPlaylists`, `runpodHistory`) and clear/refetch immediately on channel switch.

---

### 6. Explicit Migration CLI Helper (`app/cli/main.py`)

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py)
- Add `./run.sh channels claim --channel <CH> [--universe <U>] [--movie-run <U/ID>] [--long-niche <N>]` so any legacy unowned universe, movie run, or global `long_<NICHE>.txt` can be explicitly claimed by a channel (zero silent cross-channel sharing).

---

## Verification Plan

### Automated Tests (TDD First)
1. `tests/test_universe/test_channel_owner_and_episode_log.py` — `owner_channel` filtering (excludes `_example` and other channels), `story_mode` validation (`standalone` forces `planned_episodes=1`), auto-completion on final part, `extend_planned_episodes()`, idempotent `episode_log.yaml` append/increment, and `get_recent_sequel_context(limit=3)` pacing/finale directives.
2. `tests/test_cinema_canon/test_sequel_memory_and_release.py` — `build_beat_sheet()` receives `prior_episodes_context`; `record_completed_episode()` runs on completion; editing a draft script re-checks continuity & cost gate before releasing.
3. `tests/test_control_api/test_strict_channel_isolation.py` — cross-channel isolation across `universes`, `movie/runs`, `topics/long`, `catalog/playlists`, `publish/catalog/stats`, `cinema/catalog/stats`, `runpod/history`, `runs`, and `workflows/runs` (verifies Channel A never sees Channel B's data!).
4. `tests/test_control_api/test_movie_script_edit_and_release.py` — `PUT /v1/movie/runs/{u}/{id}/script` persists edits and re-evaluates continuity; `POST /v1/movie/runs/{u}/{id}/release` rejects wrong-channel calls (`403/404`), resumes `CinemaCrewGraph`, and triggers production.
5. Full gate:
   ```bash
   npm --prefix client run build
   bash harness/verify.sh
   ```

### Manual Verification
1. Create two channels (**A** and **B**). Create a universe under **A**, prepare Episode 1 draft (`$0` GPU), edit a scene narration, click **Save Draft Edits**, then click **Release Episode**.
2. Confirm Episode 1 appears in **A → Cinema → Episode Log** (`episode_log.yaml`), and preparing Episode 2 automatically includes Episode 1's recap context.
3. Switch header channel to **B** → verify **A**'s universes, movie runs, Long queue, playlist overrides, catalog stats, RunPod history, and workflows all disappear cleanly (zero `"All channels"` option anywhere).
