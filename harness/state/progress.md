# Harness Implementation Progress

Live phase status lives in [`phases.json`](phases.json). This checklist tracks harness infrastructure only.

- [x] Create Agent Operational Manual (`AGENTS.md`)
- [x] Configure unified agent rules (`.agents/rules/`) and cinema skills (`.agents/skills/`)
- [x] Build Backend dependency layering filter (`harness/sensors/architecture_fitness.py`)
- [x] Build Visual design CSS variable checker (`harness/sensors/token_fitness.py`)
- [x] Add catalog, canon YAML, episode standards, VCE pairing, and client PWA sensors (`harness/sensors/`)
- [x] Launch auto execution hooks (`.agents/hooks.json` and hooks scripts)
- [x] Deploy strict unified gatekeeper runner (`harness/verify.sh` — Ruff, MyPy, `client` `tsc --noEmit`, 7 sensors, pytest, CLI smoke)
- [x] Document framework lifecycle (`harness/README.md`, `harness/state/AGENT_ROUTING.md`, `harness/state/CONTROL_PLANE_UI.md`, `harness/state/PLAN_INDEX.md`)
