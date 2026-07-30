import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint
from typing import Optional
from pathlib import Path
import os

from core.config import (
    get_all_long_niches,
    get_all_shorts_domains,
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
    item: str = typer.Argument(..., help="What to list (playlists, domains, niches)")
):
    """List available configurations."""
    if item == "playlists":
        cfg = get_playlists_config()
        table = Table(title="YouTube Playlists")
        table.add_column("Type", style="cyan")
        table.add_column("Name", style="magenta")
        table.add_column("Domain/Niche", style="green")
        table.add_column("Pipeline", style="yellow")

        for p in cfg.get("shorts_playlists", []):
            table.add_row("Shorts", p["name"], p.get("domain", "-"), p["pipeline"])
        for p in cfg.get("long_playlists", []):
            table.add_row("Long", p["name"], p.get("niche", "-"), p["pipeline"])
        
        console.print(table)

    elif item == "domains":
        domains = get_all_shorts_domains()
        rprint(f"[bold green]Shorts Domains:[/bold green] {', '.join(domains)}")

    elif item == "niches":
        niches = get_all_long_niches()
        rprint(f"[bold magenta]Long-form Niches:[/bold magenta] {', '.join(niches)}")
    
    else:
        rprint(f"[bold red]Unknown item:[/bold red] {item}. Use 'playlists', 'domains', or 'niches'.")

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
    # Basic type inference for bool and int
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
    pipeline: str = typer.Option("shorts", "--pipeline", "-p", help="Pipeline to run (shorts/long)"),
    channel: Optional[str] = typer.Option(None, "--channel", "-c", help="Target channel for upload credentials"),
    content_type: Optional[str] = typer.Option(None, "--content-type", help="Shorts content type (rss_digest/non_rss)"),
    domain: Optional[str] = typer.Option(None, "--domain", "-d", help="Shorts domain filter"),
    niche: Optional[str] = typer.Option(None, "--niche", "-n", help="Long-form niche filter"),
    topic: Optional[str] = typer.Option(None, "--topic", "-t", help="Topic override"),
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
        help="Long-form total scenes (min 8; CLI > StudioState)",
    ),
    num_images: Optional[int] = typer.Option(
        None,
        "--num-images",
        help="Long-form image scenes (min 4, <= num-scenes; rest are video clips)",
    ),
):
    """Trigger a pipeline run."""
    import sys
    from pipelines.long_video_pipeline import LongVideoPipeline
    from pipelines.shorts_pipeline import ShortsPipeline
    from core.config import get_long_pipeline_config, get_shorts_pipeline_config
    from utils.audio_options import MusicPathError, resolve_include_music, resolve_music_path
    from utils.long_scene_options import LongSceneCountError, resolve_long_scene_counts
    from services.youtube.auth import get_available_env_channels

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
        os.environ["CLAWUPLOAD_ACTIVE_CHANNEL"] = target_channel
        rprint(f"[bold green]Target YouTube Channel:[/bold green] {target_channel}")

    # Interactive content mode selection if TTY
    if sys.stdin.isatty() and not content_type and pipeline == "shorts":
        rprint("[bold cyan]Select Content Mode:[/bold cyan]")
        rprint("  [1] Shorts - RSS Feed Digest (rss_digest)")
        rprint("  [2] Shorts - Non-RSS Prompt-Driven (non_rss)")
        rprint("  [3] Long-Form Video (long_idea - universally available)")
        choice = typer.prompt("Select mode", default="1")
        if choice == "2":
            content_type = "non_rss"
        elif choice == "3":
            pipeline = "long"
        else:
            content_type = "rss_digest"

    if content_type:
        os.environ["CLAWUPLOAD_SHORTS_CONTENT_TYPE"] = content_type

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
    
    # Resolve overrides: State < Env < CLI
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
        
        rprint(f"[bold magenta]Starting Long-form pipeline...[/bold magenta]")
        rprint(f"Niche: {target_niche}")
        rprint(
            f"Scenes: {scenes_n} total | {images_n} images | "
            f"{scenes_n - images_n} video clips"
        )
        rprint(f"Music: {'on' if include_music else 'off'}" + (f" ({resolved_music_path})" if resolved_music_path else ""))
        if topic: rprint(f"Topic Override: {topic}")
        if prompt_override: rprint(f"Prompt Override: {prompt_override}")
        
        # We need to temporarily set env for the pipeline if it uses os.getenv
        if topic: os.environ["CLAWUPLOAD_TOPIC"] = topic
        
        p = LongVideoPipeline(config=cfg, target_niche=target_niche, prompt_override=prompt_override)
        p.run()
        
    else:
        cfg = get_shorts_pipeline_config()
        cfg["include_music"] = include_music
        if resolved_music_path:
            cfg["music_path"] = resolved_music_path
        target_domain = domain or os.getenv("CLAWUPLOAD_DOMAIN") or state.get("active_configurations.shorts.default_domain")
        
        rprint(f"[bold cyan]Starting Shorts pipeline...[/bold cyan]")
        rprint(f"Domain: {target_domain or 'Any'}")
        rprint(f"Music: {'on' if include_music else 'off'}" + (f" ({resolved_music_path})" if resolved_music_path else ""))
        if prompt_override: rprint(f"Prompt Override: {prompt_override}")
        
        p = ShortsPipeline(config=cfg, target_domain=target_domain, prompt_override=prompt_override)
        p.run()

