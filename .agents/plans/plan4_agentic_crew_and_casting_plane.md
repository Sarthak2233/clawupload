# Plan 4: Agentic Movie Crew (`M9a`/`M9b`), Conversational Casting Plane (`M10`) & Long-Form Queue (`P10`)

> **Status:** Draft v2 for approval — **zero application code modified yet**. Governance & roadmap (`phases.json` v`1.13.1`, `PRODUCTION_HARNESS.md`, `AGENTS.md`) updated in sync so our locked vision stays clear during development.  
> **Branch:** `colab-compute-hub` (on top of pushed commit `2ccea61`).  
> **Golden Invariant:** Shorts and Long-form stay **deterministic pipelines** (no lip-sync, no last-frame I2V chaining, no agent loop inside rendering). All LangGraph multi-agent orchestration stays **strictly inside Cinema**.

---

## Goal: A Full Movie Production Crew + Conversational Casting Room

Think of the system as a small film studio with **3 clear layers**:
1. **6 AI Crew Agents** (only the roles that need creativity, memory, or visual judgment).
2. **8 Deterministic Python Crew Tools** (`\$0`, fast, repeatable — budget math, canon generation, TTS stitching, I2V rendering, FFmpeg chaining, lip-sync routing, editing, tracing).
3. **You — the Executive Producer** (chat anytime with the **Casting Director** to introduce/retire characters, and click **Approve** at key spend gates).

---

## Architecture Diagram (Crew + Conversational Casting Plane)

```mermaid
flowchart TD
    subgraph CastingRoom["Conversational Casting Plane (M10 — Two-Way: Creator-Driven OR Crew-Driven)"]
        UserChat["Creator Chat (Cinema PWA / CLI)"] <--> CastAgent["Agent 6: Casting Director"]
        CastAgent -->|"Creator mandate / Draft card"| Prop["CastingProposal (authority: creator | ai_auto)"]
        Prop -->|"confirm_all: click Lock & Inject"| Lock["Atomic Inject: character YAML + casting_ledger.yaml + SQLite sync"]
    end

    Brief["Episode Brief + Universe Bible + Pinned Creator Cast"] --> SR["Agent 1: Showrunner"]
    Lock -.->|"Creator-locked mandates steer script"| SR
    SR --> SW["Agent 2: Screenwriter (eval Inkling 2 Mini 1M ctx)"]
    SW --> CastChk{"Story needs new char or exit?"}
    CastChk -->|"Auto allowed (auto_cast_policy)"| AutoCast["Soft Auto-Cast / Soft-Bench (dormant/departed, NEVER delete YAML)"]
    AutoCast -.-> Lock
    CastChk -->|"Needs creator OK"| CastPause{{"Pause: Open Casting Room with pre-draft"}}
    CastPause -.-> CastAgent
    CastChk -->|"Cast settled"| DP["Agent 3: Director / Storyboarder"]
    DP --> SS["Agent 4A: Script Supervisor (Text Check)"]
    SS -->|"Fixable issue (max 2x)"| SW
    SS -->|"Pass"| CG["Tool: Cost & Cap Gate (cost_estimator.py)"]
    CG -->|"Over $ cap"| CapStop["Stop: blocked_budget_cap"]
    CG -->|"OK"| HA1{{"Human Gate A: Story & $ Approval"}}

    HA1 -->|"Approved"| CD["Tool: Canon & Voice Dept (packs + Qwen3-TTS seeds)"]
    CD --> KF["Tool: Keyframe Renderer (cheap stills)"]
    KF --> VC["Agent 4B: Vision Critic (eval Inkling 2 Mini img+txt)"]
    VC -->|"Drift / bad outfit (max 2x)"| Rep["Tool: Shot Repair (re-render failing shot only)"]
    Rep --> VC
    VC -->|"Pass"| HA2{{"Human Gate B: Picture Approval (optional in lite)"}}

    HA2 -->|"Approved"| SND["Tool: Sound Dept (dialogue_audio.py WAVs)"]
    SND --> VID["Tool: Video Dept (seedance I2V + FFmpeg last-frame chain)"]
    VID --> LS["Tool: Lip-Sync Dept (Free T4 MuseTalk -> OR failover)"]
    LS --> ED["Tool: Editor & Exporter (composer -> final.mp4)"]
    ED --> MQA["Agent 5: Master QA Reviewer"]
    MQA --> Out["Done + events.jsonl (optional OTel exporter)"]
```

