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

1. Binds strictly to `YOUTUBE_ACCESS_TOKEN_JSON_TECH`
2. Uses StudioState `active_configurations.shorts.default_channel` if env/CLI omit channel
3. Pulls the next topic from the channel topics file (`topics/shorts_TECH.txt` / `default_topics_file`)
4. Runs the unified `shorts_idea` pipeline (shared composer, 9:16, burn_subtitles, ≤60s)

Scheduler jobs are keyed by channel (e.g. `shorts_TECH`) from `playlists.yaml` schedule entries.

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

### StudioState defaults (optional)

```bash
./run.sh config set active_configurations.shorts.default_channel TECH
# optional override path; otherwise playlists.yaml topics_file wins
./run.sh config set active_configurations.shorts.default_topics_file topics/shorts_TECH.txt
```
