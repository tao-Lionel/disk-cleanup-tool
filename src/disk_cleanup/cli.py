import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm
from pathlib import Path
from typing import Optional
import logging

from .models import ScanConfig
from .scanner import Scanner, UnsafeDirectoryError
from .cleaner import Cleaner

app = typer.Typer()
console = Console()
logging.basicConfig(level=logging.ERROR) # Suppress info logs for CLI output

@app.callback()
def main():
    """
    Disk Cleanup CLI Tool.
    """
    pass

@app.command()
def scan(
    path: Path = typer.Argument(Path("."), help="Path to scan (defaults to current directory)"),
    dry_run: bool = typer.Option(True, "--dry-run/--execute", help="Perform dry run (default) or actual deletion"),
    min_size: int = typer.Option(10, help="Minimum file size in MB to report (for logs/temp, we usually scan all, but config has this field)"),
    exclude: Optional[str] = typer.Option(None, help="Comma separated list of directories to exclude")
):
    """
    Scan directory for junk files and optionally clean them.
    """
    # Setup Config
    exclude_list = [".git", ".idea", "venv", "__pycache__"]
    if exclude:
        exclude_list.extend(exclude.split(","))
        
    config = ScanConfig(
        root_path=path,
        min_size_mb=min_size,
        exclude_dirs=exclude_list
    )
    
    # Scanner
    scanner = Scanner(config)
    
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            task = progress.add_task(description="Scanning...", total=None)
            
            def update_progress(current_path: str):
                # Shorten path if too long
                display_path = current_path
                if len(display_path) > 50:
                    display_path = "..." + display_path[-47:]
                progress.update(task, description=f"Scanning: {display_path}")
            
            records, total_size = scanner.scan(on_progress=update_progress)
    except UnsafeDirectoryError as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)
    except FileNotFoundError as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        raise typer.Exit(code=1)

    if not records:
        console.print("[green]No junk files found![/green]")
        return

    # Display Results
    table = Table(title="Scan Results")
    table.add_column("Category", style="cyan")
    table.add_column("Count", justify="right")
    table.add_column("Size", justify="right", style="green")

    # Group by category
    categories = {}
    for r in records:
        cat = r.category
        if cat not in categories:
            categories[cat] = {"count": 0, "size": 0}
        categories[cat]["count"] += 1
        categories[cat]["size"] += r.size

    for cat, data in categories.items():
        size_mb = data["size"] / (1024 * 1024)
        table.add_row(cat, str(data["count"]), f"{size_mb:.2f} MB")
    
    total_mb = total_size / (1024 * 1024)
    table.add_row("TOTAL", str(len(records)), f"{total_mb:.2f} MB", style="bold")
    
    console.print(table)
    
    # Confirm Delete
    if dry_run:
        console.print("\n[yellow][DRY RUN][/yellow] No files will be deleted.")
        if Confirm.ask("Do you want to proceed with deletion?"):
            # User wants to switch to execute mode
            # But our arg is dry_run. 
            # If user passed --execute (dry_run=False), we wouldn't ask?
            # Spec says: "Prompt: Found ... Proceed to delete? [y/N]"
            # This implies even if we ran scan, we might want to confirm.
            # But if dry_run was True (default), we definitely need to confirm execution.
            # If user explicitly said --execute, maybe we still confirm? Safety First.
            pass
        else:
            console.print("Operation cancelled.")
            return
    else:
         if not Confirm.ask("You are in [bold red]EXECUTE[/bold red] mode. Proceed to permanently delete files?"):
             console.print("Operation cancelled.")
             return

    # Perform Cleaning
    # If we are here, we are cleaning.
    # If we started as dry_run=True, we now switch to False because user confirmed.
    # Wait, if dry_run=True passed to cleaner, it won't delete.
    # So we need a Cleaner(dry_run=False) here if user confirmed.
    
    cleaner = Cleaner(dry_run=False)
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
    ) as progress:
        progress.add_task(description="Cleaning...", total=None)
        deleted_count, freed_bytes = cleaner.clean(records)
        
    freed_mb = freed_bytes / (1024 * 1024)
    console.print(f"\n[bold green]Cleanup Complete![/bold green]")
    console.print(f"Deleted {deleted_count} files/dirs, freed {freed_mb:.2f} MB.")

if __name__ == "__main__":
    app()
