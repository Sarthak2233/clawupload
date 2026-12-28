# First test / smoke checklist

Full operator documentation (all control planes, commands, recipes, troubleshooting) lives in one place:

* **[docs/OPERATIONS_MANUAL.md](docs/OPERATIONS_MANUAL.md)** — especially **§2 First-time setup** and **§11 Recipes**.
* **[docs/multi_channel_operations_guide.md](docs/multi_channel_operations_guide.md)** — **Multi-Channel OAuth, per-channel folders & topic-file Shorts Guide**.

## Get secrets first (pick one)

- **CLI (local browser):**
  ```bash
  ./venv/bin/python scripts/youtube_oauth_setup.py -c TOPICSDIGEST
  ```
- **Web UI (Tailscale PWA):** Start the Control API (`docker compose up -d control_api` or `PYTHONPATH=app python -m control_api.main`), open `http://<host>:8080/app/`, unlock with `CONTROL_API_BEARER_TOKEN`, and use **More → Setup** (**New channel** or **Keys for `<CHANNEL>`**).

## Minimal first pass (topic file → Shorts)

```bash
./run.sh setup
./run.sh status
# Ensure topics/shorts_TOPICSDIGEST.txt has at least one unused topic
./run.sh run --pipeline shorts --channel TOPICSDIGEST --from-file
```

Single-topic Shorts with custom AI script instructions (skips the topics file queue):

```bash
./run.sh run --pipeline shorts \
  --channel TOPICSDIGEST \
  --topic "What if the smartest species on Earth isn't human and never went extinct?" \
  --prompt-override "$(cat ./script.txt)" \
  --num-images 4 --num-videos 2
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
