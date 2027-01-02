# How do the 3 video pipelines stay separate and predictable? {#pipelines-overview}

ClawUpload splits cheap daily videos from cinematic storytelling so complexity never leaks across verticals. Shorts and Long run deterministic scripts; Cinema adds agentic LangGraph review.

- Shorts (`9:16`) enforce a 180-second `ffprobe` cap and zero lip-sync.
- Long (`16:9`) disables burned subtitles and pairs with an optional `topic_curator`.
- Cinema (`24p`) keeps `zoom_ratio=0.0` default and caches `scene_XXX.png` and `.mp4`.
- All 3 pipelines emit secret-free JSONL traces to `output/traces/<pipeline>/<run_id>/`.

@answer scope="Shorts (9:16) · Long (16:9) · Cinema (24p) · shared lifecycle"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source shorts_src title="Shorts deterministic pipeline" path=app/pipelines/shorts_pipeline.py lines=1:18
@source long_src title="Long-form 16:9 pipeline" path=app/pipelines/long_video_pipeline.py lines=1:18
@source movie_src title="Movie pipeline entry" path=app/pipelines/movie_pipeline.py lines=1:18
@source trace_src title="Run trace JSONL writer" path=app/services/observability/run_trace.py lines=201:218

## How do Shorts, Long, and Movie differ? {#pipeline-compare}

| Dimension | Shorts (`9:16`) | Long (`16:9`) | Cinema (`24p`) |
| --- | --- | --- | --- |
| LangGraph inside render | None {good:Simple} | None {good:Simple} | Dual graphs {good:Agentic} |
| Lip-sync & last-frame chain | Off | Off | On (MuseTalk / I2V) |
| Burned subtitles | On | Off (`burn_subtitles=False`) | Off default |
| Catalog reuse scope | Publish reuse | Publish reuse | `cinema_only` |

## Shorts Pipeline (9:16 Deterministic) {#shorts-panel}

@diagram workflow id=shorts-wf source=candidates/shorts_pipeline_flow.workflow.json title="Shorts Pipeline Flow (9:16 Deterministic)"

@steps id=shorts-steps
| sh-topic | Select Topic | Reads the next unprocessed line for the active channel; exits cleanly if empty. | shorts-wf | topic |
| sh-compose | Compose 9:16 | Runs local FFmpeg via `composer.create_video()`. | shorts-wf | compose |
| sh-cap | ffprobe Check | Stops upload if duration exceeds `180` seconds. | shorts-wf | cap |
| sh-clean | Mark & Clean | Marks the topic processed in CSV and clears temp files. | shorts-wf | cleanup |

@code id=shorts-code source=shorts_src language=python

## Long-Form Pipeline (16:9 Educational) {#long-panel}

@diagram workflow id=long-wf source=candidates/longform_pipeline_flow.workflow.json title="Long-Form Pipeline Flow (16:9 + Upstream Topic Curator)"

@steps id=long-steps
| lg-curator | Topic Curator | Drafts educational queue items upstream without touching rendering. | long-wf | curator |
| lg-compose | Compose 16:9 | Stitches scenes without burned subtitles or lip-sync. | long-wf | compose |
| lg-title | Auto Title | Builds a discovery-friendly title and description before upload. | long-wf | title |

@code id=long-code source=long_src language=python

## Movie Pipeline (24p Agentic Cinema) {#movie-panel}

@diagram workflow id=movie-wf source=candidates/movie_pipeline_flow.workflow.json title="Movie Pipeline & Director Re-Edit Architecture"

@steps id=movie-steps
| mv-crew | Crew Graph | Runs the 6-node `CinemaCrewGraph` before any GPU spend. | movie-wf | crew |
| mv-gate | Gate A Approval | Pauses at `interrupt()` until you approve script, cast, and budget. | movie-wf | gate_a |
| mv-asm | Compose Movie | Caches every `scene_XXX.png` and `.mp4` for selective re-edits. | movie-wf | assemble |
| mv-patch | CPU FFmpeg Fix | Writes `$0` edits to `scene_XXX_patched.mp4` without overwriting originals. | movie-wf | patch |

@code id=movie-code source=movie_src language=python

## Shared execution lifecycle & tracing {#life-panel}

@diagram lifecycle id=life-lc source=candidates/pipeline_execution_lifecycle.lifecycle.json title="Pipeline Execution, Tracing & Cleanup Lifecycle"

@code id=trace-code source=trace_src language=python

## Checklist before running a pipeline {#pipe-checks}

- [ ] Verify the target channel is selected before running Shorts or Long.
- [ ] Confirm Shorts stay under `180` seconds (`ffprobe`).
- [ ] Keep Cinema `zoom_ratio=0.0` unless the director lens asks for motion.
- [ ] Inspect `output/traces/<pipeline>/<run_id>/events.jsonl` after any pause or failure.
