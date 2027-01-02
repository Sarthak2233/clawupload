import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint
from typing import Optional, Any
from pathlib import Path
import os

from core.config import (
    get_all_long_niches,
    get_all_shorts_channels,
    get_playlists_config,
)
from core.state import state
from core.logger import get_logger

logger = get_logger(__name__)
console = Console()
app = typer.Typer(help="ClawUpload Dynamic Control Plane CLI")

# ─────────────────────────────────────────────────────────────────────────────
# LIST COMMAND
# ─────────────────────────────────────────────────────────────────────────────

@app.command()
def list(
    item: str = typer.Argument(..., help="What to list (playlists, channels, niches)")
):
    """List available configurations."""
    if item == "playlists":
        cfg = get_playlists_config()
        table = Table(title="YouTube Playlists")
        table.add_column("Type", style="cyan")
        table.add_column("Name", style="magenta")
        table.add_column("Channel/Niche", style="green")
        table.add_column("Pipeline", style="yellow")

        for p in cfg.get("shorts_playlists", []):
            table.add_row("Shorts", p["name"], p.get("channel", "-"), p["pipeline"])
        for p in cfg.get("long_playlists", []):
            table.add_row("Long", p["name"], p.get("niche", "-"), p["pipeline"])

        console.print(table)

    elif item in ("channels", "domains"):
        channels = get_all_shorts_channels()
        rprint(f"[bold green]Shorts Channels:[/bold green] {', '.join(channels)}")

    elif item == "niches":
        niches = get_all_long_niches()
        rprint(f"[bold magenta]Long-form Niches:[/bold magenta] {', '.join(niches)}")

    else:
        rprint(f"[bold red]Unknown item:[/bold red] {item}. Use 'playlists', 'channels', or 'niches'.")

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG COMMAND
# ─────────────────────────────────────────────────────────────────────────────

config_app = typer.Typer(help="Manage Dynamic Studio State")
app.add_typer(config_app, name="config")

@config_app.command("get")
def config_get(key: Optional[str] = typer.Argument(None, help="State key (dot notation)")):
    """Get a value from the dynamic state."""
    if key:
        val = state.get(key)
        rprint(f"[bold cyan]{key}:[/bold cyan] {val}")
    else:
        rprint(state.all)

@config_app.command("set")
def config_set(key: str, value: str):
    """Set a value in the dynamic state."""
    parsed_val: Any = value
    if value.lower() in ("true", "yes", "1"):
        parsed_val = True
    elif value.lower() in ("false", "no", "0"):
        parsed_val = False
    elif value.isdigit():
        parsed_val = int(value)
    else:
        parsed_val = value

    state.set(key, parsed_val)
    rprint(f"[bold green]Updated[/bold green] {key} to {parsed_val}")

@config_app.command("reset")
def config_reset():
    """Reset state to defaults."""
    if typer.confirm("Are you sure you want to reset the studio state to defaults?"):
        state.reset()
        rprint("[bold yellow]Studio state reset to defaults.[/bold yellow]")

# ─────────────────────────────────────────────────────────────────────────────
# RUN COMMAND
# ─────────────────────────────────────────────────────────────────────────────

