import platformdirs
import typer
from rich.console import Console
from omni_tagger.utils.get_pkg_metadata import get_my_pkg_metadata

log_app = typer.Typer(
    name="log", help="Logging configuration and utilities for Omni Tagger")


@log_app.command(name="show", help="Show current logs")
def show_logs():
    console = Console()
    metadata = get_my_pkg_metadata()
    log_path = platformdirs.user_log_path(metadata.get(
        "Name", "omni-anime-tagger"), appauthor=False, ensure_exists=True)/"tagger.log"
    if not log_path.exists():
        console.print("[bold red]No logs found.[/bold red]")
        raise typer.Exit(0)

    with open(log_path, "r", encoding="utf-8") as f:
        logs = f.read()
        console.print(f"[bold green]Logs from {log_path}:[/bold green]\n")

    with console.pager(styles=True, links=True):
        console.print(logs)
