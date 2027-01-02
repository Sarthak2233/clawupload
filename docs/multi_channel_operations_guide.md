# ClawUpload: Multi-Channel & Topic-File Shorts Operations Guide

This guide details how to operate ClawUpload across multiple YouTube channels, how Shorts consume **topic files** (or a one-shot `--topic`), and how Docker Compose natively supports this multi-channel architecture.

---

## 1. Environment Variable Configuration (`.env`)

To control multiple channels without key collisions, add channel-specific OAuth token JSONs and Developer API Keys to your `.env` file using the `_<CHANNEL>` suffix:

```env
# ─────────────────────────────────────────────────────────────────────────────
# CHANNEL 1: TECH & CODING TUTORIALS
# ─────────────────────────────────────────────────────────────────────────────
YOUTUBE_ACCESS_TOKEN_JSON_TECH={"token":"...","refresh_token":"...","token_uri":"https://oauth2.googleapis.com/token","client_id":"...","client_secret":"...","scopes":["https://www.googleapis.com/auth/youtube.upload","https://www.googleapis.com/auth/youtube"]}
DEVELOPER_API_KEY_YOUTUBE_TECH=AIzaSy_ExampleKeyForTechChannel12345

# ─────────────────────────────────────────────────────────────────────────────
# CHANNEL 2: KIDS STORIES
# ─────────────────────────────────────────────────────────────────────────────
YOUTUBE_ACCESS_TOKEN_JSON_KIDS={"token":"...","refresh_token":"...","token_uri":"https://oauth2.googleapis.com/token","client_id":"...","client_secret":"...","scopes":["https://www.googleapis.com/auth/youtube.upload","https://www.googleapis.com/auth/youtube"]}
DEVELOPER_API_KEY_YOUTUBE_KIDS=AIzaSy_ExampleKeyForKidsChannel67890
```

> [!IMPORTANT]
> **Strict No-Fallback Rule**: When you select a specific channel (e.g., `TECH`), ClawUpload **strictly** loads `YOUTUBE_ACCESS_TOKEN_JSON_TECH` and `DEVELOPER_API_KEY_YOUTUBE_TECH`. It will never fall back to an un-suffixed token, ensuring zero risk of accidental uploads to the wrong channel.

Optional automation knobs:

```env
# Default channel when --channel is omitted (CLI / worker / scheduler)
CLAWUPLOAD_ACTIVE_CHANNEL=TECH
```

Do **not** use legacy `CLAWUPLOAD_SHORTS_CONTENT_TYPE`, `CLAWUPLOAD_SHORTS_CONTENT_STYLE`, or Shorts `CLAWUPLOAD_DOMAIN` — Shorts are unified on the topic-file / `--topic` idea pipeline (`shorts_idea`).

---

## 2. Scenario Operational Guide

### Scenario A: Interactive Studio CLI (Local / Terminal)

When you run ClawUpload interactively in your terminal, the CLI discovers available channels and prompts for topic source:

```bash
./run.sh run
```

1. **Channel Selection Menu**:
   - The CLI scans `.env` for `YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>` keys and displays an interactive numbered list:
     ```
     === Available YouTube Channels ===
     [1] KIDS
     [2] TECH
     Select target channel by number or name: 2
     ```
2. **Shorts Topic Source** (no RSS / content-mode menu):
   - For `--pipeline shorts` when neither `--topic` nor `--from-file` was passed:
     ```
     Shorts topic source:
       [1] Next topic from topics/shorts_<CHANNEL>.txt (--from-file)
       [2] Single topic prompt
     Select mode [1]: 1
     ```
   - Optionally prompts for `--num-images` / `--num-videos` hybrid scene counts.

---

### Scenario B: Explicit CLI Flags (Scripts / Automation / CI)

Bypass interactive menus with `--channel` (`-c`), `--from-file`, and/or `--topic`:

#### 1. Next Tech topic from file
```bash
./run.sh run --pipeline shorts \
  --channel TECH \
  --from-file
```
* **Behavior**: Uses `YOUTUBE_ACCESS_TOKEN_JSON_TECH`, reads the next unprocessed line from `topics/shorts_TECH.txt` via topic_store, runs `shorts_idea`, and marks the topic processed on success.

#### 2. One-shot Tech topic override
```bash
./run.sh run --pipeline shorts \
  --channel TECH \
  --topic "Three Vim Shortcuts That Save 10 Minutes a Day" \
  --num-images 4 --num-videos 2
```
* **Behavior**: Same channel OAuth and idea script path, but skips the topics file for this run.

#### 3. Kids bedtime story Short
```bash
./run.sh run --pipeline shorts \
  --channel KIDS \
  --topic "The Little Star That Could Not Sleep"
```
* **Behavior**: Uses `YOUTUBE_ACCESS_TOKEN_JSON_KIDS` and the Kids Shorts playlist profile from `playlists.yaml`.

