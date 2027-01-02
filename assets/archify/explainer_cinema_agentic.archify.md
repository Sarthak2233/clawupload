# How does Cinema use LangGraph without runaway spend? {#cinema-agentic-overview}

Cinema runs strictly inside two checkpointed LangGraph graphs persisted in `output/cinema_graph.db`. Both pause at human `interrupt()` gates before spending GPU dollars.

- `CinemaCrewGraph` (`thread_id=run_id`) has 6 nodes and pauses at Gate A (`Story`).
- `CinemaReviewLoop` (`thread_id=f"{run_id}:review"`) has 7 nodes and caps passes at `2`.
- Casting Room chat stays read-only via `Propose -> Confirm -> Lock`.
- Story mode (`standalone`, `limited_series`, `episodic`) locks sequel boundaries.

@answer scope="CinemaCrewGraph · CinemaReviewLoop · Casting Room · Sequel Memory"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source crew_src title="CinemaCrewGraph checkpointer" path=app/services/production_harness/crew_graph.py lines=1:18
@source rev_src title="CinemaReviewLoop checkpointer" path=app/services/production_harness/review_loop.py lines=1:18
@source cast_src title="CastingDirector proposals" path=app/services/cinema/casting_director.py lines=1:18
@source seq_src title="Sequel memory helpers" path=app/services/cinema/sequel_memory.py lines=1:18

## Dual-thread LangGraph execution & interrupt gates {#lg-panel}

@diagram workflow id=lg-wf source=candidates/langgraph_workflow_tracker.workflow.json title="LangGraph Dual-Thread Execution & Human Interrupt Map"

@steps id=lg-steps
| lg-write | screenwriter | Drafts the screenplay using `story_mode`, `episode_log.yaml`, and pinned mandates. | lg-wf | screenwriter |
| lg-cast | cast_reconcile | Protects `authority="creator"` cast; soft-retires unused `ai_auto` characters. | lg-wf | cast_reconcile |
| lg-gate-a | human_story_approval | Pauses Gate A in `output/cinema_graph.db` before any render call. | lg-wf | human_story_approval |
| lg-rep | human_repair_approval | Pauses Repair Gate (`auto_reedit_gpu=False` default) before GPU re-renders. | lg-wf | human_repair_approval |

@code id=crew-code source=crew_src language=python

## Casting Room (`M10`): Propose -> Confirm -> Lock {#cast-panel}

@diagram workflow id=cast-wf source=candidates/casting_room_and_plot_mandates.workflow.json title="Casting Room (M10): Propose, Confirm, Lock & Plot Mandates"

@steps id=cast-steps
| ct-chat | Casting Chat | Read-only conversation; chatting alone never edits canon files. | cast-wf | chat |
| ct-review | Confirm Card | You approve or reject each character or plot-mandate proposal card. | cast-wf | review |
| ct-lock | Lock Proposal | Writes confirmed canon with `authority="creator"` protection. | cast-wf | lock |

@code id=cast-code source=cast_src language=python

## Director Critic & `$0` Surgical Re-Edit Loop {#critic-panel}

@diagram workflow id=critic-wf source=candidates/director_critic_and_reedit_loop.workflow.json title="Director Critic & Surgical Re-Edit Loop (CinemaReviewLoop)"

| Edit tier | Tool | Original shot safety | Cost |
| --- | --- | --- | --- |
| CPU patch | `ffmpeg_patcher.py` | Writes `scene_XXX_patched.mp4` | `$0` {good:Free} |
| Dirty-shot re-render | `movie_assembler.py` | Reuses all clean cached shots | Per-shot GPU {caution:Gated} |

@code id=rev-code source=rev_src language=python

## Story mode, sequel memory & Release Gate {#sequel-panel}

@diagram workflow id=seq-wf source=candidates/sequel_memory_and_release_gate.workflow.json title="Cinema Story Format, Sequel Memory & Release Gate"

@code id=seq-code source=seq_src language=python

## Cinema safety checklist {#cinema-checks}

- [ ] Confirm Gate A approval before generating images or video.
- [ ] Confirm `auto_reedit_gpu` stays `False` and `max_review_passes` stays `2`.
- [ ] Verify creator-locked characters carry `authority="creator"`.
- [ ] Use `POST /v1/cinema/universes/{id}/extend` before adding a part past `planned_parts`.
