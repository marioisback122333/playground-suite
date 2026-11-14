import os
import sys
from pathlib import Path

# Ensure project root is in sys.path regardless of execution directory
_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import json
import asyncio
import argparse
from typing import List
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from bypass_link_bot.core import default_engine, extract_urls
from bypass_link_bot.shorteners import shorten_url

console = Console()


async def bypass_cli(urls: List[str], as_json: bool = False, verbose: bool = False):
    """Run bypass for a list of URLs from CLI."""
    results = []
    for url in urls:
        res = await default_engine.bypass(url)
        results.append(res.model_dump())
        
        if as_json:
            continue

        console.print()
        if res.success:
            panel_content = f"[bold green]Destination:[/bold green] [cyan underline]{res.destination_url}[/cyan underline]\n"
            panel_content += f"[bold]Original:[/bold]    [dim]{res.original_url}[/dim]\n"
            panel_content += f"[bold]Stats:[/bold]       {res.total_hops} hop(s) in {res.total_duration_ms} ms"
            
            console.print(Panel(panel_content, title=f"⚡ Bypassed: [bold]{res.hops[-1].handler if res.hops else 'Direct'}[/bold]", border_style="green"))
            
            if verbose and res.hops:
                table = Table(title="Hop Resolution Chain", show_header=True, header_style="bold magenta")
                table.add_column("Step", style="dim", width=6)
                table.add_column("Handler", style="yellow")
                table.add_column("Target URL", style="cyan")
                table.add_column("Time", justify="right", style="green")

                for hop in res.hops:
                    table.add_row(
                        str(hop.step),
                        hop.handler,
                        hop.target_url,
                        f"{hop.duration_ms} ms"
                    )
                console.print(table)
        else:
            console.print(Panel(f"[bold red]Failed to bypass:[/bold red] {res.error or 'Unknown error'}\n[dim]{res.original_url}[/dim]", title="❌ Error", border_style="red"))

    if as_json:
        print(json.dumps(results, indent=2))


async def shorten_cli(url: str, service: str = "tinyurl", as_json: bool = False):
    """Shorten link via CLI."""
    res = await shorten_url(url, service=service)
    if as_json:
        print(json.dumps(res.model_dump(), indent=2))
        return

    if res.success:
        console.print(Panel(
            f"[bold green]Short URL:[/bold green] [cyan underline]{res.short_url}[/cyan underline]\n[bold]Original:[/bold]  [dim]{res.original_url}[/dim]\n[bold]Provider:[/bold]  {res.service}",
            title="🔗 Link Shortened",
            border_style="cyan"
        ))
    else:
        console.print(f"[bold red]Failed to shorten:[/bold red] {res.error}")


def main():
    parser = argparse.ArgumentParser(description="Bypass Link Bot - Ad Bypasser & Link Shortener")
    parser.add_argument("url", nargs="?", help="URL to bypass or shorten")
    parser.add_argument("--batch", "-b", help="Path to text file containing URLs to bypass")
    parser.add_argument("--shorten", "-s", action="store_true", help="Shorten the URL cleanly instead of bypassing")
    parser.add_argument("--service", default="tinyurl", choices=["tinyurl", "isgd"], help="Shortening service to use")
    parser.add_argument("--json", "-j", action="store_true", help="Output results as JSON")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show hop details and debug info")

    args = parser.parse_args()

    urls: List[str] = []
    if args.batch:
        try:
            with open(args.batch, "r", encoding="utf-8") as f:
                content = f.read()
                urls = extract_urls(content)
        except Exception as e:
            console.print(f"[bold red]Error reading batch file:[/bold red] {e}")
            sys.exit(1)
    elif args.url:
        urls = [args.url]
    else:
        parser.print_help()
        sys.exit(0)

    if args.shorten:
        if not urls:
            console.print("[bold red]No URL specified for shortening.[/bold red]")
            sys.exit(1)
        asyncio.run(shorten_cli(urls[0], service=args.service, as_json=args.json))
    else:
        asyncio.run(bypass_cli(urls, as_json=args.json, verbose=args.verbose))


if __name__ == "__main__":
    main()