# ─────────────────────────────────────────────────────────────────────────────
# SCHEDULER COMMANDS
# ─────────────────────────────────────────────────────────────────────────────

scheduler_app = typer.Typer(help="Manage background automation (Shorts Only)")
app.add_typer(scheduler_app, name="scheduler")

@scheduler_app.command("status")
def scheduler_status():
    """Show status of the autonomous shorts farmer."""
    from scheduler.scheduler import studio_scheduler
    status = studio_scheduler.get_status()
    
    rprint(f"[bold cyan]Scheduler Status:[/bold cyan] {'Running' if status['running'] else 'Stopped'}")
    rprint(f"Enabled in state: {state.get('scheduler.enabled')}")
    
    if status['jobs']:
        table = Table(title="Scheduled Shorts Jobs")
        table.add_column("ID", style="magenta")
        table.add_column("Name", style="green")
        table.add_column("Next Run", style="yellow")
        table.add_column("Schedule", style="cyan")
        
        for job in status['jobs']:
            table.add_row(job['id'], job['name'], job['next_run'], job['trigger'])
        console.print(table)
    else:
        rprint("[yellow]No jobs currently scheduled.[/yellow]")

@scheduler_app.command("enable")
def scheduler_enable():
    """Enable the autonomous scheduler in dynamic state."""
    state.set("scheduler.enabled", True)
    rprint("[bold green]Scheduler enabled in StudioState.[/bold green]")

