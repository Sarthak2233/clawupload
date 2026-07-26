# First test / smoke checklist

Full operator documentation (all control planes, commands, recipes, troubleshooting) lives in one place:

**[docs/OPERATIONS_MANUAL.md](docs/OPERATIONS_MANUAL.md)** — especially **§2 First-time setup** and **§11 Recipes**.

Minimal first pass:

```bash
./run.sh setup
./run.sh status
./run.sh run --pipeline shorts --domain general
```

Long video with explicit scene/image counts (mins: scenes ≥ 8, images ≥ 4, images ≤ scenes):

```bash
# Persist defaults (optional):
./run.sh config set active_configurations.long.num_scenes 12
./run.sh config set active_configurations.long.num_images 8

# Or pass per-run CLI flags (override StudioState):
./run.sh run --pipeline long --niche philosophy \
  --topic "What If Humans Never Needed Food?" \
  --prompt-override "What If Humans Never Needed Food?" \
  --num-scenes 12 --num-images 8
```

That run generates **8 AI stills** + **4 AI silent video clips** (12 scenes total).

For farmer, XTTS, music paths, checkpoint redo, and OAuth repair, use the Operations Manual — do not duplicate steps here.
