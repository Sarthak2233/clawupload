---
name: cinema-showrunner
description: Workflow for beat sheet and shot planning modules (services/cinema).
---

# Cinema showrunner workflow

1. Duration budgeter runs before any LLM call.
2. Beat sheet JSON must include premise, scene_count, cast, and outfit locks from CLI.
3. Shot planner consumes budget + beat sheet; transitions are metadata for composer.
4. Add tests without mocking budgeter or continuity logic.