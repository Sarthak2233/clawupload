import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint
from typing import Optional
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
    domain: Optional[str] = typer.Option(None, "--domain", "-d", help="Shorts domain filter"),
    niche: Optional[str] = typer.Option(None, "--niche", "-n", help="Long-form niche filter"),
    topic: Optional[str] = typer.Option(None, "--topic", "-t", help="Topic override"),
):
    """Trigger a pipeline run."""
    from pipelines.long_video_pipeline import LongVideoPipeline
    from pipelines.shorts_pipeline import ShortsPipeline
    from core.config import get_long_pipeline_config, get_shorts_pipeline_config
    
    # Resolve overrides: State < Env < CLI
    if pipeline == "long":
        cfg = get_long_pipeline_config()
        target_niche = niche or os.getenv("CLAWUPLOAD_NICHE") or state.get("active_configurations.long.default_niche")
        
        rprint(f"[bold magenta]Starting Long-form pipeline...[/bold magenta]")
        rprint(f"Niche: {target_niche}")
        if topic: rprint(f"Topic Override: {topic}")
        
        # We need to temporarily set env for the pipeline if it uses os.getenv
        if topic: os.environ["CLAWUPLOAD_TOPIC"] = topic
        
        p = LongVideoPipeline(config=cfg, target_niche=target_niche)
        p.run()
        
    else:
        cfg = get_shorts_pipeline_config()
        target_domain = domain or os.getenv("CLAWUPLOAD_DOMAIN") or state.get("active_configurations.shorts.default_domain")
        
        rprint(f"[bold cyan]Starting Shorts pipeline...[/bold cyan]")
        rprint(f"Domain: {target_domain or 'Any'}")
        
        p = ShortsPipeline(config=cfg, target_domain=target_domain)
        p.run()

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
    
    # Infrastructure
    table.add_row("Infra", "Redis URL", state.get("infrastructure.redis_url"))
    
    # Recent Activity (Checks output folders)
    shorts_count = len(os.listdir("output/shorts")) if os.path.exists("output/shorts") else 0
    long_count = len(os.listdir("output/long")) if os.path.exists("output/long") else 0
    table.add_row("Activity", "Generated Shorts", str(shorts_count))
    table.add_row("Activity", "Generated Long-form", str(long_count))

    console.print(table)

# ─────────────────────────────────────────────────────────────────────────────
# CLEANUP COMMAND
# ─────────────────────────────────────────────────────────────────────────────

@app.command()
def cleanup(
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation")
):
    """Clean up temporary files."""
    if not force:
        if not typer.confirm("Are you sure you want to clean up temp/ folder?"):
            return

    import shutil
    temp_dir = Path("temp")
    if temp_dir.exists():
        for item in temp_dir.iterdir():
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
        rprint("[bold green]Temp directory cleaned.[/bold green]")
    else:
        rprint("[bold yellow]Temp directory does not exist.[/bold yellow]")

if __name__ == "__main__":
    app()
