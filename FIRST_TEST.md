# First test / smoke checklist

Full operator documentation (all control planes, commands, recipes, troubleshooting) lives in one place:

* **[docs/OPERATIONS_MANUAL.md](docs/OPERATIONS_MANUAL.md)** — especially **§2 First-time setup** and **§11 Recipes**.
* **[docs/multi_channel_operations_guide.md](docs/multi_channel_operations_guide.md)** — **Multi-Channel OAuth & topic-file Shorts Guide**.

Minimal first pass (topic file → Shorts):

```Get secrets first./venv/bin/python scripts/youtube_oauth_setup.py -c TOPICSDIGEST```

```bash
./run.sh setup
./run.sh status
# Ensure topics/shorts_TECH.txt has at least one unused topic
./run.sh run --pipeline shorts --channel TOPICSDIGEST --from-file
```

Single-topic Shorts (skips the topics file queue):

```bash
./run.sh run --pipeline shorts \
  --channel TOPICSDIGEST \
  --topic "Three Vim Shortcuts That Save 10 Minutes a Day"
```

Long video with explicit scene/image counts (mins: scenes ≥ 8, images ≥ 4, images ≤ scenes):

```bash
# Persist defaults (optional):
./run.sh config set active_configurations.long.num_scenes 12
./run.sh config set active_configurations.long.num_images 8

# Or pass per-run CLI flags (override StudioState):
./run.sh run --pipeline long --niche philosophy \
  --topic "Did Every Religion Begin from the Same Ancient Human Story?" \
  --prompt-override "$(cat ./script.txt)" \
  --num-scenes 10 --num-images 7
```

That run generates **AI stills + AI silent video clips** totaling `num_scenes` (images ≤ scenes; rest = video clips).

For farmer, XTTS, music paths, checkpoint redo, and OAuth repair, use the Operations Manual — do not duplicate steps here.