#### 4. Long-form (unchanged)
```bash
./run.sh run --pipeline long --channel TECH --topic "How Transformers Changed AI Forever"
```
* **Behavior**: Long-form remains niche-driven and available across configured channels; `--channel` still binds upload credentials.

---

### Scenario C: Non-Interactive / Background Automation (Cron / Celery / Docker Worker)

For automated or background execution where CLI flags are not passed, set the active channel in your scheduler or `.env`:

```env
# Set the active target channel (only automation channel knob required)
CLAWUPLOAD_ACTIVE_CHANNEL=TECH
```

When Celery workers or scheduler jobs invoke Shorts, ClawUpload:

1. Binds strictly to `output/channels/<CHANNEL>/` (fallback `YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>` in `.env`)
2. Runs inside an isolated subprocess (`run_worker.py`) with `CLAWUPLOAD_CHANNEL_SCOPE=<CHANNEL>`
3. Pulls the next topic from `topics/shorts_<CHANNEL>.txt` (or `default_topics_file`)
4. Runs the unified `shorts_idea` pipeline (shared composer, 9:16, burn_subtitles, ≤180s)

Scheduler jobs are configured strictly per channel under `scheduler.channels.<CHANNEL>` (via PWA **Health & Farmer** or `./run.sh scheduler configure --channel <CH> …`). Legacy `playlists.yaml` `schedule:` entries never auto-enable a channel.

---

## 3. Does Docker Support This Shift? — **YES**

### Native Docker Compose Support via `env_file`

In [docker-compose.yml](../docker-compose.yml), the `clawupload`, `worker`, and `scheduler` services configure:

```yaml
    env_file:
      - path: .env
        required: false
```

#### Why this matters:
- Previously, Docker Compose only forwarded variables explicitly listed under the `environment:` section (e.g. `- OPENROUTER_API_KEY=${OPENROUTER_API_KEY}`). Any new `<CHANNEL>` suffix (like `_TECH` or `_KIDS`) was ignored unless manually added to `docker-compose.yml`.
- With `env_file: .env`, **all** variables defined in your `.env` file—including arbitrary channel suffixes (`YOUTUBE_ACCESS_TOKEN_JSON_<ANY_NAME>`), API keys, and `CLAWUPLOAD_ACTIVE_CHANNEL`—are **automatically injected** into every Docker container.
- **Zero Container Rebuilds Required**: Adding a new channel to your `.env` file immediately makes it available inside Docker containers without modifying `docker-compose.yml` or rebuilding images.

### Per-Channel Folder Store (Primary for Control API / PWA)

New and migrated channels are stored under one gitignored folder per channel:

```text
output/channels/<CHANNEL>/
  client_secrets.json
  youtube_token.json
  openrouter.key
  env.json             # optional per-channel env overrides
```

Resolution fallback order (current setups like `TOPICSDIGEST` keep working untouched):

1. `output/channels/<CHANNEL>/`
2. `.env` (`YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>`, `OPENROUTER_API_KEY`)
3. Project-root `youtube_token_<CHANNEL>.json`
4. Project-root `client_secrets.json` (skipped for newly created channel folders that have no `.env`/root token, preventing cross-channel inheritance)

To add a new channel in the PWA: open **More → Secrets** → **Add channel** → enter the channel name → upload that Google account's `client_secrets.json` → **Connect YouTube** → paste back the redirected URL or code (optional: save a channel OpenRouter key or `env.json` overrides; server keys like `CONTROL_API_BEARER_TOKEN` cannot be overridden per channel). This creates `output/channels/<CHANNEL>/` and `topics/shorts_<CHANNEL>.txt` without altering existing channels. Verify readiness anytime in **More → Setup** or `./run.sh setup --channel <CHANNEL>` (both call `build_setup_checklist()`).

Equivalent HTTP endpoints (bearer required): `POST /v1/channels`, `PUT /v1/channels/{channel}/oauth-client`, `PUT /v1/channels/{channel}/openrouter`, `PUT /v1/channels/{channel}/env`, `DELETE /v1/channels/{channel}/env/{key}`, `POST /v1/channels/{channel}/youtube/connect`, `POST /v1/channels/{channel}/youtube/complete`, `PUT /v1/channels/active`.

> **Strict Separation with Colab Compute Hub:** Channel credentials (`output/channels/<CHANNEL>/`), `.env`, and `CONTROL_API_BEARER_TOKEN` must **never** be placed inside `MyDrive/ai-compute-hub/` or `compute_hub/` job manifests. Google Drive only carries non-secret compute jobs, outputs, and `heartbeat.json` (`ComputeHubClient` raises `SecretInManifestError` if any secret-like key appears).

### StudioState channel defaults (optional)

```bash
./run.sh channels activate TOPICSDIGEST
# optional override path; otherwise playlists.yaml topics_file wins
./run.sh config set active_configurations.shorts.default_topics_file topics/shorts_TOPICSDIGEST.txt
```