---

## Core Design: Two-Way Casting Plane (`M10`)

The system supports **both** creative styles seamlessly — you can steer the story whenever you want, *or* let the crew evolve the cast naturally as scripts progress:

1. **Creator-Driven ("I bend the script"):** Open **Cinema → Casting Room** (or `studio universe cast chat <U>`) and add/modify/retire a character or set a **pinned story mandate** (e.g., *"Introduce Zara as Maya's rival in Episode 2"*). Those decisions are stamped **`authority: "creator"`** — the **Screenwriter must write the script around them**, and the AI **never** silently kills off, benches, or alters them.
2. **Crew-Driven ("The script drives the cast"):** As the Screenwriter advances the story, if a scene needs a new role (bartender, informant, rival) or an `ai_auto` character's arc naturally wraps up, the crew automatically drafts/introduces them or transitions them to **`dormant` / `departed`** according to **`auto_cast_policy`** — **never deleting** character YAMLs from disk, so every past episode and flashback stays intact!

### `auto_cast_policy` (Per-Universe Setting in `universe.yaml`)

| Mode | What Crew Does Automatically | What Still Pauses for You |
| :--- | :--- | :--- |
| **`confirm_all`** *(default — safest)* | Drafts new characters & suggested exits as preview cards | Every YAML write & status change |
| **`auto_minor_only`** *(balanced speed)* | Auto-injects **`guest` / `cameo`** roles & soft-benches (`dormant`) unused `ai_auto` characters (tagged `locked_by: "ai_auto"`, editable anytime) | `lead` / `recurring` characters, `deceased` exits, and **all** `authority: "creator"` characters |
| **`auto_all`** *(full story autopilot)* | Auto-invents, introduces, promotes, and soft-retires (`dormant` / `departed`) **`ai_auto`** characters across episodes to fit the script | Still respects `pinned` / `authority: "creator"` characters & `max_movie_cost_usd` spend cap |

### Safety Rules (Always On, Every Mode)
- **Chat stays strictly read-only (`Propose → Confirm → Lock`):** Talking in the Casting Room never silently mutates `universes/` — only clicking **Lock & Inject** (or an explicit `auto_minor_only` / `auto_all` **episode-planning node**) writes YAML + appends `casting_ledger.yaml`.
- **Soft-retirement only (zero deletion):** Removing a character from the active cast transitions `cast_status` to `dormant` / `departed` / `deceased` / `flashback_only` — YAML history, canon refs, and voice seeds remain on disk forever.
- **Cost separation:** Writing character YAML is **\$0 and instant**. Generating visual canon packs & `Qwen3-TTS` voice WAVs is controlled separately (so `auto_all` never burns paid API credits silently).
- **Reversible audit trail:** Every introduction, promotion, benching, or exit appends to `universes/<id>/casting_ledger.yaml` (`locked_by: "creator" | "ai_auto"`, `episode_ref`, `reason`, `cast_status`).

