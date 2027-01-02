# How does ClawUpload isolate each YouTube channel and automate Shorts? {#ch-farmer-overview}

Every YouTube channel operates as its own isolated studio inside `output/channels/<CH>/`. Credentials, playlists, topic queues, universes, runs, and scheduled Shorts never leak across channels.

- Secret files (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, `runpod_r2.json`) are written mode `0600`.
- `GET` endpoints return redacted presence booleans only, never secret values.
- `build_channel_process_env()` isolates every pipeline subprocess.
- The Shorts Farmer runs via `APScheduler`, `Redis`, and `Celery` without blocking HTTP requests.

@answer scope="per-channel output/channels (0600) · Owner guard (403) · APScheduler + Redis + Celery"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source cred_src title="0600 secret writer" path=app/services/storage/channel_credentials.py lines=231:248
@source sched_src title="StudioScheduler loop" path=app/scheduler/scheduler.py lines=1:18
@source task_src title="Celery Shorts task" path=app/services/queue/tasks.py lines=20:38

## Strict channel-scoped workspace isolation & secrets {#ch-panel}

@diagram architecture id=ch-arch source=candidates/channel_isolation_and_secrets.architecture.json title="Channel-Scoped Workspace Isolation & Secrets"

| Asset | Scoped Path | Access Guard |
| --- | --- | --- |
| Credentials & OAuth | `output/channels/<CH>/` | Mode `0600`; redacted `GET` {good:Isolated} |
| Playlists | `output/channels/<CH>/playlists.yaml` | `CLAWUPLOAD_CHANNEL_SCOPE` |
| Universes & episodes | Owned channel field | HTTP `403` cross-channel block {good:Guarded} |
| Legacy unscoped data | Claimed explicitly | `./run.sh channels claim` |

@code id=cred-code source=cred_src language=python

## Autonomous Shorts Farmer (`APScheduler` + `Redis` + `Celery`) {#farmer-panel}

@diagram architecture id=farm-arch source=candidates/scheduler_and_farmer_architecture.architecture.json title="Autonomous Shorts Farmer (Scheduler, Redis & Celery)"

@steps id=farm-steps
| fm-ui | Farmer Timer UI | Toggle the farmer timer and schedule caps inside Health & Farmer. | farm-arch | ui |
| fm-sched | StudioScheduler | Evaluates posting windows and enqueues tasks on a tick. | farm-arch | sched |
| fm-worker | Celery Worker | Runs `run_shorts_pipeline_task` isolated to one channel. | farm-arch | worker |
| fm-yt | YouTube Data v3 | Uploads the finished 9:16 Short using that channel's token. | farm-arch | yt |

@code id=sched-code source=sched_src language=python

@code id=task-code source=task_src language=python

## Channel & farmer checklist {#ch-checks}

- [ ] Verify every secret file in `output/channels/<CH>/` has mode `0600`.
- [ ] Verify cross-channel universe edits return HTTP `403`.
- [ ] Confirm `build_channel_process_env()` runs before spawning pipeline workers.
- [ ] Check the scheduler heartbeat file when diagnosing paused farmer runs.
