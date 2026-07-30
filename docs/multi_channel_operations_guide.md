# ClawUpload: Multi-Channel & Selective Shorts Operations Guide

This guide details how to operate ClawUpload across multiple YouTube channels, how to switch between **RSS Feed Digest** and **Non-RSS Prompt-Driven Shorts**, and how Docker Compose natively supports this multi-channel architecture.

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

---

## 2. Scenario Operational Guide

### Scenario A: Interactive Studio CLI (Local / Terminal)

When you run ClawUpload interactively in your terminal, the CLI automatically detects available channels and prompts you to select your target channel and content style:

```bash
./run.sh run
```

1. **Channel Selection Menu**:
   - The CLI scans `.env` for `YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>` keys and displays an interactive numbered list:
     ```
     === Available YouTube Channels ===
     [1] KIDS
     [2] TECH
     Select target channel number [1-2]: 2
     ```
2. **Content Mode Selection Menu**:
   - Next, it prompts you to choose the content type:
     ```
     === Shorts Content Mode ===
     [1] Shorts - RSS Feed Digest (rss_digest)
     [2] Shorts - Non-RSS Prompt-Driven (non_rss)
     [3] Long-Form Video (long_idea - available to all channels)
     Select content mode [1-3] (default 1): 2
     ```

---

### Scenario B: Explicit CLI Flags (Scripts / Automation / CI)

You can bypass interactive menus by passing `--channel` (`-c`), `--content-type`, and `--topic` flags directly to `./run.sh run` or `studio produce`:

#### 1. Producing a Tech "Software Shortcut" Short (`non_rss`)
```bash
./run.sh run --pipeline shorts \
  --channel TECH \
  --content-type non_rss \
  --topic "Three Vim Shortcuts That Save 10 Minutes a Day"
```
* **Behavior**: Uses `YOUTUBE_ACCESS_TOKEN_JSON_TECH` and uses the `script_short_non_rss` prompt template to create a punchy, fast-paced software tutorial short without scraping RSS news feeds.

#### 2. Producing a Kids Bedtime Story Short (`non_rss`)
```bash
./run.sh run --pipeline shorts \
  --channel KIDS \
  --content-type non_rss \
  --topic "The Little Star That Could Not Sleep"
```
* **Behavior**: Uses `YOUTUBE_ACCESS_TOKEN_JSON_KIDS` and shapes the AI persona to narrate an engaging, child-friendly bedtime story.

#### 3. Producing an RSS Feed Digest Short (`rss_digest`)
```bash
./run.sh run --pipeline shorts \
  --channel TECH \
  --content-type rss_digest
```
* **Behavior**: Uses `YOUTUBE_ACCESS_TOKEN_JSON_TECH`, fetches unuploaded news articles for the `TECH` domain, and generates a rapid-fire news digest.

#### 4. Producing a Long-Form Video (`long_idea`)
```bash
./run.sh run --pipeline long --channel TECH --topic "How Transformers Changed AI Forever"
```
* **Behavior**: Long-form videos remain universally available across all configured channels.

---

### Scenario C: Non-Interactive / Background Automation (Cron / Celery / Docker Worker)

For automated or background execution where CLI flags are not passed, export the environment variables in your scheduler or `.env` file:

```env
# Set the active target channel
CLAWUPLOAD_ACTIVE_CHANNEL=TECH

# Choose RSS Digest vs Non-RSS Prompt Mode
CLAWUPLOAD_SHORTS_CONTENT_TYPE=non_rss

# Choose AI Content Style (e.g. "Bite-Sized Tutorial", "Story")
CLAWUPLOAD_SHORTS_CONTENT_STYLE=Bite-Sized Tutorial

# Optional topic override for non_rss
CLAWUPLOAD_TOPIC="Python list comprehensions explained in 30 seconds"
```

When Celery workers or cron jobs invoke the pipeline, ClawUpload reads these variables, binds strictly to `YOUTUBE_ACCESS_TOKEN_JSON_TECH`, and invokes the corresponding AI prompt persona.

---

## 3. Does Docker Support This Shift? — **YES**

### Native Docker Compose Support via `env_file`

In our updated [docker-compose.yml](file:///home/sarakb/projects/clawupload/docker-compose.yml), the `clawupload`, `worker`, and `scheduler` services now configure:

```yaml
    env_file:
      - path: .env
        required: false
```

#### Why this matters:
- Previously, Docker Compose only forwarded variables explicitly listed under the `environment:` section (e.g. `- OPENROUTER_API_KEY=${OPENROUTER_API_KEY}`). Any new `<CHANNEL>` suffix (like `_TECH` or `_KIDS`) was ignored unless manually added to `docker-compose.yml`.
- With `env_file: .env`, **all** variables defined in your `.env` file—including arbitrary channel suffixes (`YOUTUBE_ACCESS_TOKEN_JSON_<ANY_NAME>`), API keys, and content mode selectors (`CLAWUPLOAD_ACTIVE_CHANNEL`, `CLAWUPLOAD_SHORTS_CONTENT_TYPE`)—are **automatically injected** into every Docker container.
- **Zero Container Rebuilds Required**: Adding a new channel to your `.env` file immediately makes it available inside Docker containers without modifying `docker-compose.yml` or rebuilding images.