### Character Lifecycle & Authority Fields (Backward-Compatible YAML)
Optional new fields added to `CharacterSheet` ([schema.py](file:///home/sarakb/projects/clawupload/app/services/universe/schema.py)) — existing YAMLs continue loading with sensible defaults:

| Field | Default | Meaning |
| :--- | :--- | :--- |
| `role` | `"recurring"` | `lead` \| `recurring` \| `guest` \| `cameo` |
| `cast_status` | `"active"` | `active` \| `dormant` \| `departed` \| `deceased` \| `flashback_only` |
| `authority` | `"creator"` | `creator` (AI cannot kill/overwrite) \| `ai_auto` (crew may evolve/bench per policy) |
| `pinned` | `false` | When `true`, Screenwriter **must** honor this character in upcoming episode |
| `introduced_in` | `None` | Episode / run id where character entered |
| `last_seen_in` | `None` | Most recent episode / run id (helps crew bench unused `ai_auto` extras) |
| `departed_in` | `None` | Episode / run id where character exited (if any) |
| `personality_notes` | `""` | Speech rhythm, habits, goals for Screenwriter |
| `relationships` | `{}` | Map of `{other_char_id: "ally / rival / mentor"}` |

- **Enforcement:** The **Script Supervisor** warns if a `departed` or `deceased` character appears in a non-flashback scene, and flags if the Screenwriter forgot a `pinned: true` creator mandate!

---

## Rollout Phases (Clean, Incremental Waves)

### Wave 1 — `M9a`: LangGraph Crew Core, Checkpointing & Optional OTel Exporter
- Add `langgraph` + `langgraph-checkpoint-sqlite` (opt-in graceful fallback if not installed in minimal environments).
- New module `app/services/production_harness/crew_graph.py`:
  - Shared `MovieProductionState` (`TypedDict`) saved to SQLite (`output/cinema_graph.db`).
  - Nodes: `showrunner` → `screenwriter` → `uncast_check` → `director_dp` → `script_supervisor_text` → `cost_gate` → `human_story_approval (interrupt())`.
  - Bounded rewrite loop (`script_supervisor_text → screenwriter`, max **2** passes).
  - Keeps existing `compose_movie_mp4()` / `ProductionDirector.execute()` backward-compatible behind a config flag (`cinema.use_langgraph_crew: true|false`) until pilot-verified.
- Optional OpenTelemetry sink adapter inside [run_trace.py](file:///home/sarakb/projects/clawupload/app/services/observability/run_trace.py) (env `CLAWUPLOAD_OTEL_ENDPOINT` — maps existing events to `gen_ai.*` spans; `events.jsonl` **stays primary** and zero changes needed across the 15 instrumented services!).

### Wave 2 — `M9b`: Live Inkling 2 Mini Check, Vision Critic & Shot Repair
- Live-verify `thinkingmachines/inkling-2-mini` slug, image-input support, and exact pricing on OpenRouter before locking in [model_capabilities.yaml](file:///home/sarakb/projects/clawupload/app/configs/model_capabilities.yaml).
- Add `app/services/production_harness/qc/vision_critic.py` comparing each cheap keyframe (`\$0.01` or Free `T4` `\$0`) against the character's canon pack + location plate → returns `{verdict: pass|repair|reject, issues: [...], revised_prompt: ...}`.
- Wire bounded `shot_repair` loop (max **2** retries per shot) + optional **Gate B (Picture Approval `interrupt()`)** *before* paying for video clips.
- Upgrade `Master QA` node to write a concise human-readable final cut health summary.

### Wave 3 — `M10`: Two-Way Casting Director & Character Lifecycle Plane
- Extend [schema.py](file:///home/sarakb/projects/clawupload/app/services/universe/schema.py) and [registry.py](file:///home/sarakb/projects/clawupload/app/services/universe/registry.py) with `auto_cast_policy` on `UniverseBible` (`confirm_all | auto_minor_only | auto_all`), optional lifecycle/authority fields (`role`, `cast_status`, `authority`, `pinned`, `introduced_in`, `last_seen_in`, `departed_in`, `personality_notes`, `relationships`), `casting_ledger.yaml` append/read helpers, `update_character_status()` (soft-retirement only — never delete!), and `add_character_outfit()`.
- Add `app/services/cinema/casting_director.py`:
  - Loads Universe Bible, cast list (including `dormant`/`departed`/`deceased`), `pinned` mandates, locations, and optional recent screenplays.
  - Persistent thread history under `universes/<id>/casting_sessions/<thread_id>.json` (atomic writes, secret-free).
  - Chat mode: returns `{reply_text, proposals: [CastingProposal]}` — **strictly read-only** until explicit `lock_proposal()`.
  - Episode planning hook (`reconcile_script_cast()`): respects `auto_cast_policy` (`confirm_all` pauses, `auto_minor_only` auto-injects/benches `guest`/`cameo`/`ai_auto`, `auto_all` evolves `ai_auto` cast freely while protecting `authority: "creator"` / `pinned` mandates).
  - Routes LLM calls through Colab Hub `llm_batch` → budget OpenRouter (or `inkling-2-mini` once verified), traced via `run_trace.py`.
- API routes in [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py) (bearer-protected):
  - `GET /v1/cinema/universes/{id}/casting/ledger`
  - `GET/POST /v1/cinema/universes/{id}/casting/sessions`
  - `POST /v1/cinema/universes/{id}/casting/sessions/{sid}/message`
  - `POST /v1/cinema/universes/{id}/casting/lock` (atomic YAML + ledger + SQLite sync + optional canon/voice trigger!)
  - `PATCH /v1/cinema/universes/{id}/characters/{cid}/status` (supports `active|dormant|departed|deceased|flashback_only` + `pinned` toggle)
- CLI commands in [cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py):
  - `studio universe cast list <U>` / `chat <U>` / `lock <U> --proposal <file>` / `retire <U> <CHAR> --status dormant|departed --in <ep>` / `policy <U> --mode confirm_all|auto_minor_only|auto_all`
- PWA UI in [CinemaScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/CinemaScreen.tsx):
  - New **Casting Room** tab (`auto_cast_policy` selector, chat stream + structured **Proposal Preview Card** with one-click **Lock & Inject** button + **"Generate Canon & Voice Seed"** checkbox + **Casting Timeline / Ledger** showing `creator`/`ai_auto`, `pinned`, `active`/`dormant`/`departed`/`deceased`/`flashback_only` badges).

### Wave 4 (Independent / Parallel) — `P10`: Educational Long-Form Topic Queue
- Add `topics/long_<NICHE>.txt` queue parity in `topic_store.py` + optional upstream editorial topic-curator agent (writes drafts to queue for human review; **never** auto-renders; **no** lip-sync / **no** last-frame I2V chaining).

---

## Key Decisions to Confirm Before Building

> [!IMPORTANT]
> 1. **Default `auto_cast_policy`:** Keep **`confirm_all`** (safest) or default new universes to **`auto_minor_only`** (crew auto-invents/benches minor `guest`/`cameo`/`ai_auto` roles while pausing for leads & your pinned characters)?
> 2. **Rollout order:** Start implementing **`M10` (Casting Room)** *or* **`M9a` (LangGraph Crew Core)** first? *(Recommendation: **`M10` first** so you can immediately build/evolve your real cast at `\$0` before spending on video!)*
> 3. **Auto-generate assets on Lock:** Keep generating the Canon Pack + `Qwen3-TTS` Voice Seed as an **opt-in checkbox** (default unchecked so YAML locking stays instant & `\$0`), or automatic? *(Recommendation: opt-in checkbox.)*

---

## Verification Plan (When Approved)
- **TDD first** for every wave (`tests/test_cinema_canon/test_casting_director.py`, `tests/test_production_harness/test_crew_graph.py`, `tests/test_production_harness/test_vision_critic.py`, `tests/test_observability/test_otel_exporter.py`).
- Assert **hard safety invariants:** chat turns never mutate `universes/`; `lock` writes atomically and logs `casting_ledger.yaml`; `auto_minor_only` / `auto_all` never delete YAML and never override `authority: "creator"` or `pinned` characters; `departed`/`deceased` triggers continuity warning outside flashbacks (and missing `pinned` mandate warns at Gate A); LangGraph `interrupt()` resumes without re-running completed nodes; `ShotRepairNode` stops strictly at max **2** retries; Shorts/Long stay untouched.
- External LLMs strictly mocked in tests; `bash harness/verify.sh` + `cd client && npm run build` green; updated `movie_pipeline_flow.svg` visually verified.
