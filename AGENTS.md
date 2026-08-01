# ClawUpload Agent Operational Manual (AGENTS.md)

Welcome, Agent. This manual governs all operations, contributions, and validations performed by AI agents in the ClawUpload codebase. Always adhere strictly to these principles to maintain system robustness, architectural boundary separation, and visual excellence under a zero-touch policy.

---

## 1. Zero-Touch Policy
* **Core Rule**: You are prohibited from editing any existing content generator, video assembler, renderer, CLI wrapper, or orchestration file inside `app/` or `scripts/`, unless explicitly requested.
* **Harness Isolation**: All verification scripts, compliance sensors, execution states, and audit trails must reside exclusively inside the `harness/` and `.cursor/` directories.

---

## 2. Command Matrix & System Lifecycle
ClawUpload is controlled via the `run.sh` entry point, which wraps docker execution.

| Command | Action / Context |
| :--- | :--- |
| `./run.sh status` | Runs the cli dashboard to show scheduler, redis, and video statistics. |
| `./run.sh list playlists` | Displays target YouTube playlists. |
| `./run.sh list channels` | Lists available Shorts pipeline channels. |
| `./run.sh list niches` | Lists available Long-form pipeline niches. |
| `./run.sh run --pipeline [shorts/long]` | Executes a pipeline generation pass. |
| `./run.sh bash` | Spawns an interactive shell inside the ClawUpload container. |
| `bash harness/verify.sh` | Runs the Three-Layer verification gates. |

---

## 3. Backend Definition of Done (DoD)
All backend changes (new logic, integrations, or helpers) must satisfy:
1. **TDD Mandate**: Write your unit (or integration) tests *before* implementing any new python features.
2. **Layering Architecture Invariants**:
   - Dependencies must always flow downwards: `cli` -> `pipelines` -> `services` -> `core` / `utils`.
   - Direct imports from lower layers back into higher layers (e.g. `services` importing `pipelines`) or circular dependency chains (e.g., `services.audio` -> `services.video` -> `services.audio`) are strictly forbidden.
3. **API Boundaries**: Avoid "mock creep". When writing tests, mock third-party external integrations (such as OpenRouter, YouTube API, XTTS servers) using explicit, strict mock definitions. Do not mock internal business logic layers or state machines.

---

## 4. Frontend & Visual Definition of Done (DoD)
When developing or editing interactive visual assets (such as `docs/architecture_viewer.html` or other telemetry dashboards):
1. **Design System and CSS Tokens**:
   - All styling parameters (colors, transitions, borders, spacing) must use CSS variable tokens defined in the design system. Never use raw hex codes (e.g., `#38bdf8`) or direct layout magic numbers.
   - Core Palette: Sleek Dark / Math aesthetic. Pure blacks, ultra-deep blues, neon cyan accents, hot pink indicators, and glassmorphic panels.
2. **Layout & Grid Density**: Utilize a strict 4px vertical grid system. Keep densities aligned using padding/margin tokens.
3. **Motion Design & Physics**:
   - Limit animation levels. Animations should serve to focus user attention, not distract.
   - Easing functions must use custom cubic-bezier spring profiles instead of linear or default curves.
4. **State Machine Transitions**:
   - Interactive components must implement the standard 8-state machine (Idle, Hover, Focus, Pressed, Loading, Success, Failure, Disabled) with corresponding visual transitions.
5. **A11y (Accessibility)**: Ensure keyboard navigability (using `tabindex`), clear focus rings, and proper ARIA role labeling.

---

## 5. Pre-Commit Verification Gate
Before completing any coding task:
1. Execute `bash harness/verify.sh`.
2. Inspect the fitness sensor scores reported. Any architectural layering or CSS design token compliance failure will halt the gate. Resolve the failures before wrapping up your turn.