@scheduler_app.command("disable")
def scheduler_disable():
    """Disable the autonomous scheduler in dynamic state."""
    state.set("scheduler.enabled", False)
    rprint("[bold yellow]Scheduler disabled in StudioState.[/bold yellow]")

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
def setup():
    """Interactive setup wizard for the ClawUpload studio."""
    rprint("[bold cyan]Welcome to the ClawUpload Setup Wizard![/bold cyan]")
    
    # 1. API Key Check
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key or "your_openrouter_api_key" in api_key:
        rprint("[yellow]OPENROUTER_API_KEY is missing or invalid in your environment.[/yellow]")
        new_key = typer.prompt("Enter your OpenRouter API Key")
        if new_key:
            rprint("[green]Key received. Please make sure to add this to your .env file.[/green]")
    else:
        rprint("[green]✔ OpenRouter API Key found.[/green]")

    # 2. YouTube OAuth Check
    yt_token = os.getenv("YOUTUBE_ACCESS_TOKEN_JSON")
    if not yt_token:
        rprint("[yellow]YOUTUBE_ACCESS_TOKEN_JSON is missing.[/yellow]")
        if typer.confirm("Would you like to run the YouTube OAuth setup script now?"):
            rprint("[cyan]Starting OAuth setup... Follow the instructions in the browser.[/cyan]")
            os.system("PYTHONPATH=app python scripts/youtube_oauth_setup.py")
            rprint("[green]After copying the JSON, remember to add it to your .env file.[/green]")
    else:
        rprint("[green]✔ YouTube OAuth configuration found.[/green]")

    # 3. Infrastructure Check
    rprint("\n[bold cyan]Checking Infrastructure...[/bold cyan]")
    redis_url = state.get("infrastructure.redis_url")
    rprint(f"Redis URL: {redis_url}")
    
    # 4. Assets Check
    rprint("\n[bold cyan]Checking Assets...[/bold cyan]")
    music_dir = Path("assets/music")
    if music_dir.exists():
        moods = [d.name for d in music_dir.iterdir() if d.is_dir()]
        rprint(f"Found music moods: {', '.join(moods)}")
    else:
        rprint("[red]❌ assets/music directory not found![/red]")

    rprint("\n[bold green]Setup check complete! Use 'studio status' to see your current configuration.[/bold green]")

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

    # Runtime State
    table.add_row("Runtime", "Pause All Uploads", str(state.get("runtime_overrides.pause_all_uploads")))
    table.add_row("Runtime", "Max Uploads/Run", str(state.get("runtime_overrides.max_uploads_per_run")))
    table.add_row("Runtime", "Scheduler Enabled", str(state.get("scheduler.enabled")))
    
    # Infrastructure
    redis_url = state.get("infrastructure.redis_url")
    table.add_row("Infra", "Redis URL", redis_url)
    
    # Simple Redis Ping
    try:
        import redis
        r = redis.from_url(redis_url, socket_timeout=2)
        r.ping()
        table.add_row("Infra", "Redis Health", "[green]Online[/green]")
    except Exception:
        table.add_row("Infra", "Redis Health", "[red]Offline[/red]")
    
    # XTTS Health
    from services.audio.voice_generator import _check_xtts_service
    xtts_url = state.get("voice.xtts_service_url")
    if _check_xtts_service(xtts_url):
        table.add_row("Infra", "XTTS Health", "[green]Online[/green]")
    else:
        table.add_row("Infra", "XTTS Health", "[yellow]Offline (Fallback to gTTS)[/yellow]")
    
    # Recent Activity
    shorts_count = len(os.listdir("output/shorts")) if os.path.exists("output/shorts") else 0
    long_count = len(os.listdir("output/long")) if os.path.exists("output/long") else 0
    table.add_row("Activity", "Generated Shorts", str(shorts_count))
    table.add_row("Activity", "Generated Long-form", str(long_count))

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
        svg_files = list(svg_dir.glob("*.svg"))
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

# ─────────────────────────────────────────────────────────────────────────────
# RSS COMMANDS
# ─────────────────────────────────────────────────────────────────────────────

rss_app = typer.Typer(help="Manage RSS feeds and active queues")
app.add_typer(rss_app, name="rss")

@rss_app.command("refresh")
def rss_refresh(
    output_dir: Optional[str] = typer.Option(
        None,
        "--output-dir",
        "-o",
        help="Custom output directory for active articles CSV",
    )
):
    """Fetch the latest RSS feed articles and refresh the active article queue CSV."""
    from services.content.rss_service import refresh_active_article_queue
    rprint("[bold cyan]Refreshing active RSS article queue...[/bold cyan]")
    try:
        fresh_df, topic_history_df = refresh_active_article_queue(output_dir)
        rprint(f"[bold green]✔ RSS refresh complete![/bold green]")
        rprint(f"Fetched [green]{len(fresh_df)}[/green] new/active articles.")
        rprint(f"Processed topics in history: [magenta]{len(topic_history_df)}[/magenta]")
    except Exception as e:
        rprint(f"[bold red]❌ Failed to refresh RSS queue:[/bold red] {e}")
        raise typer.Exit(code=1)

if __name__ == "__main__":
    app()


