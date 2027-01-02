---
name: VCE Unified Client Lock
overview: "Extend VCE governance with a locked decision: one Vite+React+TypeScript PWA in client/ for desktop and mobile over Tailscale Control API, plus phases P5/M4 recalibration and cinema microcontrollers."
todos:
  - id: phases-ui-lock
    content: "phases.json: P5 vite_react_pwa, M4 client Cinema routes, new microcontrollers, control_plane_ui invariant"
    status: completed
  - id: gov-docs-client
    content: "PRODUCT_LENS, PLAN_INDEX, OPERATIONS_MANUAL, PRODUCTION_HARNESS: unified PWA client"
    status: completed
  - id: gov-phases-18-vce
    content: VCE v1.8 visual_continuity + M7 from companion VCE governance plan
    status: completed
  - id: client-scaffold
    content: "client/ Vite+React+TS: api layer, tokens, AppShell, Connection+Status"
    status: completed
  - id: api-p2-p4
    content: P2-P4 Control API for client (status, topics, async runs)
    status: completed
  - id: api-capabilities-ui
    content: GET /v1/studio/capabilities + client Infra screen
    status: completed
  - id: m6-approvals-backend-ui
    content: M6 approvals API + client cinema_approvals screen
    status: completed
  - id: client-serve
    content: Serve client/dist; deprecate universe HTML stub pointer
    status: completed
  - id: sensor-client-fitness
    content: Optional client_fitness sensor for control_plane_ui
    status: completed
isProject: false
---

# VCE governance + unified desktop/mobile client (locked)

This plan **supersedes UI ambiguity** in [VCE Governance Recalibration](file:///home/sarakb/.cursor/plans/vce_governance_recalibration_854ce800.plan.md) and P5 in [phases.json](harness/state/phases.json) (“SwiftUI **or** mobile web”). **Backend VCE scope** from the companion plan is unchanged; this document **locks the client** and **phases wording**.

---

## Locked decision

| Item | Choice |
|------|--------|
| Platforms | Desktop browser + phone browser (same Tailnet); optional PWA on iPhone |
| Codebase | Single app: **`client/`** — **Vite + React + TypeScript** |
| Excluded | SwiftUI-only phone app; separate desktop Electron app (optional later wrapper only) |
| Backend | [Control API](app/control_api/main.py) only; no UI in Python pipelines |
| Auth | Bearer + base URL (MagicDNS); never commit tokens |
| Design | [AGENTS.md](AGENTS.md) tokens + dashboard/interaction/motion skills; responsive breakpoints |

```mermaid
flowchart TB
  subgraph devices [Devices]
    Phone[Phone PWA]
    Desktop[Desktop browser]
  end
  subgraph clientApp [client Vite React]
    ApiMod[api module]
    Screens[microcontroller screens]
  end
  subgraph vps [VPS Tailscale]
    API[Control API]
    Studio[Pipelines Docker]
  end
  Phone --> ApiMod
  Desktop --> ApiMod
  ApiMod --> API
  API --> Studio
```

---

## Client ↔ harness / API mapping

| API / harness | UI |
|---------------|-----|
| `GET /v1/studio/capabilities` (M7) | **Infra**: pairing warnings |
| `GET /v1/status` (P2) | **Status** |
| Topics CRUD (P3) | **Topic Audit** |
| `POST/GET /v1/runs` (P4) | **Produce** + **Run progress** |
| Movie + approvals (M6) | **Cinema**: brief, approve Story/Picture |
| `continuity_capabilities` | Infra subsection |

**Client waves:** C0 Connection+Status (P2); C1 Topics+Produce (P3–P4); C2 Capabilities (M7); C3 Cinema approvals (M6).

Replace long-term reliance on [control_api_universe_ui.html](docs/control_api_universe_ui.html) stub with `client/`; note redirect in docs.

---

## phases.json recalibration (v1.8+)

**P5 goal/deliverables:** Responsive **PWA** in `client/` (Vite+React+TS); private browser install on phone **and** desktop; microcontroller screens 1:1.

**P5 acceptance:** Same build runs Topic Audit + Shorts produce on phone and desktop; capabilities visible when endpoint exists.

**P5 out_of_scope:** App Store, public HTTPS, SwiftUI.

**M4:** Deliver **client Cinema routes** stub; link ops doc to `client` dev URL.

**New microcontrollers:** `movie_produce`, `universe_registry`, `continuity_capabilities`, `cinema_approvals`.

**product_invariants.control_plane_ui:**

```json
{
  "client_stack": "vite_react_pwa",
  "client_path": "client/",
  "targets": ["desktop_browser", "mobile_browser"],
  "transport": "tailscale",
  "microcontroller_routing": true
}
```

---

## `client/` layout

- `src/api/` typed Control API client
- `src/routes/` react-router: `/`, `/topics`, `/produce`, `/cinema`, `/infra`, `/settings`
- `src/screens/` per microcontroller
- `styles/tokens.css` aligned with [architecture_viewer.html](docs/architecture_viewer.html) palette
- **Layout:** bottom nav `sm`, sidebar `lg` — one codebase

**Serve:** Vite proxy (dev); FastAPI `StaticFiles` or Compose volume for `client/dist` (prod) — document in OPERATIONS_MANUAL.

---

## Combined implementation order

1. VCE governance wave A (phases visual_continuity, CAPABILITY_PAIRING, sensors) — companion plan
2. phases **ui-lock** + docs
3. P2 API + **client-scaffold** (Connection, Status)
4. M6/M7 backend + **api-capabilities** + client Infra
5. P3/P4 + client Topics/Produce/Progress
6. M6 approve API + **Cinema approvals** screen
7. **client-serve** + optional **client_fitness** sensor

---

## Non-goals

- Second frontend repo; rewriting shorts/long pipelines; public Control API exposure

Companion: [vce_governance_recalibration_854ce800.plan.md](file:///home/sarakb/.cursor/plans/vce_governance_recalibration_854ce800.plan.md) for M6/M7 backend detail.