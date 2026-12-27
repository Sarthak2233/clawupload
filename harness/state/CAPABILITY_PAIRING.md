# Capability pairing (OpenRouter vs local ComfyUI)

Rules for `CapabilityResolver` and operator UI warnings. See [`product_invariants.visual_continuity`](phases.json).

## Modes

| Mode | Backend | When |
|------|---------|------|
| `off` | placeholder | Dev / planning only |
| `lite` | OpenRouter (+ optional refs in prompt) | Default VPS path |
| `full` | ComfyUI (`COMFYUI_BASE_URL`) | Laptop/GPU workflow host on Tailscale |

## Pairing matrix

| Requested | ComfyUI | OpenRouter + model caps | Result |
|-----------|---------|-------------------------|--------|
| `full` | online | any | effective `full`, backend `comfyui` |
| `full` | offline | — | block render unless `CLAWUPLOAD_CONTINUITY_ALLOW_DOWNGRADE=1` → lite + warning |
| `lite` | any | image + i2v supported | effective `lite`, backend `openrouter` |
| `lite` | any | weak / missing key | lite + warnings; prompt + catalog reuse only |
| `off` | any | any | placeholder visuals |

## Env keys

- `CLAWUPLOAD_CONTINUITY_MODE` — off | lite | full
- `CLAWUPLOAD_CINEMA_VISUAL_BACKEND` — router override
- `COMFYUI_BASE_URL` — full mode
- `COMFYUI_WORKFLOW_STILL_JSON` — exported ComfyUI API workflow for still queue
- `CLAWUPLOAD_CONTINUITY_ALLOW_DOWNGRADE` — default false
- `OPENROUTER_API_KEY` — lite path

Model feature flags: [`app/configs/model_capabilities.yaml`](../../app/configs/model_capabilities.yaml).

## UI

Client **Infra** screen and `GET /v1/studio/capabilities` expose `pairings[]` and `warnings[]` for desktop and phone PWA.