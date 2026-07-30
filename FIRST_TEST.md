# First test / smoke checklist

Full operator documentation (all control planes, commands, recipes, troubleshooting) lives in one place:

**[docs/OPERATIONS_MANUAL.md](docs/OPERATIONS_MANUAL.md)** — especially **§2 First-time setup** and **§11 Recipes**.

Minimal first pass:

```bash
./run.sh setup
./run.sh status
./run.sh rss refresh
./run.sh run --pipeline shorts --domain general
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
