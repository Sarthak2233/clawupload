# How are the repository, asset folders, and React PWA structured? {#files-ui-overview}

This final view maps the physical folder layout, the full code module hierarchy, and the frontend architecture spanning the scroll-driven landing page (`/`) and 12-screen Studio PWA (`/app/*`).

- `assets_and_media_routing` maps runtime directories (`output/`, `universes/`, `client/`, `docker/`, `harness/`).
- `codebase_module_dependency_tree` maps all 16 `app/services/*` packages, `cli`, `control_api`, `scheduler`, `pipelines`, and `.agents/`.
- Design tokens live in `client/src/styles/tokens.css` (espresso charcoal, parchment ink, vermilion signal).
- `harness/sensors/token_fitness.py` blocks raw colors across both `client/src/**/*.css` and `docs/*.html`.

@answer scope="Directory layout · full module tree · Landing Page & 12-screen PWA"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source app_src title="PWA router entry" path=client/src/App.tsx lines=1:18
@source tok_src title="ClawUpload brand tokens" path=client/src/styles/tokens.css lines=1:18
@source chctx_src title="ChannelProvider state" path=client/src/state/channel.tsx lines=1:18

## Asset, universe & output routing tree {#asset-tree-panel}

@diagram tree id=asset-tree source=candidates/assets_and_media_routing.tree.json title="ClawUpload Directory, Asset & Output Layout"

## Complete repository module tree {#repo-tree-panel}

@diagram tree id=repo-tree source=candidates/codebase_module_dependency_tree.tree.json title="Complete Repository Module Hierarchy"

## Landing Page (`/`) & 12-Screen Studio PWA (`/app/*`) {#pwa-panel}

@diagram architecture id=pwa-arch source=candidates/frontend_pwa_and_landing_architecture.architecture.json title="Frontend Architecture: Landing Page & 12-Screen Studio PWA"

@steps id=pwa-steps
| pw-land | Landing Page (/) | Public animated landing page using espresso/parchment/vermilion tokens. | pwa-arch | landing |
| pw-shell | AppShell (`/app/*`) | Hosts sidebar, mobile bottom nav, channel switcher, and GPU cost pill. | pwa-arch | shell |
| pw-ctx | ChannelProvider | Reloads every screen's data when you switch the active channel. | pwa-arch | channel_ctx |
| pw-tok | Design Tokens CSS | Enforced by `token_fitness.py` with zero external CDN or font fetches. | pwa-arch | tokens |

@code id=app-code source=app_src language=tsx

@code id=tok-code source=tok_src language=css

@code id=chctx-code source=chctx_src language=tsx

## Frontend & docs safety checklist {#fe-checks}

- [ ] Reference CSS variables from `tokens.css` only (zero raw hex/rgb outside `--token:`).
- [ ] Run `npm --prefix client run build` whenever `client/` changes.
- [ ] Run `python3 harness/sensors/token_fitness.py` whenever `client/` or `docs/*.html` changes.
- [ ] Keep generated Archify HTML bundles flat inside `assets/archify/`.
