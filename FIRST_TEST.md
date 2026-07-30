# First test / smoke checklist

Full operator documentation (all control planes, commands, recipes, troubleshooting) lives in one place:

* **[docs/OPERATIONS_MANUAL.md](docs/OPERATIONS_MANUAL.md)** — especially **§2 First-time setup** and **§11 Recipes**.
* **[docs/multi_channel_operations_guide.md](docs/multi_channel_operations_guide.md)** — **Multi-Channel OAuth & Selective Shorts Guide** (channel suffixing, `non_rss` vs `rss_digest` modes, and automation).

Minimal first pass (RSS feed digest):

```bash
./run.sh setup
./run.sh status
./run.sh rss refresh
./run.sh run --pipeline shorts --domain general
```

Multi-channel & Non-RSS Shorts test (uses channel-suffixed `.env` keys like `YOUTUBE_ACCESS_TOKEN_JSON_TECH`):

```bash
# Interactive channel & mode selection menu (prompts to choose channel [1..N] and content mode [1..3]):
./run.sh run --pipeline shorts

# Non-interactive / script override for a specific channel and custom prompt topic:
./run.sh run --pipeline shorts \
  --channel TECH \
  --content-type non_rss \
  --topic "Three Vim Shortcuts That Save 10 Minutes a Day"
```

Long video with explicit scene/image counts (mins: scenes ≥ 8, images ≥ 4, images ≤ scenes):

```bash
# Persist defaults (optional):
./run.sh config set active_configurations.long.num_scenes 12
./run.sh config set active_configurations.long.num_images 8

# Or pass per-run CLI flags (override StudioState):
./run.sh run --pipeline long --niche religion \
  --topic "Did Every Religion Begin from the Same Ancient Human Story?" \
  --prompt-override "$(cat ./script.txt)" \
  --num-scenes 10 --num-images 7
```

That run generates **9 AI stills** + **5 AI silent video clips** (14 scenes total).

For farmer, XTTS, music paths, checkpoint redo, and OAuth repair, use the Operations Manual — do not duplicate steps here.