@app.command()
def run(
    pipeline: str = typer.Option("shorts", "--pipeline", "-p", help="Pipeline to run (shorts/long/movie)"),
    channel: Optional[str] = typer.Option(None, "--channel", "-c", help="Target channel for upload credentials"),
    niche: Optional[str] = typer.Option(None, "--niche", "-n", help="Long-form niche filter"),
    topic: Optional[str] = typer.Option(None, "--topic", "-t", help="Topic override (single video)"),
    from_file: bool = typer.Option(
        False,
        "--from-file/--no-from-file",
        help="Shorts: pull next topic from topics/shorts_<CHANNEL>.txt",
    ),
    prompt_override: Optional[str] = typer.Option(None, "--prompt-override", help="Additional AI instructions for script writing"),
    music: Optional[bool] = typer.Option(
        None,
        "--music/--no-music",
        help="Include background music (default: on / StudioState)",
    ),
    music_file: Optional[str] = typer.Option(
        None,
        "--music-file",
        help="Background music under assets/music (overrides mood selection)",
    ),
    num_scenes: Optional[int] = typer.Option(
        None,
        "--num-scenes",
        help="Total scenes (Shorts or Long-form)",
    ),
    num_images: Optional[int] = typer.Option(
        None,
        "--num-images",
        help="Number of image scenes to generate (Shorts or Long-form)",
    ),
    num_videos: Optional[int] = typer.Option(
        None,
        "--num-videos",
        help="Number of silent model video clip scenes",
    ),
    universe: Optional[str] = typer.Option(None, "--universe", help="Movie: universe id"),
    series: Optional[str] = typer.Option(None, "--series", help="Movie: optional series arc id"),
    characters: Optional[str] = typer.Option(None, "--characters", help="Movie: comma-separated character ids"),
    outfits: Optional[str] = typer.Option(None, "--outfits", help="Movie: comma-separated char:preset pairs"),
    movie_profile: Optional[str] = typer.Option(None, "--profile", help="Movie: movie_16x9, movie_9x16, or movie_pilot_90s"),
    render_mode: Optional[str] = typer.Option(None, "--render-mode", help="Movie: hybrid or all_video"),
    duration: Optional[int] = typer.Option(None, "--duration", help="Movie: target duration seconds"),
    premise: Optional[str] = typer.Option(None, "--premise", help="Movie: episode premise"),
    plot_prompt: Optional[str] = typer.Option(None, "--plot-prompt", help="Movie: optional creator plot mandate / twist injected into script"),
    brief: Optional[str] = typer.Option(None, "--brief", help="Movie: natural-language creative brief (alternative to --premise)"),
    brief_file: Optional[str] = typer.Option(None, "--brief-file", help="Movie: path to brief text file"),
    review_only: bool = typer.Option(False, "--review-only", help="Movie: stop after beat/shot JSON"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Movie: planning only"),
    resume: bool = typer.Option(False, "--resume", help="Movie: continue render for existing --run-id"),
    movie_run_id: Optional[str] = typer.Option(None, "--run-id", help="Movie: existing run id (resume)"),
    no_catalog: bool = typer.Option(False, "--no-catalog", help="Disable studio catalog for this run"),
    force_regen: bool = typer.Option(False, "--force-regen", help="Skip publish catalog reuse for this run"),
):
    """Trigger a pipeline run."""
    import sys
    from pipelines.long_video_pipeline import LongVideoPipeline
    from pipelines.shorts_pipeline import ShortsPipeline
    from core.config import (
        get_long_pipeline_config,
        get_movie_pipeline_config,
        get_shorts_idea_pipeline_config,
    )
    from utils.audio_options import MusicPathError, resolve_include_music, resolve_music_path
    from utils.long_scene_options import LongSceneCountError, resolve_long_scene_counts
    from services.youtube.auth import get_available_env_channels
    from services.content.topic_store import canonicalize_channel

    # Interactive channel selection if flag omitted
    target_channel = channel or os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL")
    if not target_channel and sys.stdin.isatty():
        available_ch = get_available_env_channels()
        if available_ch:
            rprint("[bold cyan]Discovered YouTube Channels:[/bold cyan]")
            for idx, ch in enumerate(available_ch, 1):
                rprint(f"  [{idx}] {ch}")
            choice = typer.prompt("Select target channel by number or name", default=available_ch[0])
            if choice.isdigit() and 1 <= int(choice) <= len(available_ch):
                target_channel = available_ch[int(choice) - 1]
            else:
                target_channel = choice
    if target_channel:
        target_channel = canonicalize_channel(target_channel)
        os.environ["CLAWUPLOAD_ACTIVE_CHANNEL"] = target_channel
        rprint(f"[bold green]Target YouTube Channel:[/bold green] {target_channel}")

    if sys.stdin.isatty() and pipeline == "shorts" and not topic and not from_file:
        rprint("[bold cyan]Shorts topic source:[/bold cyan]")
        rprint("  [1] Next topic from topics/shorts_<CHANNEL>.txt (--from-file)")
        rprint("  [2] Single topic prompt")
        choice = typer.prompt("Select mode", default="1")
        if choice == "2":
            topic = typer.prompt("Enter topic")
        else:
            from_file = True

    if sys.stdin.isatty():
        if pipeline == "shorts" and (num_images is None or num_videos is None):
            choice_img = typer.prompt("How many images for Shorts?", default="4")
            choice_vid = typer.prompt("How many silent video clips for Shorts?", default="2")
            if choice_img.isdigit():
                num_images = int(choice_img)
            if choice_vid.isdigit():
                num_videos = int(choice_vid)
        elif pipeline == "long" and (num_images is None or num_videos is None):
            choice_img = typer.prompt("How many images to generate for Long video?", default="15")
            choice_vid = typer.prompt("How many silent model video clips to generate for Long video?", default="7")
            if choice_img.isdigit():
                num_images = int(choice_img)
            if choice_vid.isdigit():
                num_videos = int(choice_vid)

    if num_images is not None and num_videos is not None and num_scenes is None:
        num_scenes = int(num_images) + int(num_videos)

    include_music = resolve_include_music(
        cli_music=music,
        env_value=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC"),
        state_value=state.get("audio.include_music"),
    )
    try:
        resolved_music_path = resolve_music_path(
            cli_path=music_file,
            env_path=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC_PATH"),
            state_path=state.get("audio.music_path"),
        )
    except MusicPathError as exc:
        rprint(f"[bold red]Music path error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    p: Any = None
    if pipeline == "movie":
        if resume:
            if not universe or not movie_run_id:
                rprint("[bold red]--resume requires --universe and --run-id[/bold red]")
                raise typer.Exit(code=1)
            cfg = get_movie_pipeline_config(movie_profile or "movie_16x9")
            if duration:
                cfg["duration_budget_sec"] = float(duration)
            from pathlib import Path
            import json as _json

            manifest_path = Path("output") / "movies" / universe / movie_run_id / "manifest.json"
            premise_val = premise or ""
            if manifest_path.is_file():
                manifest = _json.loads(manifest_path.read_text(encoding="utf-8"))
                movie_profile = movie_profile or manifest.get("profile") or "movie_16x9"
                premise_val = premise_val or manifest.get("premise", "") or "resume"
            if not characters or not outfits:
                rprint("[bold red]--resume still requires --characters and --outfits[/bold red]")
                raise typer.Exit(code=1)
            char_list = [c.strip() for c in characters.split(",") if c.strip()]
            outfit_map: dict[str, str] = {}
            for item in (outfits or "").split(","):
                item = item.strip()
                if ":" in item:
                    cid, preset = item.split(":", 1)
                    outfit_map[cid.strip()] = preset.strip()
            from pipelines.movie_pipeline import MoviePipeline

            rprint(f"[bold magenta]Resuming movie run {movie_run_id}…[/bold magenta]")
            MoviePipeline(
                cfg,
                universe_id=universe,
                premise=premise_val or "resume",
                channel=target_channel or "GENERAL",
                characters=char_list,
                outfits=outfit_map,
                series_id=series,
                profile=movie_profile or "movie_16x9",
                run_id=movie_run_id,
            ).run(resume=True)
            return

        from services.production_harness.brief_compiler import CreativeBrief, compile_creative_brief

        brief_text = brief
        if brief_file:
            try:
                with open(brief_file, encoding="utf-8") as bf:
                    brief_text = (brief_text or "") + bf.read()
            except OSError as exc:
                rprint(f"[bold red]Cannot read brief file:[/bold red] {exc}")
                raise typer.Exit(code=1) from exc
        if brief_text and brief_text.strip():
            spec = compile_creative_brief(
                CreativeBrief(text=brief_text.strip(), universe_id=universe, profile=movie_profile)
            )
            premise = premise or spec.premise
            if duration is None:
                duration = int(spec.duration_seconds)
            if not movie_profile:
                movie_profile = spec.profile
            rprint(f"[dim]Brief compiled: profile={movie_profile} duration={duration}s[/dim]")
        missing = []
        if not universe:
            missing.append("--universe")
        if not characters:
            missing.append("--characters")
        if not movie_profile:
            missing.append("--profile (movie_16x9|movie_9x16) or infer via --brief")
        if duration is None:
            missing.append("--duration or infer via --brief")
        if not premise:
            missing.append("--premise or --brief / --brief-file")
        if not target_channel:
            missing.append("--channel")
        if missing:
            rprint(f"[bold red]Movie run requires: {', '.join(missing)}[/bold red]")
            raise typer.Exit(code=1)
        assert universe is not None
        assert characters is not None
        assert duration is not None
        assert premise is not None
        assert target_channel is not None
        char_list = [c.strip() for c in characters.split(",") if c.strip()]
        movie_outfits: dict[str, str] = {}
        for item in (outfits or "").split(","):
            item = item.strip()
            if ":" in item:
                cid, preset = item.split(":", 1)
                movie_outfits[cid.strip()] = preset.strip()
        if len(movie_outfits) < len(char_list):
            rprint("[bold red]Provide --outfits char:preset for each character[/bold red]")
            raise typer.Exit(code=1)
        cfg = get_movie_pipeline_config(movie_profile or "movie_16x9")
        cfg["duration_budget_sec"] = float(duration)
        cfg["profile_id"] = movie_profile or "movie_16x9"
        if render_mode in ("hybrid", "all_video"):
            cfg["render_mode"] = render_mode
        if no_catalog:
            os.environ["CLAWUPLOAD_NO_CATALOG"] = "1"
        if force_regen:
            os.environ["CLAWUPLOAD_FORCE_REGEN"] = "1"
        from pipelines.movie_pipeline import MoviePipeline

        rprint("[bold magenta]Starting Movie pipeline...[/bold magenta]")
        MoviePipeline(
            cfg,
            universe_id=universe,
            premise=premise,
            channel=target_channel,
            characters=char_list,
            outfits=movie_outfits,
            series_id=series,
            review_only=review_only,
            dry_run=dry_run,
            profile=movie_profile or "movie_16x9",
            plot_prompt=plot_prompt,
        ).run()
        return

    if pipeline == "long":
        cfg = get_long_pipeline_config()
        cfg["include_music"] = include_music
        if resolved_music_path:
            cfg["music_path"] = resolved_music_path
        try:
            scenes_n, images_n, clip_ratio = resolve_long_scene_counts(
                cli_scenes=num_scenes,
                cli_images=num_images,
                state_scenes=state.get("active_configurations.long.num_scenes"),
                state_images=state.get("active_configurations.long.num_images"),
            )
        except LongSceneCountError as exc:
            rprint(f"[bold red]Long scene count error:[/bold red] {exc}")
            raise typer.Exit(code=1) from exc
        cfg["num_scenes"] = scenes_n
        cfg["num_images"] = images_n
        cfg["video_clip_ratio"] = clip_ratio
        target_niche = niche or os.getenv("CLAWUPLOAD_NICHE") or state.get("active_configurations.long.default_niche")

        rprint("[bold magenta]Starting Long-form pipeline...[/bold magenta]")
        rprint(f"Niche: {target_niche}")
        rprint(
            f"Scenes: {scenes_n} total | {images_n} images | "
            f"{scenes_n - images_n} video clips"
        )
        rprint(f"Music: {'on' if include_music else 'off'}" + (f" ({resolved_music_path})" if resolved_music_path else ""))
        if topic:
            rprint(f"Topic Override: {topic}")
        if prompt_override:
            rprint(f"Prompt Override: {prompt_override}")

        if topic:
            os.environ["CLAWUPLOAD_TOPIC"] = topic

        p = LongVideoPipeline(config=cfg, target_niche=target_niche, prompt_override=prompt_override)
        p.run()

    else:
        cfg = get_shorts_idea_pipeline_config()
        cfg["include_music"] = include_music
        if resolved_music_path:
            cfg["music_path"] = resolved_music_path
        if num_scenes is not None:
            cfg["num_scenes"] = int(num_scenes)
        if num_images is not None:
            cfg["num_images"] = int(num_images)
        if num_scenes is not None and num_images is not None:
            cfg["video_clip_ratio"] = (int(num_scenes) - int(num_images)) / float(num_scenes)

        target_ch = (
            target_channel
            or state.get("active_configurations.active_channel_id")
            or state.get("active_configurations.shorts.default_channel")
        )
        if not target_ch:
            rprint("[bold red]No active channel configured. Pass --channel or run: studio channels activate <CHANNEL>[/bold red]")
            raise typer.Exit(code=1)
        target_ch = canonicalize_channel(str(target_ch))

        rprint("[bold cyan]Starting Shorts idea pipeline...[/bold cyan]")
        rprint(f"Channel: {target_ch}")
        rprint(f"Source: {'topics file' if from_file or not topic else 'single topic'}")
        rprint(f"Music: {'on' if include_music else 'off'}" + (f" ({resolved_music_path})" if resolved_music_path else ""))
        if topic:
            rprint(f"Topic: {topic}")
        if prompt_override:
            rprint(f"Prompt Override: {prompt_override}")

        p = ShortsPipeline(
            config=cfg,
            target_channel=target_ch,
            prompt_override=prompt_override,
            topic_override=topic,
            from_file=from_file or not topic,
        )
        p.run()

movie_app = typer.Typer(help="Cinema run approvals and resume")
app.add_typer(movie_app, name="movie")


@movie_app.command("resume")
def movie_resume(
    universe_id: str = typer.Option(..., "--universe"),
    run_id: str = typer.Option(..., "--run-id"),
    channel: str = typer.Option("GENERAL", "--channel", "-c"),
    characters: str = typer.Option(..., "--characters"),
    outfits: str = typer.Option(..., "--outfits"),
    profile: str = typer.Option("movie_16x9", "--profile"),
):
    """Continue render after approvals (loads planning artifacts from disk)."""
    from core.config import get_movie_pipeline_config
    from pipelines.movie_pipeline import MoviePipeline

    char_list = [c.strip() for c in characters.split(",") if c.strip()]
    outfit_map: dict[str, str] = {}
    for item in outfits.split(","):
        item = item.strip()
        if ":" in item:
            cid, preset = item.split(":", 1)
            outfit_map[cid.strip()] = preset.strip()
    cfg = get_movie_pipeline_config(profile)
    MoviePipeline(
        cfg,
        universe_id=universe_id,
        premise="resume",
        channel=channel,
        characters=char_list,
        outfits=outfit_map,
        profile=profile,
        run_id=run_id,
    ).run(resume=True)


@movie_app.command("approve")
def movie_approve(
    universe_id: str = typer.Option(..., "--universe"),
    run_id: str = typer.Option(..., "--run-id"),
    stage: str = typer.Option("Story", "--stage"),
    note: str = typer.Option("", "--note"),
    rejected: bool = typer.Option(False, "--reject"),
):
    """Approve or reject a production harness stage for a movie run."""
    from pathlib import Path
    from services.production_harness.approvals import approve_stage

    run_dir = Path("output") / "movies" / universe_id / run_id
    if not run_dir.is_dir():
        rprint(f"[red]Run not found:[/red] {run_dir}")
        raise typer.Exit(code=1)
    data = approve_stage(str(run_dir), stage, note=note, rejected=rejected)
    rprint(f"[green]Updated approvals for stage {stage}[/green]")
    rprint(data.get(stage))


@movie_app.command("estimate")
def movie_estimate(
    duration: float = typer.Option(90.0, "--duration", help="Target duration seconds"),
    scenes: int = typer.Option(8, "--scenes", help="Estimated scene count"),
    render_mode: str = typer.Option("all_video", "--render-mode", help="hybrid or all_video"),
    resolution: str = typer.Option("720p", "--resolution", help="480p or 720p"),
    talking_ratio: float = typer.Option(0.35, "--talking-ratio", help="Fraction of talking close-up/medium shots"),
):
    """Estimate movie cost against max_movie_cost_usd before rendering."""
    from services.cinema.cost_estimator import estimate_movie_cost
    from services.compute_hub.client import ComputeHubClient, should_route_to_hub
    from services.video.openrouter_video_generator import resolve_video_model

    hb = ComputeHubClient().read_heartbeat()
    hub_lipsync = (
        should_route_to_hub("musetalk_lipsync")
        and hb.online
        and (not hb.capabilities or "musetalk_lipsync" in hb.capabilities)
        and hb.profile != "free_tpu_v5e1"
    )
    est = estimate_movie_cost(
        duration_sec=duration,
        scene_count=scenes,
        render_mode=render_mode,
        resolution=resolution,
        talking_shot_ratio=talking_ratio,
        hub_online_lipsync=hub_lipsync,
        video_model=resolve_video_model(),
    )
    status_txt = "[green]WITHIN CAP[/green]" if est.within_cap else "[red]OVER CAP[/red]"
    rprint(f"Estimate: {status_txt} (cap=${est.max_movie_cost_usd:.2f}, fee={est.deposit_fee_pct}%)")
    rprint(
        f"  Model: {est.recommended_model} ({est.resolution}, {est.render_mode}) · "
        f"Lip-sync failover: {'MuseTalk ($0)' if est.hub_online_lipsync else est.lipsync_failover_model}"
    )
    rprint(
        f"  Stills=${est.stills_usd:.2f} Video=${est.video_usd:.2f} "
        f"LipSync=${est.lipsync_failover_usd:.2f} · 1x=${est.estimated_usd_1x:.2f} "
        f"· {est.retake_multiplier}x=${est.estimated_usd_with_retakes:.2f}"
    )


runs_app = typer.Typer(help="Inspect structured end-to-end run traces (Shorts, Long, Movie)")
app.add_typer(runs_app, name="runs")


@runs_app.command("list")
def runs_list(limit: int = typer.Option(20, "--limit", help="Maximum traces to display")):
    """List recent traced pipeline runs across Shorts, Long, and Movie."""
    from services.observability.run_trace import list_run_traces

    rows = list_run_traces(limit=limit)
    if not rows:
        rprint("[yellow]No run traces found yet.[/yellow]")
        return
    table = Table(title="Traced Pipeline Runs")
    table.add_column("Run ID", style="cyan")
    table.add_column("Pipeline", style="magenta")
    table.add_column("Channel", style="green")
    table.add_column("Status")
    table.add_column("Events")
    table.add_column("Est USD")
    for row in rows:
        summ = row.get("summary") or {}
        table.add_row(
            str(row.get("run_id") or ""),
            str(row.get("pipeline") or ""),
            str(row.get("channel") or "-"),
            str(row.get("status") or ""),
            str(summ.get("event_count") or 0),
            f"${float(summ.get('total_estimated_usd') or 0.0):.3f}",
        )
    console.print(table)


@runs_app.command("trace")
def runs_trace(
    run_id: str = typer.Option(..., "--run-id", help="Run ID to inspect"),
    event_type: Optional[str] = typer.Option(None, "--event-type", help="Filter event_type"),
):
    """Print timeline of routing decisions, model I/O, lip-sync, and spend checks."""
    from services.observability.run_trace import load_run_trace

    trace = load_run_trace(run_id, event_type=event_type)
    if trace is None:
        rprint(f"[red]Trace not found for run_id={run_id}[/red]")
        raise typer.Exit(code=1)
    summ = trace.get("summary") or {}
    rprint(
        f"[bold cyan]Run {trace['run_id']}[/bold cyan] ({trace['pipeline']}, "
        f"channel={trace.get('channel') or '-'}, status={trace.get('status')}) — "
        f"events={summ.get('event_count')} hub={summ.get('colab_calls')} "
        f"or={summ.get('openrouter_calls')} cache={summ.get('cache_hits')} "
        f"musetalk={summ.get('musetalk_calls')} gtts={summ.get('gtts_calls')} "
        f"est=${float(summ.get('total_estimated_usd') or 0.0):.4f}"
    )
    for ev in trace.get("events") or []:
        et = ev.get("event_type")
        if et == "route_decision":
            rprint(
                f"  [{ev.get('seq')}] [cyan]ROUTE[/cyan] {ev.get('task_type')} "
                f"-> [green]{ev.get('chosen_backend')}[/green] ({ev.get('reason')})"
            )
        elif et == "model_io":
            rprint(
                f"  [{ev.get('seq')}] [magenta]MODEL[/magenta] {ev.get('provider')}:{ev.get('model')} "
                f"status={ev.get('status')} latency={ev.get('latency_ms')}ms "
                f"usd={ev.get('estimated_usd')}"
            )
        elif et == "spend_gate":
            rprint(
                f"  [{ev.get('seq')}] [yellow]SPEND[/yellow] shot={ev.get('shot_index')} "
                f"{ev.get('decision')} est=${ev.get('estimated_usd')} "
                f"spent=${ev.get('spent_so_far_usd')}/${ev.get('cap_usd')}"
            )
        elif et == "lipsync":
            rprint(
                f"  [{ev.get('seq')}] [green]LIPSYNC[/green] shot={ev.get('shot_index')} "
                f"{ev.get('lipsync_provider')} status={ev.get('status')} "
                f"timbre_warn={ev.get('voice_timbre_warning')}"
            )
        else:
            rprint(f"  [{ev.get('seq')}] {et} {ev.get('status') or ''}")


# ─────────────────────────────────────────────────────────────────────────────
# PRODUCE (one-instruction cinema)
# ─────────────────────────────────────────────────────────────────────────────


@app.command("produce")
def produce(
    brief: str = typer.Option(..., "--brief", help="Natural-language creative brief"),
    universe: str = typer.Option(..., "--universe"),
    characters: str = typer.Option(..., "--characters", help="Comma-separated character ids"),
    outfits: str = typer.Option(..., "--outfits", help="Comma-separated char:preset pairs"),
    channel: Optional[str] = typer.Option(None, "--channel", "-c"),
    series: Optional[str] = typer.Option(None, "--series"),
    profile: Optional[str] = typer.Option(None, "--profile"),
    duration: Optional[int] = typer.Option(None, "--duration"),
    review_only: bool = typer.Option(False, "--review-only"),
):
    """Run movie pipeline from a single natural-language brief."""
    run(
        pipeline="movie",
        channel=channel,
        universe=universe,
        series=series,
        characters=characters,
        outfits=outfits,
        movie_profile=profile,
        duration=duration,
        premise=None,
        brief=brief,
        brief_file=None,
        review_only=review_only,
        dry_run=False,
        no_catalog=False,
        force_regen=False,
        niche=None,
        topic=None,
        from_file=False,
        prompt_override=None,
        music=None,
        music_file=None,
        num_scenes=None,
        num_images=None,
        num_videos=None,
    )


# ─────────────────────────────────────────────────────────────────────────────
# STUDIO CATALOG
# ─────────────────────────────────────────────────────────────────────────────

universe_app = typer.Typer(help="Universe and series management")
app.add_typer(universe_app, name="universe")


@universe_app.command("list")
def universe_list():
    from services.universe.registry import UniverseRegistry

    ids = UniverseRegistry().list_universes()
    for uid in ids:
        rprint(f"  {uid}")


@universe_app.command("show")
def universe_show(universe_id: str = typer.Argument(...)):
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    bible = reg.load_bible(universe_id)
    rprint(f"[cyan]{bible.id}[/cyan] — {bible.display_name} ({bible.default_aspect_ratio})")


@universe_app.command("init")
def universe_init(
    universe_id: str = typer.Argument(...),
    display_name: Optional[str] = typer.Option(None, "--display-name"),
    aspect: str = typer.Option("16:9", "--aspect", help="default_aspect_ratio"),
    owner_channel: Optional[str] = typer.Option(None, "--channel", "--owner-channel", help="Owning channel ID"),
    story_mode: str = typer.Option("episodic", "--story-mode", help="standalone | limited_series | episodic"),
    planned_episodes: Optional[int] = typer.Option(None, "--planned-episodes", help="Total parts for limited_series"),
):
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    try:
        path = reg.init_universe(
            universe_id,
            display_name=display_name,
            default_aspect_ratio=aspect,
            owner_channel=owner_channel,
            story_mode=story_mode,
            planned_episodes=planned_episodes,
        )
    except FileExistsError:
        rprint(f"[red]Universe already exists:[/red] {universe_id}")
        raise typer.Exit(code=1)
    except ValueError as exc:
        rprint(f"[red]Invalid universe config:[/red] {exc}")
        raise typer.Exit(code=1)
    rprint(f"[green]Created universe at[/green] {path}")


character_app = typer.Typer(help="Character sheets")
universe_app.add_typer(character_app, name="character")


@character_app.command("add")
def universe_character_add(
    universe_id: str = typer.Argument(...),
    char_id: str = typer.Argument(...),
    display_name: Optional[str] = typer.Option(None, "--display-name"),
):
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    try:
        reg.load_bible(universe_id)
    except FileNotFoundError:
        rprint(f"[red]Universe not found:[/red] {universe_id}")
        raise typer.Exit(code=1)
    try:
        path = reg.add_character(universe_id, char_id, display_name=display_name)
    except FileExistsError:
        rprint(f"[red]Character exists:[/red] {char_id}")
        raise typer.Exit(code=1)
    rprint(f"[green]Wrote[/green] {path}")


@character_app.command("canon-pack")
def universe_character_canon_pack(
    universe_id: str = typer.Argument(...),
    char_id: str = typer.Argument(...),
):
    """Auto-generate multi-angle character reference sheets from text traits (no manual uploads)."""
    from services.universe.portrait import generate_character_canon_pack

    try:
        rels = generate_character_canon_pack(universe_id, char_id)
    except FileNotFoundError as exc:
        rprint(f"[red]Not found:[/red] {exc}")
        raise typer.Exit(code=1)
    rprint(f"[green]Generated {len(rels)} canon ref(s):[/green] {', '.join(rels)}")


@character_app.command("voice-generate")
def universe_character_voice_generate(
    universe_id: str = typer.Argument(...),
    char_id: str = typer.Argument(...),
    voice_profile: Optional[str] = typer.Option(None, "--voice-profile", help="Text voice description for Qwen3-TTS VoiceDesign"),
):
    """Auto-generate a canonical character voice seed WAV from text description (Qwen3-TTS VoiceDesign)."""
    from services.universe.registry import UniverseRegistry
    from services.universe.voice_seed import generate_voice_seed

    reg = UniverseRegistry()
    if voice_profile:
        try:
            reg.set_character_voice(universe_id, char_id, voice_profile=voice_profile)
        except FileNotFoundError as exc:
            rprint(f"[red]Not found:[/red] {exc}")
            raise typer.Exit(code=1)
    try:
        rel = generate_voice_seed(universe_id, char_id, registry=reg)
    except Exception as exc:
        rprint(f"[red]Voice seed generation failed:[/red] {exc}")
        raise typer.Exit(code=1)
    rprint(f"[green]Locked voice seed:[/green] {rel}")


location_app = typer.Typer(help="Environment / location canon sheets")
universe_app.add_typer(location_app, name="location")


@location_app.command("list")
def universe_location_list(universe_id: str = typer.Argument(...)):
    from services.universe.registry import UniverseRegistry

    for loc_id in UniverseRegistry().list_locations(universe_id):
        rprint(loc_id)


@location_app.command("add")
def universe_location_add(
    universe_id: str = typer.Argument(...),
    loc_id: str = typer.Argument(...),
    display_name: Optional[str] = typer.Option(None, "--display-name"),
    traits: str = typer.Option("", "--traits"),
    lighting: str = typer.Option("", "--lighting"),
):
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    try:
        reg.load_bible(universe_id)
        path = reg.add_location(
            universe_id,
            loc_id,
            display_name=display_name,
            environment_traits=traits,
            lighting_default=lighting,
        )
    except (FileNotFoundError, FileExistsError) as exc:
        rprint(f"[red]Location error:[/red] {exc}")
        raise typer.Exit(code=1)
    rprint(f"[green]Wrote[/green] {path}")


@location_app.command("plate")
def universe_location_plate(
    universe_id: str = typer.Argument(...),
    loc_id: str = typer.Argument(...),
):
    """Auto-generate a canonical establishing plate for an environment/location."""
    from services.universe.location_plate import generate_location_plate

    try:
        rel = generate_location_plate(universe_id, loc_id)
    except FileNotFoundError as exc:
        rprint(f"[red]Not found:[/red] {exc}")
        raise typer.Exit(code=1)
    rprint(f"[green]Generated location plate:[/green] {rel}")


series_app = typer.Typer(help="Series arcs")
universe_app.add_typer(series_app, name="series")


@series_app.command("add")
def universe_series_add(
    universe_id: str = typer.Argument(...),
    series_id: str = typer.Argument(...),
    display_name: Optional[str] = typer.Option(None, "--display-name"),
):
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    try:
        reg.load_bible(universe_id)
    except FileNotFoundError:
        rprint(f"[red]Universe not found:[/red] {universe_id}")
        raise typer.Exit(code=1)
    try:
        path = reg.add_series(universe_id, series_id, display_name=display_name)
    except FileExistsError:
        rprint(f"[red]Series exists:[/red] {series_id}")
        raise typer.Exit(code=1)
    rprint(f"[green]Wrote[/green] {path}")


cast_app = typer.Typer(help="Two-way Casting Director, lifecycle & auto_cast_policy (M10)")
universe_app.add_typer(cast_app, name="cast")


@cast_app.command("list")
def universe_cast_list(universe_id: str = typer.Argument(...)):
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    bible = reg.load_bible(universe_id)
    rprint(f"[cyan]{bible.id}[/cyan] auto_cast_policy=[green]{bible.auto_cast_policy}[/green]")
    for cid in reg.list_characters(universe_id):
        c = reg.load_character(universe_id, cid)
        pin = " [yellow]pinned[/yellow]" if c.pinned else ""
        rprint(
            f"  {c.id} ({c.display_name}) · role={c.role} · status={c.cast_status} · "
            f"authority={c.authority} · model={c.canon_approval_status}{pin}"
        )


@cast_app.command("policy")
def universe_cast_policy(
    universe_id: str = typer.Argument(...),
    mode: str = typer.Option(..., "--mode", help="confirm_all | auto_minor_only | auto_all"),
):
    from services.universe.registry import UniverseRegistry

    saved = UniverseRegistry().set_auto_cast_policy(universe_id, mode)
    rprint(f"[green]Updated auto_cast_policy for {universe_id}:[/green] {saved}")


@cast_app.command("retire")
def universe_cast_retire(
    universe_id: str = typer.Argument(...),
    char_id: str = typer.Argument(...),
    status: str = typer.Option("dormant", "--status", help="active|dormant|departed|deceased|flashback_only"),
    episode: Optional[str] = typer.Option(None, "--in", help="Episode/run reference"),
):
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    sheet = reg.set_character_lifecycle(
        universe_id,
        char_id,
        cast_status=status,
        departed_in=episode if status in ("departed", "deceased") else None,
    )
    reg.append_casting_event(
        universe_id,
        {"action": "status_changed", "target_id": char_id, "locked_by": "creator", "cast_status": sheet.cast_status, "episode_ref": episode},
    )
    rprint(f"[green]{char_id} -> {sheet.cast_status}[/green] (YAML retained)")


@cast_app.command("chat")
def universe_cast_chat(
    universe_id: str = typer.Argument(...),
    message: str = typer.Option(..., "--message", "-m"),
    session: str = typer.Option("default", "--session", "-s"),
):
    """Send a single read-only message to the Casting Director (never mutates YAML)."""
    from services.cinema.casting_director import send_casting_message

    res = send_casting_message(universe_id, session_id=session, user_message=message)
    rprint(f"[cyan]Casting Director:[/cyan] {res['reply']}")
    for idx, p in enumerate(res.get("proposals") or [], 1):
        rprint(f"  [yellow]Proposal {idx}:[/yellow] {p}")


@cast_app.command("lock")
def universe_cast_lock(
    universe_id: str = typer.Argument(...),
    proposal_file: str = typer.Option(..., "--proposal", help="Path to JSON proposal file"),
    generate_assets: bool = typer.Option(False, "--generate-assets", help="Also generate canon pack & voice seed"),
):
    import json as _json
    from services.cinema.casting_director import lock_proposal

    prop = _json.loads(Path(proposal_file).read_text(encoding="utf-8"))
    res = lock_proposal(universe_id, prop, locked_by="creator", generate_assets=generate_assets)
    rprint(f"[green]Locked {res['action']} -> {res['target_id']}[/green]")


plot_app = typer.Typer(help="Creator plot mandates / twists injected into movie scripts")
universe_app.add_typer(plot_app, name="plot")


@plot_app.command("list")
def universe_plot_list(universe_id: str = typer.Argument(...)):
    from services.universe.registry import UniverseRegistry

    for m in UniverseRegistry().list_plot_mandates(universe_id):
        rprint(f"  [{m.status}] {m.id} ({m.scope}): {m.summary}")


@plot_app.command("add")
def universe_plot_add(
    universe_id: str = typer.Argument(...),
    summary: str = typer.Option(..., "--summary", "-s"),
    scope: str = typer.Option("next_episode", "--scope", help="next_episode | series_arc | universe"),
):
    from services.universe.registry import UniverseRegistry

    m = UniverseRegistry().add_plot_mandate(universe_id, summary=summary, scope=scope, authority="creator")
    rprint(f"[green]Added plot mandate {m.id}:[/green] {m.summary}")


@plot_app.command("resolve")
def universe_plot_resolve(
    universe_id: str = typer.Argument(...),
    mandate_id: str = typer.Argument(...),
    status: str = typer.Option("fulfilled", "--status", help="active | fulfilled | archived"),
):
    from services.universe.registry import UniverseRegistry

    m = UniverseRegistry().update_plot_mandate_status(universe_id, mandate_id, status)
    rprint(f"[green]Plot mandate {m.id} -> {m.status}[/green]")


topics_app = typer.Typer(help="Shorts topic queue audit and CRUD")
app.add_typer(topics_app, name="topics")


@topics_app.command("list")
def topics_list(channel: str = typer.Option(..., "--channel", "-c")):
    """List pending and processed topics for a channel."""
    from rich.table import Table
    from services.content.topic_store import list_topics_audit

    audit = list_topics_audit(channel)
    table = Table(title=f"Topics ({audit['channel']})")
    table.add_column("State")
    table.add_column("Topic")
    table.add_column("Hash", overflow="fold")
    for row in audit["pending"]:
        table.add_row("pending", row["topic_text"], row["topic_hash"][:16] + "…")
    for row in audit["processed"]:
        table.add_row("processed", str(row.get("topic_text", "")), str(row.get("topic_hash", ""))[:16] + "…")
    rprint(table)
    rprint(f"Pending: {audit['pending_count']} | Processed: {audit['processed_count']} | Exhausted: {audit['exhausted']}")


@topics_app.command("audit")
def topics_audit(
    channel: str = typer.Option(..., "--channel", "-c"),
    snapshot: bool = typer.Option(False, "--snapshot", help="Write output/topics_audit.json"),
):
    """Audit summary for channel topic queue."""
    from services.content.topic_store import list_topics_audit, write_audit_snapshot

    audit = list_topics_audit(channel)
    if snapshot:
        path = write_audit_snapshot(channel)
        rprint(f"[dim]Wrote {path}[/dim]")
    rprint(audit)


@topics_app.command("add")
def topics_add(
    channel: str = typer.Option(..., "--channel", "-c"),
    text: str = typer.Option(..., "--text", "-t"),
):
    from services.content.topic_store import add_topic

    path = add_topic(channel, text)
    rprint(f"[green]Appended topic to[/green] {path}")


@topics_app.command("edit")
def topics_edit(
    channel: str = typer.Option(..., "--channel", "-c"),
    topic_hash_value: str = typer.Option(..., "--hash"),
    text: str = typer.Option(..., "--text", "-t"),
):
    from services.content.topic_store import update_topic

    try:
        update_topic(channel, topic_hash_value, text)
    except KeyError as exc:
        rprint(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    rprint("[green]Topic updated[/green]")


@topics_app.command("delete")
def topics_delete(
    channel: str = typer.Option(..., "--channel", "-c"),
    topic_hash_value: str = typer.Option(..., "--hash"),
):
    from services.content.topic_store import delete_topic

    try:
        delete_topic(channel, topic_hash_value)
    except KeyError as exc:
        rprint(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    rprint("[green]Topic removed from file[/green]")


@topics_app.command("unmark")
def topics_unmark(
    channel: str = typer.Option(..., "--channel", "-c"),
    topic_hash_value: str = typer.Option(..., "--hash"),
):
    from services.content.topic_store import unmark_processed

    try:
        unmark_processed(channel, topic_hash_value)
    except KeyError as exc:
        rprint(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    rprint("[green]Cleared processed row; topic can run again[/green]")


@topics_app.command("long-list")
def topics_long_list(niche: str = typer.Option(..., "--niche", "-n")):
    """List pending and processed educational Long-form topics (topics/long_<NICHE>.txt)."""
    from services.content.topic_store import list_long_topics_audit

    audit = list_long_topics_audit(niche)
    table = Table(title=f"Long Topics ({audit['niche']})")
    table.add_column("State")
    table.add_column("Topic")
    table.add_column("Hash", overflow="fold")
    for row in audit["pending"]:
        table.add_row("pending", row["topic_text"], row["topic_hash"][:16] + "…")
    for row in audit["processed"]:
        table.add_row("processed", str(row.get("topic_text", "")), str(row.get("topic_hash", ""))[:16] + "…")
    console.print(table)


@topics_app.command("long-add")
def topics_long_add(
    niche: str = typer.Option(..., "--niche", "-n"),
    text: str = typer.Option(..., "--text", "-t"),
):
    from services.content.topic_store import add_long_topic

    path = add_long_topic(niche, text)
    rprint(f"[green]Appended Long topic to[/green] {path}")


@topics_app.command("long-curate")
def topics_long_curate(
    niche: str = typer.Option(..., "--niche", "-n"),
    count: int = typer.Option(5, "--count"),
    duration_minutes: int = typer.Option(8, "--minutes"),
):
    """Upstream editorial curator agent: drafts Long topics into queue without rendering."""
    from services.content.topic_curator import curate_long_topics

    added = curate_long_topics(niche, count=count, duration_minutes=duration_minutes)
    rprint(f"[green]Curated {len(added)} draft Long topic(s) for {niche}.[/green]")


channels_app = typer.Typer(help="Discover and activate YouTube channels (per-channel folders + .env)")
app.add_typer(channels_app, name="channels")


@channels_app.command("list")
def channels_list():
    """List channels discovered from output/channels/, .env suffixes, and root token files."""
    from services.control_plane.channel_discovery import discover_channels

    found = discover_channels()
    active = state.get("active_configurations.active_channel_id") or os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL")
    if not found:
        rprint("[yellow]No channels discovered. Create one in the Setup UI or add YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>.[/yellow]")
        return
    for ch in found:
        mark = " (active)" if active and str(active).upper() == ch else ""
        rprint(f"  {ch}{mark}")


@channels_app.command("activate")
def channels_activate(channel: str = typer.Argument(..., help="Channel id, e.g. TOPICSDIGEST")):
    """Set the active channel for subsequent produce runs."""
    ch = channel.strip().upper()
    os.environ["CLAWUPLOAD_ACTIVE_CHANNEL"] = ch
    state.set("active_configurations.active_channel_id", ch)
    rprint(f"[green]Active channel:[/green] {ch}")


@channels_app.command("claim")
def channels_claim(
    channel: str = typer.Option(..., "--channel", help="Target owning channel ID"),
    universe: Optional[str] = typer.Option(None, "--universe", help="Legacy universe ID to assign"),
    movie_run: Optional[str] = typer.Option(None, "--movie-run", help="Legacy movie run as <universe>/<run_id>"),
    long_niche: Optional[str] = typer.Option(None, "--long-niche", help="Copy global topics/long_<niche>.txt into channel queue"),
):
    """Explicitly claim legacy unowned universes, movie runs, or Long queues into one channel."""
    import json as _json
    import shutil as _shutil
    from pathlib import Path as _Path

    ch = channel.strip().upper()
    if not ch:
        rprint("[red]--channel is required[/red]")
        raise typer.Exit(code=1)
    if not any((universe, movie_run, long_niche)):
        rprint("[yellow]Specify at least one of --universe, --movie-run, or --long-niche.[/yellow]")
        raise typer.Exit(code=1)

    if universe:
        from services.universe.registry import UniverseRegistry

        try:
            UniverseRegistry().assign_universe_channel(universe, ch)
            rprint(f"[green]Claimed universe[/green] {universe} -> {ch}")
        except Exception as exc:
            rprint(f"[red]Failed claiming universe {universe}:[/red] {exc}")
            raise typer.Exit(code=1)

    if movie_run:
        parts = movie_run.split("/", 1)
        if len(parts) != 2:
            rprint("[red]--movie-run must be formatted as <universe>/<run_id>[/red]")
            raise typer.Exit(code=1)
        mp = _Path("output") / "movies" / parts[0] / parts[1] / "manifest.json"
        if not mp.is_file():
            rprint(f"[red]Missing manifest:[/red] {mp}")
            raise typer.Exit(code=1)
        data = _json.loads(mp.read_text(encoding="utf-8"))
        data["channel"] = ch
        mp.write_text(_json.dumps(data, indent=2), encoding="utf-8")
        rprint(f"[green]Claimed movie run[/green] {movie_run} -> {ch}")

    if long_niche:
        from services.content.topic_store import long_topics_file_path

        src = long_topics_file_path(long_niche)
        if not src.is_file():
            rprint(f"[red]Global Long queue not found:[/red] {src}")
            raise typer.Exit(code=1)
        dst = long_topics_file_path(long_niche, channel=ch)
        dst.parent.mkdir(parents=True, exist_ok=True)
        _shutil.copy2(src, dst)
        rprint(f"[green]Copied Long queue[/green] {src.name} -> {dst.name}")


catalog_app = typer.Typer(help="Studio catalog (publish reuse DB)")
app.add_typer(catalog_app, name="catalog")


@catalog_app.command("publish-stats")
def catalog_publish_stats():
    """Show publish vertical catalog counts."""
    from services.studio_catalog.api import get_studio_catalog

    counts = get_studio_catalog().table_counts()
    rprint(f"[cyan]Publish runs:[/cyan] {counts.publish_runs}")
    rprint(f"[cyan]Generations:[/cyan] {counts.publish_generations}")
    rprint(f"[cyan]Media blobs:[/cyan] {counts.media_blobs}")


@catalog_app.command("cinema-stats")
def catalog_cinema_stats():
    """Show cinema vertical catalog counts."""
    from services.studio_catalog.api import get_studio_catalog

    counts = get_studio_catalog().table_counts()
    rprint(f"[cyan]Cinema universes:[/cyan] {counts.cinema_universes}")
    rprint(f"[cyan]Cinema runs:[/cyan] {counts.cinema_runs}")
    rprint(f"[cyan]Cinema generations:[/cyan] {counts.cinema_generations}")


# ─────────────────────────────────────────────────────────────────────────────
# SCHEDULER COMMANDS
# ─────────────────────────────────────────────────────────────────────────────

scheduler_app = typer.Typer(help="Manage background automation (Shorts Only)")
app.add_typer(scheduler_app, name="scheduler")

@scheduler_app.command("status")
def scheduler_status(channel: str | None = typer.Option(None, "--channel", "-c", help="Inspect one channel profile")):
    """Show global Shorts Farmer status and per-channel timer schedules."""
    from scheduler.schedule_policy import (
        channel_status_label,
        compute_next_runs,
        get_channel_schedule,
        read_heartbeat,
    )

    state.reload()
    global_enabled = bool(state.get("scheduler.enabled", False))
    hb = read_heartbeat()
    rprint(f"[bold cyan]Global master switch:[/bold cyan] {'ON' if global_enabled else 'OFF'}")
    rprint(f"[bold cyan]Scheduler container:[/bold cyan] {'Live' if hb.get('live') else 'Offline / stale heartbeat'}")

    sched = state.get("scheduler") or {}
    channels = [channel.strip().upper()] if channel else sorted((sched.get("channels") or {}).keys())
    if not channels:
        rprint("[yellow]No per-channel schedules configured yet. Use: studio scheduler configure --channel <CH> ...[/yellow]")
        return

    table = Table(title="Per-Channel Shorts Farmer Schedules")
    table.add_column("Channel", style="magenta")
    table.add_column("Enabled", style="green")
    table.add_column("Status", style="cyan")
    table.add_column("Interval / Cron", style="yellow")
    table.add_column("Keep-Alive", style="white")
    table.add_column("Next Run (UTC)", style="dim")

    for ch in channels:
        cfg = get_channel_schedule(sched, ch)
        label = channel_status_label(
            global_enabled=global_enabled,
            cfg=cfg,
            heartbeat_live=bool(hb.get("live")),
        )
        trig = str(cfg.get("cron")) if cfg.get("mode") == "cron" and cfg.get("cron") else f"every {cfg.get('interval_minutes')}m"
        ka = cfg.get("keep_alive") or {}
        ka_str = "manual" if ka.get("mode") == "manual" else f"{ka.get('mode')}: {ka.get('expires_at') or ka.get('duration_hours')}"
        nxt = (compute_next_runs(cfg, count=1) or ["—"])[0]
        table.add_row(ch, "yes" if cfg.get("enabled") else "no", label, trig, ka_str, nxt)
    console.print(table)


@scheduler_app.command("enable")
def scheduler_enable(channel: str | None = typer.Option(None, "--channel", "-c", help="Enable one channel instead of global switch")):
    """Enable the global master switch (or a single channel profile)."""
    if channel:
        from scheduler.schedule_policy import get_channel_schedule

        ch = channel.strip().upper()
        state.reload()
        cfg = get_channel_schedule(state.get("scheduler") or {}, ch)
        cfg["enabled"] = True
        state.set(f"scheduler.channels.{ch}", cfg)
        rprint(f"[bold green]Shorts Farmer enabled for channel {ch}.[/bold green]")
        return
    state.set("scheduler.enabled", True)
    rprint("[bold green]Global Shorts Farmer master switch enabled in StudioState.[/bold green]")


@scheduler_app.command("disable")
def scheduler_disable(channel: str | None = typer.Option(None, "--channel", "-c", help="Disable one channel instead of global switch")):
    """Disable the global master switch (or a single channel profile)."""
    if channel:
        from scheduler.schedule_policy import get_channel_schedule

        ch = channel.strip().upper()
        state.reload()
        cfg = get_channel_schedule(state.get("scheduler") or {}, ch)
        cfg["enabled"] = False
        state.set(f"scheduler.channels.{ch}", cfg)
        rprint(f"[bold yellow]Shorts Farmer disabled for channel {ch}.[/bold yellow]")
        return
    state.set("scheduler.enabled", False)
    rprint("[bold yellow]Global Shorts Farmer master switch disabled in StudioState.[/bold yellow]")


@scheduler_app.command("configure")
def scheduler_configure(
    channel: str = typer.Option(..., "--channel", "-c", help="Channel ID to configure"),
    interval_minutes: int | None = typer.Option(None, "--interval-minutes", help="Minutes between Shorts (min 15)"),
    window_enabled: bool | None = typer.Option(None, "--window/--no-window", help="Restrict runs to active time window"),
    window_start: str | None = typer.Option(None, "--window-start", help="Window start HH:MM"),
    window_end: str | None = typer.Option(None, "--window-end", help="Window end HH:MM"),
    days: str | None = typer.Option(None, "--days", help="Comma-separated days (mon,tue,...)"),
    tz: str | None = typer.Option(None, "--timezone", help="IANA timezone, e.g. Asia/Kathmandu"),
    keep_alive_mode: str | None = typer.Option(None, "--keep-alive-mode", help="manual | duration | until"),
    keep_alive_hours: float | None = typer.Option(None, "--keep-alive-hours", help="Duration in hours (when mode=duration)"),
    keep_alive_until: str | None = typer.Option(None, "--keep-alive-until", help="ISO timestamp (when mode=until)"),
    max_runs_per_day: int | None = typer.Option(None, "--max-runs-per-day", help="0 = unlimited"),
    enabled: bool | None = typer.Option(None, "--enable/--disable", help="Enable or disable this channel schedule"),
):
    """Configure an independent per-channel Shorts Farmer schedule."""
    from scheduler.schedule_policy import ScheduleValidationError, get_channel_schedule, validate_channel_schedule

    ch = channel.strip().upper()
    state.reload()
    cfg = get_channel_schedule(state.get("scheduler") or {}, ch)
    if interval_minutes is not None:
        cfg["interval_minutes"] = int(interval_minutes)
        cfg["mode"] = "interval"
    if window_enabled is not None:
        cfg["active_window"]["enabled"] = window_enabled
    if window_start is not None:
        cfg["active_window"]["start"] = window_start
    if window_end is not None:
        cfg["active_window"]["end"] = window_end
    if days is not None:
        cfg["active_window"]["days"] = [d.strip().lower()[:3] for d in days.split(",") if d.strip()]
    if tz is not None:
        cfg["active_window"]["timezone"] = tz
    if keep_alive_mode is not None:
        cfg["keep_alive"]["mode"] = keep_alive_mode
        if keep_alive_mode == "manual":
            cfg["keep_alive"]["expires_at"] = None
            cfg["keep_alive"]["duration_hours"] = None
    if keep_alive_hours is not None:
        cfg["keep_alive"]["mode"] = "duration"
        cfg["keep_alive"]["duration_hours"] = keep_alive_hours
        cfg["keep_alive"]["expires_at"] = None
    if keep_alive_until is not None:
        cfg["keep_alive"]["mode"] = "until"
        cfg["keep_alive"]["expires_at"] = keep_alive_until
    if max_runs_per_day is not None:
        cfg["max_runs_per_day"] = int(max_runs_per_day)
    if enabled is not None:
        cfg["enabled"] = enabled

    try:
        validated = validate_channel_schedule(cfg)
    except ScheduleValidationError as exc:
        rprint(f"[bold red]Invalid schedule:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc
    state.set(f"scheduler.channels.{ch}", validated)
    rprint(f"[bold green]Saved schedule for channel {ch}.[/bold green]")

# ─────────────────────────────────────────────────────────────────────────────
# WORKER COMMAND
# ─────────────────────────────────────────────────────────────────────────────

@app.command()
def worker():
    """Start the background task worker (Celery)."""
    rprint("[bold cyan]Starting Celery Worker...[/bold cyan]")
    os.system("celery -A services.queue.tasks worker --loglevel=info")

# ─────────────────────────────────────────────────────────────────────────────
# SETUP COMMAND
# ─────────────────────────────────────────────────────────────────────────────

@app.command()
def setup(
    channel: Optional[str] = typer.Option(None, "--channel", "-c", help="Target channel to check (defaults to active channel)"),
):
    """Per-channel readiness checklist (shares logic with GET /v1/setup)."""
    from services.control_plane.channel_discovery import apply_runtime_credentials, discover_channels
    from services.control_plane.setup_status import build_setup_checklist

    target = channel.strip().upper() if channel else None
    apply_runtime_credentials(target)
    checklist = build_setup_checklist(target)
    resolved = checklist.get("active_channel") or target or "(none)"

    rprint(f"[bold cyan]ClawUpload Readiness Check[/bold cyan] (channel={resolved})")
    table = Table(show_header=True)
    table.add_column("Check", style="cyan")
    table.add_column("Status")
    table.add_column("Details", style="dim")

    for item in checklist.get("items", []):
        if item.get("id") == "unlock":
            continue
        ok = bool(item.get("ok"))
        table.add_row(
            str(item.get("label", item.get("id", ""))),
            "[green]Ready[/green]" if ok else "[yellow]Needed[/yellow]",
            str(item.get("hint", "")),
        )
    console.print(table)

    discovered = discover_channels()
    rprint(f"Discovered channels: {', '.join(discovered) or '(none)'}")
    rprint(f"Redis URL: {state.get('infrastructure.redis_url')}")

    music_dir = Path("assets/music")
    if music_dir.exists():
        moods = sorted(d.name for d in music_dir.iterdir() if d.is_dir())
        rprint(f"Music moods ({len(moods)}): {', '.join(moods)}")
    else:
        rprint("[red]assets/music directory not found.[/red]")

    topics_dir = Path("topics")
    if topics_dir.exists():
        files = sorted(f.name for f in topics_dir.glob("shorts_*.txt"))
        rprint(f"Topic files: {', '.join(files) or '(none)'}")
    else:
        rprint("[yellow]topics/ directory missing — create topics/shorts_<CHANNEL>.txt[/yellow]")

    if checklist.get("ready_to_produce"):
        rprint("[bold green]Ready to produce.[/bold green]")
    else:
        rprint(
            "[yellow]Not ready yet.[/yellow] Configure channel credentials via the PWA "
            "(More → Secrets) or output/channels/<CHANNEL>/, or run scripts/youtube_oauth_setup.py -c <CHANNEL>."
        )

# ─────────────────────────────────────────────────────────────────────────────
# STATUS COMMAND
# ─────────────────────────────────────────────────────────────────────────────

@app.command()
def status():
    """Show studio status dashboard."""
    table = Table(title="ClawUpload Studio Status")
    table.add_column("Category", style="cyan")
    table.add_column("Key", style="magenta")
    table.add_column("Value", style="green")

    table.add_row("Runtime", "Pause All Uploads", str(state.get("runtime_overrides.pause_all_uploads")))
    table.add_row("Runtime", "Max Uploads/Run", str(state.get("runtime_overrides.max_uploads_per_run")))
    table.add_row("Runtime", "Scheduler Enabled", str(state.get("scheduler.enabled")))

    redis_url = state.get("infrastructure.redis_url")
    table.add_row("Infra", "Redis URL", redis_url)

    try:
        import redis
        r = redis.from_url(redis_url, socket_timeout=2)
        r.ping()
        table.add_row("Infra", "Redis Health", "[green]Online[/green]")
    except Exception:
        table.add_row("Infra", "Redis Health", "[red]Offline[/red]")

    from services.control_plane.effective_config import resolve_effective_voice

    v_info = resolve_effective_voice()
    v_label = f"{v_info['effective_voice_provider']} ({v_info['reason']})"
    v_color = "green" if v_info["effective_backend"] == "colab_hub" else "cyan" if v_info["effective_backend"] == "openrouter" else "yellow"
    table.add_row("Infra", "Voice Engine", f"[{v_color}]{v_label}[/{v_color}]")

    shorts_count = len(os.listdir("output/shorts")) if os.path.exists("output/shorts") else 0
    long_count = len(os.listdir("output/long")) if os.path.exists("output/long") else 0
    table.add_row("Activity", "Generated Shorts", str(shorts_count))
    table.add_row("Activity", "Generated Long-form", str(long_count))

    try:
        from services.production_harness.capability_resolver import CapabilityResolver

        vplan = CapabilityResolver().resolve()
        table.add_row("Cinema", "Continuity mode", vplan.requested_mode)
        table.add_row("Cinema", "Effective backend", vplan.effective_backend)
        table.add_row("Cinema", "ComfyUI online", str(vplan.comfyui_online))
        if vplan.warnings:
            table.add_row("Cinema", "Pairing warnings", "; ".join(vplan.warnings[:2]))
    except Exception as exc:
        table.add_row("Cinema", "Capabilities", f"[yellow]{exc}[/yellow]")

    console.print(table)

# ─────────────────────────────────────────────────────────────────────────────
# DIAGRAMS COMMANDS
# ─────────────────────────────────────────────────────────────────────────────

diagrams_app = typer.Typer(help="Manage and synchronize system SVG architecture diagrams")
app.add_typer(diagrams_app, name="diagrams")

@diagrams_app.command("sync")
def diagrams_sync():
    """Synchronize all SVG diagrams with current code and configuration structure."""
    import subprocess
    rprint("[bold cyan]Synchronizing SVG visual diagrams...[/bold cyan]")
    res = subprocess.run(["python3", "scripts/sync_diagrams.py"], capture_output=True, text=True)
    if res.returncode == 0:
        rprint("[bold green]✔ SVG architecture diagrams successfully synchronized![/bold green]")
        if res.stdout:
            rprint(res.stdout)
    else:
        rprint(f"[bold red]❌ Failed to sync diagrams:[/bold red] {res.stderr}")

@diagrams_app.command("status")
def diagrams_status():
    """List available SVG architecture diagrams."""
    svg_dir = Path("assets/svg_files")
    if svg_dir.exists():
        svg_files = [p for p in svg_dir.glob("*.svg")]
        table = Table(title="System SVG Diagrams")
        table.add_column("Diagram File", style="cyan")
        table.add_column("Size (KB)", style="magenta")
        table.add_column("Path", style="green")

        for f in sorted(svg_files):
            size_kb = f.stat().st_size / 1024
            table.add_row(f.name, f"{size_kb:.1f}", str(f))

        console.print(table)
    else:
        rprint("[bold red]❌ assets/svg_files directory missing.[/bold red]")


hub_app = typer.Typer(help="Zero-tunnel Google Colab Batch Compute Hub queue commands")
app.add_typer(hub_app, name="hub")


@hub_app.command("status")
def hub_status():
    """Show Colab Compute Hub heartbeat, routes, capabilities, and queue counts."""
    from services.compute_hub.client import ComputeHubClient

    summary = ComputeHubClient().status_summary()
    state_txt = "[green]Online[/green]" if summary["online"] else "[yellow]Offline[/yellow]"
    rprint(f"Colab Compute Hub: {state_txt} (dir={summary['hub_dir']}, writable={summary['writable']})")
    if not summary["writable"]:
        rprint(
            f"[red]Warning:[/red] Hub folder is not writable (often root-owned by Docker). "
            f'Run: sudo chown -R "$USER:$USER" {summary["hub_dir"]}'
        )
    if summary.get("stop_requested"):
        rprint("[yellow]STOP sentinel active:[/yellow] Colab worker will exit after the current job.")
    routes = summary.get("routes") or {}
    route_txt = " ".join(f"{k}={'hub' if v else 'or'}" for k, v in routes.items())
    rprint(
        f"Budget: {summary['budget_mode']} · TPU policy: {summary['tpu_media_policy']} · "
        f"TTS: {summary['tts_engine']} · Free T4 clips: {summary['allow_free_t4_clips']}"
    )
    rprint(f"Routes: {route_txt}")
    rprint(
        f"Skip local AI: {summary['skip_local_ai']} · "
        f"Failover to OpenRouter: {summary['failover_to_openrouter']}"
    )
    if summary.get("profile") or summary.get("gpu"):
        rprint(
            f"Runtime: {summary.get('profile') or 'legacy'} · GPU: {summary.get('gpu') or '?'} · "
            f"age={summary.get('age_sec')}s"
        )
    if summary.get("capabilities"):
        rprint(f"Capabilities: {', '.join(summary['capabilities'])}")
    c = summary["counts"]
    rprint(
        f"Queue: pending={c['pending']} running={c['running']} "
        f"done={c['done']} failed={c['failed']}"
    )


@hub_app.command("clean")
def hub_clean(
    yes: bool = typer.Option(False, "--yes", "-y", help="Delete stale pending/*.json manifests without prompting"),
):
    """Remove stale pending job manifests from jobs/pending/ (never touches running/)."""
    from services.compute_hub.client import ComputeHubClient

    client = ComputeHubClient()
    pending_count = client.status_summary()["counts"]["pending"]
    if pending_count == 0:
        rprint("No pending jobs to clean.")
        return
    if not yes and not typer.confirm(f"Remove {pending_count} pending manifest(s) from {client.pending_dir}?"):
        rprint("Cancelled.")
        return
    removed = client.clear_pending()
    rprint(f"[green]Removed {removed} pending manifest(s).[/green]")


@hub_app.command("stop")
def hub_stop():
    """Write the STOP sentinel so Colab worker and rclone daemon exit cleanly."""
    from services.compute_hub.client import ComputeHubClient

    path = ComputeHubClient().write_stop_sentinel()
    rprint(f"[yellow]STOP sentinel written:[/yellow] {path}")


@hub_app.command("resume")
def hub_resume():
    """Remove the STOP sentinel so Colab worker can run again."""
    from services.compute_hub.client import ComputeHubClient

    removed = ComputeHubClient().clear_stop_sentinel()
    rprint("[green]STOP sentinel cleared.[/green]" if removed else "No STOP sentinel present.")


@hub_app.command("export")
def hub_export(
    task: str = typer.Option(..., "--task", help="Task type (e.g. comfy_still, comfy_clip, xtts_batch, llm_batch, blender_render)"),
    prompt: str = typer.Option("", "--prompt", help="Prompt text for generation tasks"),
    job_id: str = typer.Option(..., "--job-id", help="Unique job id"),
    project: str = typer.Option("clawupload", "--project", help="Project namespace"),
    gpu_tier: str = typer.Option("T4_light", "--gpu-tier", help="Preferred GPU tier (T4_light, L4_media, A100_heavy)"),
):
    """Queue a job manifest into jobs/pending/ (no secrets allowed)."""
    from services.compute_hub.client import ComputeHubClient
    from services.compute_hub.models import HubJob

    job = HubJob(
        job_id=job_id,
        project=project,
        task_type=task,
        preferred_gpu_tier=gpu_tier,
        inputs={"prompt": prompt} if prompt else {},
    )
    target = ComputeHubClient().submit_job(job)
    rprint(f"[green]Queued:[/green] {target}")


@hub_app.command("ingest")
def hub_ingest(
    job_id: str = typer.Option(..., "--job-id", help="Completed job id"),
    dest: str = typer.Option(..., "--dest", help="Local destination folder"),
    project: str = typer.Option("clawupload", "--project", help="Project namespace"),
):
    """Copy completed output files from the compute hub into a local folder."""
    from services.compute_hub.client import ComputeHubClient

    copied = ComputeHubClient().ingest_job(job_id, dest, project=project)
    rprint(f"[green]Ingested {len(copied)} file(s)[/green] into {dest}")


runpod_app = typer.Typer(help="Ephemeral RunPod batch GPU plane (REST API v2 + R2 mailbox)")
app.add_typer(runpod_app, name="runpod")


@runpod_app.command("status")
def runpod_status_cmd(channel: Optional[str] = typer.Option(None, "--channel")):
    """Show active RunPod pods, pending R2 queue count, and spend cap."""
    from services.runpod.watchdog import build_default_watchdog

    wd = build_default_watchdog(channel)
    active = wd.active_sessions()
    pending = wd.mailbox.list_pending_jobs()
    rprint(f"Pending batch jobs: {len(pending)} | Active pods: {len(active)}")
    for s in active:
        rprint(
            f"  [yellow]{s['pod_id']}[/yellow] ({s['gpu_key']}) "
            f"{s['elapsed_minutes']}m · ${s['estimated_usd']:.4f} / ${s['max_session_usd']:.2f}"
        )


@runpod_app.command("plan")
def runpod_plan_cmd(
    channel: Optional[str] = typer.Option(None, "--channel"),
    spot: bool = typer.Option(True, "--spot/--on-demand"),
):
    """Compare stage-batched RunPod cost across RTX 4090, L40S, and H100 vs. OpenRouter."""
    from services.runpod.batch_planner import build_batch_plan
    from services.runpod.watchdog import build_default_watchdog

    wd = build_default_watchdog(channel)
    jobs = wd.mailbox.list_pending_jobs()
    for gpu_key in ("rtx_4090", "l40s", "h100_80gb"):
        p = build_batch_plan(jobs, gpu_key=gpu_key, spot=spot)
        rprint(
            f"{p.gpu_label}: ~{p.total_minutes:.1f} min · ${p.estimated_usd:.2f} "
            f"(vs OpenRouter ${p.equivalent_openrouter_usd:.2f}, save {p.savings_pct:.0f}%)"
        )


@runpod_app.command("launch")
def runpod_launch_cmd(
    channel: Optional[str] = typer.Option(None, "--channel"),
    gpu: Optional[str] = typer.Option(None, "--gpu", help="l40s | h100_80gb | rtx_4090"),
    spot: bool = typer.Option(True, "--spot/--on-demand"),
    max_usd: float = typer.Option(5.0, "--max-usd", help="Hard cap blocking launch & auto-terminating pod"),
):
    """Launch an ephemeral RunPod batch pod (REST v2, volumeInGb=0, auto-terminate on drain)."""
    from services.runpod.watchdog import build_default_watchdog
    from services.storage.channel_credentials import resolve_r2_config

    wd = build_default_watchdog(channel)
    r2 = resolve_r2_config(channel)
    res = wd.launch_batch_session(
        channel=channel,
        gpu_key=gpu,
        spot=spot,
        max_session_usd=max_usd,
        r2_env={
            "R2_ENDPOINT": r2.get("endpoint", ""),
            "R2_BUCKET": r2.get("bucket", ""),
            "R2_ACCESS_KEY_ID": r2.get("access_key_id", ""),
            "R2_SECRET_ACCESS_KEY": r2.get("secret_access_key", ""),
        },
    )
    rprint(f"[green]Launched {res['session']['pod_id']}[/green] ({res['session']['gpu_key']})")


@runpod_app.command("stop")
def runpod_stop_cmd(channel: Optional[str] = typer.Option(None, "--channel")):
    """Emergency-terminate all active RunPod batch pods ($0/hr, $0/mo)."""
    stopped = build_default_watchdog_cli(channel).emergency_stop_all()
    rprint(f"[green]Terminated {len(stopped)} pod(s):[/green] {', '.join(stopped) or 'none active'}")


@runpod_app.command("enqueue")
def runpod_enqueue_cmd(
    universe: str = typer.Option(..., "--universe"),
    run_id: str = typer.Option(..., "--run-id"),
    dirty_only: bool = typer.Option(False, "--dirty-only"),
    resolution: str = typer.Option("480p", "--resolution"),
    channel: Optional[str] = typer.Option(None, "--channel"),
):
    """Queue a movie run (or only its dirty shots from latest edit_notes) for RunPod."""
    import json as _json
    from pathlib import Path as _Path

    from services.runpod.producer_bridge import enqueue_movie_batch
    from services.storage.channel_credentials import resolve_r2_config

    run_dir = _Path("output/movies") / universe / run_id
    beat_sheet = _json.loads((run_dir / "beat_sheet.json").read_text(encoding="utf-8"))
    shot_list = _json.loads((run_dir / "shot_list.json").read_text(encoding="utf-8"))
    dirty: set[int] | None = None
    edit_notes = None
    if dirty_only:
        notes_files = sorted(run_dir.glob("edit_notes_v*.json"))
        if notes_files:
            latest = _json.loads(notes_files[-1].read_text(encoding="utf-8"))
            dirty = {int(x) for x in (latest.get("dirty_shots") or [])}
            edit_notes = [x for x in (latest.get("gpu_notes") or [])]
    res = enqueue_movie_batch(
        run_id=run_id,
        beat_sheet=beat_sheet,
        shot_list=shot_list,
        dirty_shots=dirty,
        edit_notes=edit_notes,
        resolution=resolution,
        r2_config=resolve_r2_config(channel),
    )
    rprint(f"[green]Enqueued {res['enqueued']} job(s)[/green] (skipped={res['skipped']})")


@runpod_app.command("sync")
def runpod_sync_cmd(
    universe: str = typer.Option(..., "--universe"),
    run_id: str = typer.Option(..., "--run-id"),
    channel: Optional[str] = typer.Option(None, "--channel"),
    keep_remote: bool = typer.Option(False, "--keep-remote"),
):
    """Pull completed RunPod outputs into temp/movies/<run_id>/ and clean R2 transit."""
    from services.runpod.producer_bridge import sync_movie_outputs
    from services.storage.channel_credentials import resolve_r2_config

    _ = universe
    res = sync_movie_outputs(
        run_id=run_id,
        dest_root=f"temp/movies/{run_id}",
        r2_config=resolve_r2_config(channel),
        cleanup_remote=not keep_remote,
    )
    rprint(f"[green]Synced {res['files_synced']} file(s)[/green] for run {run_id}")


@movie_app.command("review")
def movie_review_cmd(
    universe: str = typer.Option(..., "--universe"),
    run_id: str = typer.Option(..., "--run-id"),
):
    """Run the CPU/Vision Director Critic loop (GPU OFF) and write edit_notes_vN.json."""
    import json as _json
    from pathlib import Path as _Path

    from services.production_harness.review_loop import CinemaReviewLoop

    run_dir = _Path("output/movies") / universe / run_id
    beat_sheet = _json.loads((run_dir / "beat_sheet.json").read_text(encoding="utf-8"))
    shot_list = _json.loads((run_dir / "shot_list.json").read_text(encoding="utf-8"))
    st = CinemaReviewLoop().start(
        run_id=run_id,
        run_dir=str(run_dir),
        clips_dir=f"temp/movies/{run_id}/clips",
        video_path=str(run_dir / "final.mp4"),
        beat_sheet=beat_sheet,
        shot_list=shot_list,
    )
    rprint(f"Review phase: [cyan]{st.get('phase')}[/cyan] · dirty_shots={st.get('dirty_shots')}")


@movie_app.command("approve-repair")
def movie_approve_repair_cmd(
    universe: str = typer.Option(..., "--universe"),
    run_id: str = typer.Option(..., "--run-id"),
    reject: bool = typer.Option(False, "--reject"),
    note: str = typer.Option("", "--note"),
):
    """Approve or reject a pending GPU repair batch after Director Critic review."""
    from services.production_harness.review_loop import CinemaReviewLoop

    _ = universe
    st = CinemaReviewLoop().resume_after_repair_approval(run_id, approved=not reject, note=note)
    rprint(f"Repair decision recorded · phase=[cyan]{st.get('phase')}[/cyan]")


def build_default_watchdog_cli(channel: Optional[str]):
    from services.runpod.watchdog import build_default_watchdog

    return build_default_watchdog(channel)


if __name__ == "__main__":
    app()
