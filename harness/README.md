# ClawUpload Harness Engineering Framework

This harness contains automated checkers, feedback sensors, agent rules, and quality gates to maintain system robustness and architectural separation.

## Directory Isolation

All metadata, validation logs, and configuration state resides within these sections:
- `harness/verify.sh` - Core Gatekeeper checker.
- `harness/sensors/` - Custom Python code/design compliance sensors.
- `harness/logs/` - Execution trails and active histories.
- `harness/state/` - Current milestone completion states.
- `.cursor/` - Automated hooks and guides for AI coders workspace.

## Command Matrix

Run validation checking before completing any coding turns:
```bash
# Verify entire system layers
bash harness/verify.sh

# Run fast design/layering check
bash harness/sensors/run-fast-sensors.sh
```

## Rules & Principles

Core principles are outlined inside `AGENTS.md` and cursor rules in `.cursor/rules/`:
- **Downwards Dependency Rule**: Import flows must go down (`cli` -> `pipelines` -> `services` -> `core`).
- **No Mock Creep**: Maintain separation of external systems and local execution layers when writing tests.
- **Premium Frontend Aesthetics**: Elements must use strict CSS variables (HSL neon shades) and cubic-bezier timings.
