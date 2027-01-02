---
name: BYOK Omni Settings
overview: Amend `harness/state/phases.json` so Omni Settings is the VPS source of truth for mandatory secrets, stored as append-only named profiles in gitignored `operator_secrets.json` (no in-place overwrite; multiple key sets), with local `.env` only as local-dev fallback—roadmap update only this pass.
todos:
  - id: amend-phases-byok
    content: Amend harness/state/phases.json for BYOK Omni Settings (append-only multi-profile secrets store, secrets microcontroller, P4/P5/P6)
    status: pending
  - id: ops-gitignore-byok
    content: Update ops manual roadmap blurb; ensure output/operator_secrets.json gitignored
    status: pending
  - id: validate-byok-phases
    content: Validate phases.json invariants; run harness/verify.sh
    status: pending
isProject: false
---

# BYOK Omni Settings in phases roadmap

## Intent change (locked)

You will **not** keep account secrets as the VPS `.env` source of truth. Instead:

- **Omni Settings (control plane / phone frontend)** is mandatory: you paste required keys yourself (bring your own key).
- **VPS production** reads secrets from that control-plane store.
- **Local `.env`** remains for **local dev only** when no active Omni profile is selected / store empty.

```mermaid
flowchart TD
  phone[Phone_OmniSettings]
  api[Control_API]
  secrets[operator_secrets_append_only]
  env[dotenv_local_dev_only]
  workers[Pipelines_Workers]
  phone -->|POST_new_profile| api --> secrets
  phone -->|select_active_profile| api --> secrets
  secrets -->|active_profile| workers
  env -->|fallback_if_no_active| workers
```

## Storage default (concrete)

Persist in gitignored [`output/operator_secrets.json`](output/operator_secrets.json).

### Append-only + multiple sets (locked)

**Yes — non-overwritable profiles, multiple sets of the same secret kinds.**

- Store is a **catalog of named profiles**, not a single mutable key bag.
- **Add only:** `POST` creates a new profile with a new `profile_id` (and label). Existing profile payloads are **immutable** — no PATCH that replaces `OPENROUTER_API_KEY` / YouTube JSON in place.
- **Multiple sets:** many profiles can each hold the same mandatory fields (e.g. `personal`, `client_a`, `backup`).
- **Activate:** choose `active_profile_id` (this pointer *may* change without rewriting profile bodies).
- **Retire:** soft-delete / `retired: true` (or remove from active list) without rewriting secret bytes of other profiles; retired profiles stay on disk for audit unless an explicit destructive admin action is added later (out of scope for v1 API beyond soft-retire).
- **No overwrite:** API rejects update-in-place of an existing profile’s secret fields.

Illustrative shape (for phases JSON / later implementers — not created this pass):

```json
{
  "active_profile_id": "prof_02",
  "profiles": [
    {
      "id": "prof_01",
      "label": "main",
      "created_at": "...",
      "retired": false,
      "OPENROUTER_API_KEY": "...",
      "YOUTUBE_ACCESS_TOKEN_JSON": "{...}"
    },
    {
      "id": "prof_02",
      "label": "alt",
      "created_at": "...",
      "retired": false,
      "OPENROUTER_API_KEY": "...",
      "YOUTUBE_ACCESS_TOKEN_JSON": "{...}"
    }
  ]
}
```

**Precedence (when later implemented):** active Omni profile → else process env / `.env`.

**API hygiene (later phases):**

- GET list: redacted presence per profile (`openrouter_api_key_set`, label, id, active flag) — **never** raw secrets
- POST: create new profile (append)
- POST/PUT `active_profile_id`: switch active set
- Soft-retire endpoint; no in-place secret overwrite
- Never log plaintext keys

**Mandatory fields per profile:**

- `OPENROUTER_API_KEY`
- `YOUTUBE_ACCESS_TOKEN_JSON`

Infrastructure URLs stay in StudioState / compose — not account secrets.

## Deliverable (this plan only)

Amend [`harness/state/phases.json`](harness/state/phases.json) (+ ops manual one-liner if needed). Do **not** implement secrets loader, API, or frontend yet.

## Concrete edits to `harness/state/phases.json`

### 1. Intent / access / non-goals

- Extend `intent.summary` / constraints: BYOK Omni Settings is VPS source of truth; `.env` local-dev fallback only; **append-only multi-profile secrets**.
- Add `access.secrets`:
  - `source_of_truth`: `control_plane_omni_settings`
  - `store`: `output/operator_secrets.json`
  - `model`: `append_only_profiles`
  - `overwrite_policy`: `forbid_in_place_secret_mutation`
  - `local_fallback`: `.env`
  - `mandatory_keys`: `["OPENROUTER_API_KEY", "YOUTUBE_ACCESS_TOKEN_JSON"]`
  - `get_policy`: `redacted_presence_only`
  - `activation`: `active_profile_id`
- Remove “secrets stay in `.env` only” / “no injecting OpenRouter or YouTube via API” from non-goals / P4 out_of_scope.
- Add non-goals: never commit `operator_secrets.json`; never return raw secrets on GET; never overwrite an existing profile’s secret fields.

### 2. Microcontrollers

- Add dedicated `secrets` microcontroller:
  - List profiles (redacted); append new profile; select active; soft-retire; block produce when no active profile with mandatory keys (VPS path).
- Expand `config` to note Omni non-secret knobs remain separate from `secrets`.
- Add `secrets_allowlist` for the two mandatory keys (per profile).
- Keep `config_allowlist` for StudioState knobs.

### 3. Phase amendments

- **P4:** `GET /v1/secrets/profiles`, `POST /v1/secrets/profiles` (append), `PUT /v1/secrets/active`, soft-retire; reject in-place secret updates; active profile preferred over `.env`; readiness reports missing/no-active profile.
- **P5:** Omni Settings — add profile (paste keys), list profiles, activate, retire; cannot start runs without active complete profile on VPS.
- **P6:** Document BYOK multi-profile append-only store; backup note; gitignore checklist.
- **P2:** bare health without secrets OK; full readiness deferred to P4.

### 4. Invariants

- Bump `version` (e.g. `1.2.0`) and `updated`.
- Every microcontroller id referenced by ≥1 phase (including `secrets`).
- Valid JSON; file only under `harness/state/`.

## Explicitly out of scope this pass

- Implementing secret loaders in `app/`
- Encrypting secrets at rest
- Hard-delete / shred of retired profiles
- Changing OpenRouter/YouTube readers today (follow-on when P4 is implemented)

## Execution after approval

1. Edit [`harness/state/phases.json`](harness/state/phases.json) as above.
2. Update [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md) roadmap blurb (BYOK append-only multi-profile).
3. Ensure `output/operator_secrets.json` is gitignored.
4. Validate JSON + microcontroller coverage; run `bash harness/verify.sh`.
